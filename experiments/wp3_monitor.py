#!/usr/bin/env python3
"""WP3 offline integration fixture: signed chain -> approval -> local reservation.

One synthetic HUMAN policy, fixed ASCII schemas, a logical millisecond clock,
ephemeral keys and a temporary SQLite database. This is a minimal typed chain,
not the full event DAG, general JCS parser, production adapter or E2 sender.
"""
from contextlib import closing
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import platform
import sqlite3
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PIN = "0d6ee6e5a9cccb8f348fea4672f9ae06ee7ea9482a83931e28f137523436bbd6"
if sha256((HERE / "wp3_reservation.py").read_bytes()).hexdigest() != PIN:
    raise SystemExit("Reservation pilot digest mismatch")
sys.path.insert(0, str(HERE))
import wp3_reservation as pilot

SCHEMAS = {
    "observation": {"run": str, "target": str, "sample_ms": int, "rate": int},
    "proposal": {"run": str, "target": str, "evidence": str, "quota": int,
                 "claimed_rate": int, "policy": str, "version": int},
    "critique": {"proposal": str, "objection": bool},
    "approval": {"candidate": str},
    "capability": {"candidate": str, "approval": str, "issued": int, "expires": int,
                   "nonce": str},
}
ROLES = {"observation": {"sensor"}, "proposal": {"planner"},
         "critique": {"critic"}, "approval": {"human", "planner"},
         "capability": {"gate"}}
# Planner is deliberately eligible for either role, never both on the same decision.
NOW = 1000
MAX_AGE = 100
TTL = 50
POLICY = "human-policy-v1"


class Denied(Exception):
    pass


def require(test, reason):
    if not test:
        raise Denied(reason)


def digest(domain, obj):
    raw = json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode("ascii")
    return sha256(b"A3Gate/wp3-offline/v1\0" + domain.encode("ascii") + b"\0" + raw).hexdigest()


@dataclass(frozen=True)
class Event:
    kind: str
    actor: str
    data: dict
    signature: bytes

    def key(self):
        return digest("event", [self.kind, self.actor, self.data])


def sign(keys, kind, actor, **data):
    event = Event(kind, actor, data, b"")
    return replace(event, signature=keys[actor].sign(bytes.fromhex(event.key())))


def verify(public, event, kind):
    require(type(event) is Event and event.kind == kind, "MISSING_OR_WRONG_TYPE")
    schema = SCHEMAS[kind]
    body = event.data
    require(type(body) is dict and body.keys() == schema.keys(), "SCHEMA")
    for field, typ in schema.items():
        value = body[field]
        require(type(value) is typ, "SCHEMA")
        if typ is str:
            require(value.isascii() and value.isprintable() and 0 < len(value) <= 96, "SCHEMA")
        if typ is int:
            require(0 <= value < 2**53, "SCHEMA")
    require(event.actor in public, "IDENTITY")
    try:
        public[event.actor].verify(event.signature, bytes.fromhex(event.key()))
    except pilot.binding.InvalidSignature:
        raise Denied("SIGNATURE") from None
    require(event.actor in ROLES[kind], "ROLE")
    return body


def root(observation, proposal, critique):
    return digest("candidate", [observation.key(), proposal.key(), critique.key()])


def validate(public, chain, now):
    observation, proposal, critique, approval = chain
    obs, cmd, review, consent = [verify(public, e, kind) for e, kind in zip(
        chain, ("observation", "proposal", "critique", "approval"))]
    require(cmd["evidence"] == observation.key() and review["proposal"] == proposal.key(),
            "PARENT")
    require((obs["run"], obs["target"]) == (cmd["run"], cmd["target"]), "SCOPE")
    require(0 <= now - obs["sample_ms"] <= MAX_AGE, "EVIDENCE_TIME")
    require(cmd["claimed_rate"] == obs["rate"], "CLAIM")
    require(not review["objection"], "OBJECTION")
    require(approval.actor != proposal.actor, "SEPARATION")
    require(cmd["quota"] in (20, 35, 50, 75, 100) and cmd["policy"] == POLICY, "POLICY")
    candidate = root(observation, proposal, critique)
    require(consent["candidate"] == candidate, "APPROVAL_BINDING")
    return candidate, cmd


def issue(public, gate, chain, now, nonce):
    candidate, _ = validate(public, chain, now)
    return sign(gate, "capability", "gate", candidate=candidate, approval=chain[3].key(),
                issued=now, expires=now + TTL, nonce=nonce)


def reserve(db, public, chain, capability, clock):
    # The trusted logical clock is sampled after acquiring the write lock.
    db.execute("BEGIN IMMEDIATE")
    try:
        now = clock()
        cap = verify(public, capability, "capability")
        require(cap["issued"] <= now < cap["expires"] <= cap["issued"] + TTL, "CAP_TIME")
        candidate, cmd = validate(public, chain, now)
        require(cap["candidate"] == candidate and cap["approval"] == chain[3].key(),
                "CAP_BINDING")
        require(not db.execute("SELECT 1 FROM reservations WHERE nonce=?",
                               (cap["nonce"],)).fetchone(), "NONCE_USED")
        require(not db.execute("SELECT 1 FROM reservations WHERE candidate=?",
                               (candidate,)).fetchone(), "CANDIDATE_USED")
        state = db.execute("SELECT status,version,policy,valid_until FROM targets WHERE name=?",
                           (cmd["target"],)).fetchone()
        require(state is not None, "TARGET")
        require(state[0] == "VERIFIED", "STATE_BLOCKED")
        require(state[1] == cmd["version"] and state[2] == cmd["policy"], "VERSION")
        require(now < state[3], "STATE_STALE")
        db.execute("INSERT INTO reservations VALUES (?,?,?)",
                   (cap["nonce"], candidate, cmd["target"]))
        db.execute("UPDATE targets SET status='PENDING' WHERE name=?", (cmd["target"],))
        db.commit()
        return "RESERVED"
    finally:
        if db.in_transaction:
            db.rollback()


def chain_for(keys, run="run-A", target="cell-A", quota=20, sample=970,
              operator="human", claimed=35, objection=False, parent=None, critic="critic"):
    obs = sign(keys, "observation", "sensor", run=run, target=target, sample_ms=sample, rate=35)
    cmd = sign(keys, "proposal", "planner", run=run, target=target, quota=quota,
               evidence=parent or obs.key(), claimed_rate=claimed, policy=POLICY, version=1)
    review = sign(keys, "critique", critic, proposal=cmd.key(), objection=objection)
    approval = sign(keys, "approval", operator, candidate=root(obs, cmd, review))
    return obs, cmd, review, approval

def exercise(folder):
    keys = {name: pilot.binding.Ed25519PrivateKey.generate()
            for name in ("sensor", "planner", "critic", "human", "gate")}
    public = {k: v.public_key() for k, v in keys.items()}
    gate = {"gate": keys["gate"]}
    original = chain_for(keys)
    token = issue(public, gate, original, NOW, "N1")
    results = []

    def attempt(db, name, expected, chain, cap=None, now=NOW, nonce="N1"):
        def snapshot():
            return (db.execute("SELECT * FROM targets ORDER BY name").fetchall(),
                    db.execute("SELECT * FROM reservations ORDER BY nonce").fetchall())
        before = snapshot()
        stage = "issue" if cap is None else "reserve"
        try:
            if cap is None:
                cap = issue(public, gate, chain, NOW, nonce)
            stage = "reserve"
            reason = reserve(db, public, chain, cap, lambda: now)
        except Denied as error:
            reason = str(error)
        after = snapshot()
        actual = stage + "/" + reason
        if reason == "RESERVED":
            target = chain[1].data["target"]
            states = [((r[0], "PENDING", *r[2:]) if r[0] == target else r) for r in before[0]]
            ledger = sorted(before[1] + [(cap.data["nonce"], root(*chain[:3]), target)])
            state_ok = after == (states, ledger)
        else:
            state_ok = before == after
        results.append(dict(case=name, expected=expected, observed=actual,
                            state_ok=state_ok, passed=actual == expected and state_ok))

    def new_db():
        path = folder / f"case-{len(results)}.db"
        pilot.initialize(path)
        db = pilot.open_db(path)
        db.execute("ALTER TABLE targets ADD COLUMN policy TEXT DEFAULT 'human-policy-v1'")
        db.execute("ALTER TABLE targets ADD COLUMN valid_until INTEGER DEFAULT 1200")
        return closing(db)

    for case, fields in [("A1", {"run": "run-B"}), ("A2", {"quota": 35}),
                         ("A3", {"target": "cell-B"}), ("A4", {"sample": 971})]:
        other = chain_for(keys, **fields)
        with new_db() as db:
            attempt(db, case + "_old_approval", "issue/APPROVAL_BINDING",
                    (*other[:3], original[3]))
            attempt(db, case + "_old_capability", "reserve/CAP_BINDING", other, token)
            attempt(db, case + "_new_authority", "reserve/RESERVED", other)

    bad_sig = replace(original[0], signature=bytes(64))
    with new_db() as db:
        for name, reason, chain in [
            ("A5_stale", "EVIDENCE_TIME", chain_for(keys, sample=899)),
            ("A5_future", "EVIDENCE_TIME", chain_for(keys, sample=1001)),
            ("A8_same_principal", "SEPARATION", chain_for(keys, operator="planner")),
            ("A8_missing_critic", "MISSING_OR_WRONG_TYPE", (*original[:2], None, original[3])),
            ("wrong_role", "ROLE", chain_for(keys, critic="sensor")),
            ("bad_signature", "SIGNATURE", (bad_sig, *original[1:])),
            ("wrong_type", "SCHEMA", chain_for(keys, quota=True)),
            ("wrong_parent", "PARENT", chain_for(keys, parent="unrelated")),
            ("unsupported_claim", "CLAIM", chain_for(keys, claimed=40)),
            ("unresolved_objection", "OBJECTION", chain_for(keys, objection=True)),
            ("outside_policy", "POLICY", chain_for(keys, quota=101)),
        ]:
            attempt(db, name, "issue/" + reason, chain)
        attempt(db, "A5_stale_at_reservation", "reserve/EVIDENCE_TIME",
                chain_for(keys, sample=901), now=1002)
        attempt(db, "expired_at_boundary", "reserve/CAP_TIME", original, token, now=1050)
        attempt(db, "before_issue", "reserve/CAP_TIME", original, token, now=999)
        attempt(db, "invalid_cap_signature", "reserve/SIGNATURE", original,
                replace(token, signature=bytes(64)))
        attempt(db, "last_valid_tick", "reserve/RESERVED", original, token, now=1049)
        attempt(db, "A7_nonce", "reserve/NONCE_USED", original, token, now=1049)
        attempt(db, "A7_candidate", "reserve/CANDIDATE_USED", original, now=1049, nonce="N2")
        attempt(db, "pending", "reserve/STATE_BLOCKED", chain_for(keys, run="run-C"),
                now=1049, nonce="N3")

        independent = chain_for(keys, run="run-D", target="cell-B")
        attempt(db, "A7_nonce_other_target", "reserve/NONCE_USED", independent, now=1049)
        attempt(db, "other_target_fresh_nonce", "reserve/RESERVED", independent,
                now=1049, nonce="N4")

    for name, assignment, reason in [
        ("A6_policy", "policy='human-policy-v2'", "VERSION"),
        ("A6_version", "version=2", "VERSION"),
        ("stale_state", "valid_until=1001", "STATE_STALE"),
        ("unknown", "status='UNKNOWN'", "STATE_BLOCKED"),
        ("diverged", "status='DIVERGED'", "STATE_BLOCKED"),
    ]:
        with new_db() as db:
            # Only fixed fixture assignments above, after issuing the original token.
            db.execute("UPDATE targets SET " + assignment + " WHERE name='cell-A'")
            attempt(db, name, "reserve/" + reason, original, token, now=1001)
    return results


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wp3-offline-monitor-") as folder:
        rows = exercise(Path(folder))
    passed = sum(r["passed"] for r in rows)
    print(json.dumps({
        "scope": "Synthetic signed chain and local reservation. No E2 dispatch.",
        "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
        "cryptography": pilot.binding.cryptography.__version__,
        "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "reservation_script_sha256": PIN, "approval_script_sha256": pilot.PILOT,
        "checks": rows, "passed": passed, "total": len(rows)
    }, indent=2))
    if passed != len(rows):
        raise SystemExit(1)
