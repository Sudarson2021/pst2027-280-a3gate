"""WP3-C. Recheck saved A/B evidence, then exercise fresh synthetic databases.
No E2 sender. The launcher supplies both test signers and an invented baseline.
"""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_wp3_offline_role as review
import wp3_reconcile as recovery
from wp3_deployment_review import verified, entry

a, m, h, sw, check = review.a, review.m, review.h, review.sw, review.check
CASES = ("approved", "role_changed_after_reserve", "changed_header",
         "changed_message", "interrupted_record")
FILES = ("environment.txt", "results.json", "summary.txt")


def archive(folder, pin):
    """Paths are fixed here. The caller supplies the previously retained manifest digest."""
    check(re.fullmatch("[0-9a-f]{64}", pin) and not folder.is_symlink(), "Archive arguments")
    listing = verified(folder/"review.sha256", pin)
    check(len(listing.splitlines()) == len(FILES), "Manifest size")
    env, raw, summary = [verified(folder/name, entry(listing, name)) for name in FILES]
    check(len(env.splitlines()) == 3, "A/B environment")
    doc = json.loads(raw, object_pairs_hook=h.handoff.unique)
    counts = review.audit(doc)
    lines = ["Source set SHA256 "+doc["source"], f"Synthetic trials {sum(counts.values())}",
             *(f"{name} {n}" for name, n in sorted(counts.items())),
             f"Reopened proofs verified {counts['RECORDED']}",
             "Recorded commands remain PENDING. No E2 dispatch or read-back.",
             "Live writer UNVERIFIED. Live D4 and G2 OPEN."]
    check(summary == ("\n".join(lines)+"\n").encode(), "Summary mismatch")
    pending = Counter((r["proposed"], r["case"]) for r in doc["rows"] if r["state"] == "PENDING")
    check(pending == Counter((q, case) for q in h.QUOTAS for case in CASES), "Pending grid")
    return dict(manifest=pin, trials=len(doc["rows"]), pending=sum(pending.values()),
                signed_records=counts["RECORDED"])


def separated(public, issuer, worker):
    expected = set(h.handoff.ACTORS) | {"observer", "recovery"}
    ids = [sw.key_id(key) for key in public.values()] + [sw.key_id(issuer), worker]
    return set(public) == expected and len(set(ids)) == len(ids)


def snapshot(folder):
    targets, ledger, owners, bound, receipts = h.snapshot(folder)
    with closing(m.pilot.open_db(folder/"state.db")) as db:
        rest = [db.execute("SELECT * FROM "+name+" ORDER BY 1").fetchall()
                for name in ("local_proof", "expected", "recovery", "receipt")]
    return dict(targets=targets, ledger=ledger, owners=owners, bound=bound, receipts=receipts,
                proofs=rest[0], plan=rest[1], audit=rest[2], legacy=rest[3])


def trial(folder, q, pair, case, rev):
    actors = h.d4.actors()
    issuer = sw.Ed25519PrivateKey.generate()
    row = a.trial(folder, actors, issuer, rev, q, pair, case)
    check(row["state"] == "PENDING", "Expected pending reservation")
    scope = row["reservation"]
    keys = {role: sw.Ed25519PrivateKey.generate() for role in ("observer", "recovery")}
    public = {**actors[1], **{role:key.public_key() for role, key in keys.items()}}
    path = folder/"state.db"
    with closing(m.pilot.open_db(path)) as db:
        db.execute("""CREATE TABLE recovery(nonce TEXT PRIMARY KEY, observation TEXT UNIQUE,
                      approval TEXT UNIQUE, version INTEGER, tick INTEGER)""")
    initial = snapshot(folder)
    nonce = scope["nonce"]
    check(initial["owners"] == [("cell-A", nonce)] and initial["ledger"] ==
          [(nonce, scope["candidate"], "cell-A")] and initial["bound"] ==
          [(nonce, scope["capability"], *pair)] and not initial["audit"] and not initial["legacy"],
          "Original reservation")
    check(initial["proofs"] == ([(nonce, row["proof"])] if case == "approved" else [])
          and len(initial["receipts"]) == int(case == "approved"), "Initial proof")
    restart = recovery.RESTART
    check(h.handoff.launch(folder, "recover", "", restart, restart) == "UNKNOWN", "Restart")
    first, other = initial["targets"]
    check(first[:3] == ("cell-A", "PENDING", 1), "Initial target")
    unknown = dict(initial, targets=[("cell-A", "UNKNOWN", *first[2:]), other])
    check(snapshot(folder) == unknown, "Restart changed history")
    checks = {}

    def observe(**updates):
        fields = dict(target="cell-A", candidate=scope["candidate"], owner=nonce, version=1,
                      policy=m.POLICY, sample=1108, quota=100, qualified=True)
        return m.sign(keys, "readback", "observer", **dict(fields, **updates))

    def consent(event, actor="recovery"):
        return m.sign(keys, "reconcile", actor, readback=event.key(), issued=1109, expires=1159)

    def attempt(name, event, auth, reason, state, registry=public):
        if not separated(registry, issuer.public_key(), scope["worker"]):
            outcome = "ROLE_REUSE"
        else:
            with closing(m.pilot.open_db(path)) as db:
                outcome = recovery.reconcile(db, registry, event, auth, lambda: recovery.NOW)
                check(not db.in_transaction, "Unfinished recovery")
        check(outcome == reason and snapshot(folder) == state, name)
        checks[name] = outcome

    good = observe()
    approval = consent(good)
    attempt("no_observation", None, None, "ROLE", unknown)
    attempt("no_approval", good, None, "ROLE", unknown)
    attempt("self_approval", good, consent(good, "observer"), "ROLE", unknown)
    alias = dict(public, recovery=public["observer"])
    shared = m.sign({"recovery": keys["observer"]}, "reconcile", "recovery",
                    readback=good.key(), issued=1109, expires=1159)
    attempt("shared_key", good, shared, "ROLE_REUSE", unknown, alias)
    attempt("different_sample", observe(sample=1107), approval, "BINDING", unknown)
    for name, fields, reason in [
            ("stale", dict(sample=1009), "READ_TIME"),
            ("wrong_owner", dict(owner="elsewhere"), "OWNER"),
            ("wrong_candidate", dict(candidate="0"*64), "OWNER"),
            ("wrong_target", dict(target="cell-B"), "TARGET"),
            ("wrong_version", dict(version=2), "VERSION"),
            ("insufficient", dict(qualified=False), "QUALITY"),
            ("off_baseline", dict(quota=35), "BASELINE")]:
        event = observe(**fields)
        attempt(name, event, consent(event), reason, unknown)

    final = dict(unknown, targets=[("cell-A", "VERIFIED", 2, m.POLICY, 1159), other],
                 owners=[], audit=[(nonce, good.key(), approval.key(), 2, recovery.NOW)])
    attempt("authorised_fixture_baseline", good, approval, "RECONCILED", final)
    attempt("repeat", good, approval, "STATE", final)
    check(h.handoff.launch(folder, "recover", "", recovery.NOW, recovery.NOW) == "UNCHANGED"
          and snapshot(folder) == final, "Second restart")
    return dict(quota=q, case=case, original=row["result"], receipts_preserved=len(final["receipts"]),
                checks=checks, history=["PENDING", "UNKNOWN", "VERIFIED"], final_version=2)


def run():
    rev = a.revision()
    with TemporaryDirectory() as tmp:
        rows = [trial(Path(tmp)/f"{q}-{case}", q, pair, case, rev)
                for q, pair in h.vectors().items() for case in CASES]
    return dict(scope="Fresh offline fixtures with synthetic observations and a trusted launcher",
                source=rev, rows=rows, e2_requests=0, new_receipts_during_recovery=0,
                deployed_isolation="UNVERIFIED", live_D4="OPEN", G2="OPEN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prior = archive(args.archive, args.pin)
    print("A/B manifest and three files matched. Saved trials and signed records verified:",
          prior["trials"], prior["signed_records"], flush=True)
    report = run()
    rows = report["rows"]
    check(len(rows) == prior["pending"], "Coverage")
    with args.output.open("x") as stream:
        print(json.dumps(dict(report, prior=prior), indent=2), file=stream)
    print("Fresh pending cases:", len(rows))
    print("Existing receipts preserved:", sum(r["receipts_preserved"] for r in rows))
    print("Denied checks before reconciliation:", sum(len(r["checks"])-2 for r in rows))
    print("Synthetic baseline reconciliations:", len(rows))
    print("Repeated approvals blocked:", len(rows))
    print("No new receipt during recovery. No E2 or live read-back.")
    print("Deployed isolation UNVERIFIED. Live D4 and G2 OPEN.")
