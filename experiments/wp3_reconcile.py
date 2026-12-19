#!/usr/bin/env python3
"""Offline reconciliation of an uncertain local reservation. Synthetic inputs only."""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PIN = "5d26d21eb5cd0f5c9975dfae40016a3dcbbbdf32b52963ebb0ffce54c164e6aa"
if sha256((HERE / "wp3_handoff.py").read_bytes()).hexdigest() != PIN:
    raise SystemExit("Unexpected handoff fixture")
sys.path.insert(0, str(HERE))
import wp3_handoff as h

m, f = h.m, h.f
# The controller supplies these trusted inputs outside the submitted events.
TARGET = "cell-A"
RESTART, NOW = 1002, 1110
BASELINE = 100
READ = {"target": str, "candidate": str, "owner": str, "version": int,
        "policy": str, "sample": int, "quota": int, "qualified": bool}
AUTH = {"readback": str, "issued": int, "expires": int}


def verify(public, event, kind, role, schema):
    m.require(type(event) is m.Event and event.kind == kind and event.actor == role, "ROLE")
    body = event.data
    m.require(type(body) is dict and body.keys() == schema.keys()
              and all(type(body[k]) is typ for k, typ in schema.items()), "SCHEMA")
    try:
        public[role].verify(event.signature, bytes.fromhex(event.key()))
    except m.pilot.binding.InvalidSignature:
        raise m.Denied("SIGNATURE") from None
    return body


def reconcile(db, public, observation, authority, clock):
    """A single approved baseline for a single target. No external actuation."""
    db.execute("BEGIN IMMEDIATE")
    try:
        now = clock()
        row = db.execute("""SELECT t.status,t.version,t.policy,o.nonce,r.candidate
            FROM targets t LEFT JOIN owner o ON o.target=t.name
            LEFT JOIN reservations r ON r.nonce=o.nonce AND r.target=t.name
            WHERE t.name=?""", (TARGET,)).fetchone()
        m.require(row is not None and row[0] == "UNKNOWN", "STATE")
        read = verify(public, observation, "readback", "observer", READ)
        auth = verify(public, authority, "reconcile", "recovery", AUTH)
        m.require(auth["readback"] == observation.key(), "BINDING")
        m.require(read["target"] == TARGET, "TARGET")
        m.require((read["owner"], read["candidate"]) == row[3:], "OWNER")
        m.require((read["version"], read["policy"]) == row[1:3], "VERSION")
        m.require(RESTART < read["sample"] <= now and now - read["sample"] <= m.MAX_AGE,
                  "READ_TIME")
        m.require(read["sample"] <= auth["issued"] <= now < auth["expires"]
                  <= auth["issued"] + m.TTL, "AUTH_TIME")
        m.require(read["qualified"], "QUALITY")
        m.require(read["quota"] == BASELINE, "BASELINE")
        # Neither a receipt nor elapsed time is a read-back. Keep the old ledger.
        until = min(read["sample"] + m.MAX_AGE + 1, auth["expires"])
        db.execute("INSERT INTO recovery VALUES (?,?,?,?,?)",
                   (row[3], observation.key(), authority.key(), row[1] + 1, now))
        db.execute("DELETE FROM owner WHERE target=?", (TARGET,))
        db.execute("""UPDATE targets SET status='VERIFIED', version=version+1,
                      valid_until=? WHERE name=?""", (until, TARGET))
        db.commit()
        return "RECONCILED"
    except m.Denied as e:
        return str(e)
    finally:
        if db.in_transaction:
            db.rollback()


def signed_bundle(keys, public, run, nonce, version, tick):
    obs, proposal, _, _ = m.chain_for(keys, run=run, sample=tick - 1, quota=35)
    proposal = m.sign(keys, "proposal", "planner", **dict(proposal.data, version=version))
    critique = m.sign(keys, "critique", "critic", proposal=proposal.key(), objection=False)
    approval = m.sign(keys, "approval", "human", candidate=m.root(obs, proposal, critique))
    chain = (obs, proposal, critique, approval)
    return chain + (m.issue(public, {"gate": keys["gate"]}, chain, tick, nonce),)


def scenario(folder, fault):
    folder.mkdir()
    keys = {a: m.pilot.binding.Ed25519PrivateKey.generate()
            for a in (*h.ACTORS, "observer", "recovery")}
    public = {a: k.public_key() for a, k in keys.items()}
    registry = {a: public[a].public_bytes(h.Encoding.Raw, h.PublicFormat.Raw).hex()
                for a in h.ACTORS}
    (folder / "registry.json").write_text(json.dumps(registry))
    path = folder / "state.db"
    f.initialize(path)
    with closing(m.pilot.open_db(path)) as db:
        db.execute("""CREATE TABLE recovery(nonce TEXT PRIMARY KEY, observation TEXT UNIQUE,
                      approval TEXT UNIQUE, version INTEGER, tick INTEGER)""")
    first = signed_bundle(keys, public, "original", "N1", 1, 1000)
    candidate = m.root(*first[:3])
    f.check(h.launch(folder, fault, h.encode(first), 1000, 1001) == f"EXIT_{h.EXIT[fault]}", fault)
    f.check(h.launch(folder, "recover", "", RESTART, RESTART) == "UNKNOWN", fault)
    receipts = [("N1", TARGET, 35)] if fault == "after_record" else []
    old = [("N1", candidate, TARGET)]
    results = []

    def snapshot():
        with closing(m.pilot.open_db(path)) as db:
            f.check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity")
            return (*f.snapshot(db), db.execute("SELECT * FROM recovery").fetchall())

    def observe(**overrides):
        fields = dict(target=TARGET, candidate=candidate, owner="N1", version=1,
                      policy=m.POLICY, sample=1108, quota=BASELINE, qualified=True)
        return m.sign(keys, "readback", "observer", **dict(fields, **overrides))

    def approve(event, signer="recovery", issued=1109, expires=1159):
        return m.sign(keys, "reconcile", signer, readback=event.key(), issued=issued, expires=expires)

    good = observe()
    consent = approve(good)
    expected = ([(TARGET, "UNKNOWN", 1, m.POLICY, 1200),
                  ("cell-B", "VERIFIED", 1, m.POLICY, 1200)],
                old, [(TARGET, "N1")], receipts, [])
    f.check(snapshot() == expected, "initial recovery state")

    def check(name, reason, outcome):
        actual = snapshot()
        f.check(reason == outcome and actual == expected, f"{fault}/{name}: {reason}")
        results.append(dict(case=name, outcome=reason, status=actual[0][0][1],
                            version=actual[0][0][2], receipts=len(actual[3])))

    def attempt(name, event, auth, reason, tick=NOW):
        with closing(m.pilot.open_db(path)) as db:
            verdict = reconcile(db, public, event, auth, lambda: tick)
        check(name, verdict, reason)

    # The restart tick itself is too early even with a current approval.
    early = observe(sample=RESTART)
    attempt("at_restart", early, approve(early, issued=1003, expires=1053), "READ_TIME", 1004)
    for name, delta, outcome in [
        ("stale", dict(sample=1009), "READ_TIME"), ("future", dict(sample=1111), "READ_TIME"),
        ("wrong_target", dict(target="cell-B"), "TARGET"),
        ("wrong_owner", dict(owner="N0"), "OWNER"),
        ("wrong_candidate", dict(candidate="0"*64), "OWNER"),
        ("old_version", dict(version=0), "VERSION"),
        ("old_policy", dict(policy="old"), "VERSION"),
        ("insufficient", dict(qualified=False), "QUALITY"),
        ("wrong_baseline", dict(quota=35), "BASELINE"),
        ("boolean_version", dict(version=True), "SCHEMA"),
    ]:
        event = observe(**delta)
        attempt(name, event, approve(event), outcome)
    attempt("readback_only", good, None, "ROLE")
    attempt("observer_self_approval", good, approve(good, signer="observer"), "ROLE")
    attempt("different_readback", observe(sample=1107), consent, "BINDING")
    attempt("bad_readback", replace(good, signature=bytes(64)), consent, "SIGNATURE")
    attempt("bad_approval", good, replace(consent, signature=bytes(64)), "SIGNATURE")
    attempt("approval_expired", good, approve(good, expires=NOW), "AUTH_TIME")
    attempt("approval_predates_sample", good, approve(good, issued=1107, expires=1157), "AUTH_TIME")
    attempt("approval_overlong", good, approve(good, expires=1160), "AUTH_TIME")
    attempt("approval_future", good, approve(good, issued=1111), "AUTH_TIME")
    audit = [("N1", good.key(), consent.key(), 2, NOW)]
    expected = ([(TARGET, "VERIFIED", 2, m.POLICY, 1159), expected[0][1]], old, [], receipts, audit)
    attempt("approved_baseline", good, consent, "RECONCILED")
    attempt("repeat_approval", good, consent, "STATE")

    def request(name, nonce, version, want):
        bundle = signed_bundle(keys, public, "next", nonce, version, 1112)
        check(name, h.launch(folder, "normal", h.encode(bundle), 1112, 1113), want)

    request("reused_nonce", "N1", 2, "NONCE_USED")
    request("prior_version", "N2", 1, "VERSION")
    new = signed_bundle(keys, public, "next", "N2", 2, 1112)
    expected = ([(TARGET, "PENDING", 2, m.POLICY, 1159), expected[0][1]],
                old + [("N2", m.root(*new[:3]), TARGET)], [(TARGET, "N2")],
                receipts + [("N2", TARGET, 35)], audit)
    check("new_version", h.launch(folder, "normal", h.encode(new), 1112, 1113), "RECORDED")
    return results


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wp3-reconcile-") as tmp:
        branches = {fault: scenario(Path(tmp) / fault, fault) for fault in h.EXIT}
    f.check(branches["after_reserve"] and all(len(v) == 25 for v in branches.values()), "steps")
    print(json.dumps(dict(scope="Synthetic baseline reconciliation only, one OS account",
                          script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                          handoff_sha256=PIN, branches=branches), indent=2))
