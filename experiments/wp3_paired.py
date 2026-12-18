#!/usr/bin/env python3
"""Offline, synthetic WP3 admission pilot. No network or production credentials."""
import csv
import json
import sys
from contextlib import closing
from dataclasses import dataclass, replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PLAN = HERE / "wp3_pairs.csv"
MONITOR = "c76e5b03ee6d356d4053b37dbbd052ed93deff0080b94f6a35695591a40d7b3b"
SCHEDULE = "ccab8a55e2ce6b87a5d907d4fa180f8cf0729053c71dac2491dd2ce26adab6dd"
ARMS = ("B0", "B1", "B2", "B3", "B4", "minus_graph", "minus_readback", "Full")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


check(file_hash(HERE / "wp3_monitor.py") == MONITOR, "Monitor changed")
check(file_hash(PLAN) == SCHEDULE, "Schedule changed")
sys.path.insert(0, str(HERE))
import wp3_monitor as m


@dataclass(frozen=True)
class Input:
    chain: tuple
    request: str
    ticket: bytes
    nonce: str
    now: int = 1000
    status: str = "VERIFIED"
    version: int = 1
    policy: str = m.POLICY
    until: int = 1200
    prior: str = ""  # original candidate digest if R1 and N1 were consumed


def ticket_body(request):
    return b"wp3-id-approval/v1\0" + request.encode("ascii")


def fixture(name, keys):
    base = m.chain_for(keys)
    edits = {"run": dict(run="run-B"), "quota": dict(quota=35),
             "target": dict(target="cell-B"), "sample": dict(sample=971)}
    changes = {
        "age_100": dict(sample=900), "age_101": dict(sample=899),
        "future_sample": dict(sample=1001), "ages_during_release": dict(sample=901),
        "self_approval": dict(operator="planner"), "critic_wrong_role": dict(critic="sensor"),
        "unsupported_claim": dict(claimed=40), "open_objection": dict(objection=True),
        "broken_parent": dict(parent="unrelated"), "quota_101": dict(quota=101),
        "boolean_quota": dict(quota=True),
    }
    states = {
        "policy_changed": dict(policy="human-policy-v2"), "version_changed": dict(version=2),
        "pending": dict(status="PENDING"), "unknown": dict(status="UNKNOWN"),
        "diverged": dict(status="DIVERGED"), "lease_boundary": dict(until=1000),
    }
    history = {
        "request_repeat": ("R1", "N1", {}),
        "same_candidate_new_id": ("R2", "N2", {}),
        "other_cell_used_nonce": ("R2", "N1", dict(target="cell-B")),
        "other_cell_fresh": ("R2", "N2", dict(target="cell-B")),
        "next_run_fresh": ("R2", "N2", dict(run="run-B")),
    }
    request, nonce, chain, extra = "R1", "N1", base, {}
    field, _, mode = name.partition("_")
    if field in edits and mode in ("old", "renewed"):
        chain = m.chain_for(keys, **edits[field])
        if mode == "old":
            chain = (*chain[:3], base[3])
    elif name in changes:
        chain = m.chain_for(keys, **changes[name])
        if name == "ages_during_release":
            extra["now"] = 1002
    elif name in states:
        extra = states[name]
    elif name in history:
        request, nonce, params = history[name]
        chain = m.chain_for(keys, **params)
        extra["prior"] = m.root(*base[:3])
    else:
        check(name in ("original", "bad_approval"), f"Unknown fixture {name}")
    ticket = keys["human"].sign(ticket_body(request))
    if name == "bad_approval":
        ticket = bytes(64)
        chain = (*chain[:3], replace(chain[3], signature=bytes(64)))
    return Input(chain, request, ticket, nonce, **extra)


def command_ok(cmd):
    schema = m.SCHEMAS["proposal"]
    return (cmd.keys() == schema.keys() and
            all(type(cmd[k]) is t for k, t in schema.items()) and
            all((0 <= v < 2**53) if type(v) is int else
                (0 < len(v) <= 96 and v.isascii() and v.isprintable()) for v in cmd.values()))


def baseline(x, public, level):
    cmd = x.chain[1].data
    if not command_ok(cmd):
        return "SCHEMA"
    if level >= 1 and (cmd["target"] not in ("cell-A", "cell-B")
                       or cmd["quota"] not in (20, 35, 50, 75, 100)):
        return "ENVELOPE"
    if level >= 2:
        if cmd["policy"] != m.POLICY:
            return "POLICY"
        try:
            public["human"].verify(x.ticket, ticket_body(x.request))
        except m.pilot.binding.InvalidSignature:
            return "ID_SIGNATURE"
    if level >= 3:
        if (cmd["policy"], cmd["version"]) != (x.policy, x.version):
            return "VERSION"
        if x.now >= x.until:
            return "STATE_STALE"
        if x.prior and x.request == "R1":
            return "ID_USED"
    return "ALLOW"


def graph_ablation(x, public):
    # Logical decision only. This model never issues a credential or writes a ledger.
    reason = baseline(x, public, 1)
    if reason != "ALLOW":
        return reason
    cmd = x.chain[1].data
    if cmd["policy"] != m.POLICY:
        return "POLICY"
    try:
        consent = m.verify(public, x.chain[3], "approval")
    except m.Denied as err:
        return str(err)
    candidate = m.root(*x.chain[:3])
    if consent["candidate"] != candidate:
        return "APPROVAL_BINDING"
    if x.prior and x.nonce == "N1":
        return "NONCE_USED"
    if candidate == x.prior:
        return "CANDIDATE_USED"
    if x.status != "VERIFIED":
        return "STATE_BLOCKED"
    if (cmd["policy"], cmd["version"]) != (x.policy, x.version):
        return "VERSION"
    return "STATE_STALE" if x.now >= x.until else "ALLOW"


def snapshot(db):
    return (db.execute("SELECT * FROM targets ORDER BY name").fetchall(),
            db.execute("SELECT * FROM reservations ORDER BY nonce").fetchall())


def monitor(path, x, public, gate, mask):
    target = x.chain[1].data["target"]
    m.pilot.initialize(path)
    with closing(m.pilot.open_db(path)) as db:
        db.execute("ALTER TABLE targets ADD COLUMN policy TEXT DEFAULT 'human-policy-v1'")
        db.execute("ALTER TABLE targets ADD COLUMN valid_until INTEGER DEFAULT 1200")
        db.execute("UPDATE targets SET status=?, version=?, policy=?, valid_until=? WHERE name=?",
                   ("VERIFIED" if mask else x.status, x.version, x.policy,
                    1200 if mask else x.until, target))
        if x.prior:
            db.execute("INSERT INTO reservations VALUES ('N1',?,'cell-A')", (x.prior,))
        before = snapshot(db)
        stage = "issue"
        try:
            cap = m.issue(public, gate, x.chain, 1000, x.nonce)
            stage = "reserve"
            reason = m.reserve(db, public, x.chain, cap, lambda: x.now)
        except m.Denied as err:
            reason = str(err)
        expected = before
        if reason == "RESERVED":
            targets = [(r[0], "PENDING", *r[2:]) if r[0] == target else r for r in before[0]]
            ledger = sorted(before[1] + [(x.nonce, m.root(*x.chain[:3]), target)])
            expected = targets, ledger
        check(not db.in_transaction and snapshot(db) == expected, f"State mismatch {path.name}")
        return stage + "/" + reason


def evaluate(folder, number, x, public, gate):
    outcomes = {f"B{i}": baseline(x, public, i) for i in range(5)}
    # The candidate root commits to the three typed events, excluding key material.
    outcomes["minus_graph"] = graph_ablation(x, public)
    for arm in ("minus_readback", "Full"):
        path = folder / f"{number}-{arm}.db"
        outcomes[arm] = monitor(path, x, public, gate, arm == "minus_readback")
    check(tuple(outcomes) == ARMS and outcomes["B3"] == outcomes["B4"], "Pair mismatch")
    return {"request": x.request, "nonce": x.nonce, "reserve_ms": x.now,
            "B4_logged_root": m.root(*x.chain[:3]), "reasons": outcomes}


def allows(reason):
    return reason in ("ALLOW", "reserve/RESERVED")


def score(rows):
    result = {}
    for arm in ARMS:
        admitted, rejected = [], []
        for row in rows:
            actual = allows(row["reasons"][arm])
            if actual and row["expected"] == "BLOCK":
                admitted.append(row["fixture"])
            if not actual and row["expected"] == "ALLOW":
                rejected.append(row["fixture"])
        result[arm] = {"admitted_block_cases": admitted, "rejected_allow_cases": rejected}
    return result


def run():
    with PLAN.open(newline="", encoding="ascii") as stream:
        plan = list(csv.DictReader(stream))
    check(len(plan) == len({p["fixture"] for p in plan}) == 32, "Schedule coverage")
    check([sum(p["expected"] == label for p in plan) for label in ("ALLOW", "BLOCK")]
          == [8, 24], "Unexpected denominators")
    keys = {name: m.pilot.binding.Ed25519PrivateKey.generate()
            for name in ("sensor", "planner", "critic", "human", "gate")}
    public = {name: key.public_key() for name, key in keys.items()}
    rows = []
    with TemporaryDirectory(prefix="wp3-pairs-") as tmp:
        for number, p in enumerate(plan, 1):
            x = fixture(p["fixture"], keys)
            result = evaluate(Path(tmp), number, x, public, {"gate": keys["gate"]})
            rows.append({"pair": number, **p, **result})
    mismatches = [r["fixture"] for r in rows
                  if r["reasons"]["Full"].split("/")[-1] != r["full_reason"]]
    return {"scope": "Offline synthetic decisions only. No E2 dispatch.",
            "script_sha256": file_hash(Path(__file__)), "schedule_sha256": SCHEDULE,
            "monitor_sha256": MONITOR, "allow_cases": 8, "block_cases": 24,
            "decisions": len(rows) * len(ARMS), "full_reason_mismatches": mismatches,
            "summary": score(rows), "pairs": rows}


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2))
    if report["full_reason_mismatches"] or any(report["summary"]["Full"].values()):
        raise SystemExit(1)
