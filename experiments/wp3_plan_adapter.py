"""Recording-only adapter for synthetic WP2 slots. No sender or network access."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_attribution as attr
import wp3_receipt_recovery as rec

h, m, sw, check = rec.h, rec.m, rec.sw, rec.check
REPORT = attr.order.E / "wp3_plan_adapter_20261227.json"
EXPECTED = {
    "original": ("RECORDED", "PENDING", "RECORD_AND_PROOF"),
    "other_run_baseline": ("RECORDED", "PENDING", "RECORD_AND_PROOF"),
    "other_run": ("PLAN_MISMATCH", "VERIFIED", "NO_RECORD"),
    "missing_plan": ("PLAN_MISSING", "VERIFIED", "NO_RECORD"),
    "changed_before_record": ("PLAN_MISMATCH", "PENDING", "NO_RECORD"),
}


def install(db, expected):
    """One trusted slot per isolated trial. Never obtain the slot from the offered bundle."""
    db.execute("CREATE TABLE expected(slot INTEGER PRIMARY KEY CHECK(slot=1), candidate TEXT NOT NULL)")
    if expected is not None:
        db.execute("INSERT INTO expected VALUES (1, ?)", (expected,))
    for table in ("reservations", "byte_receipt"):
        db.execute(f"""CREATE TRIGGER check_{table} BEFORE INSERT ON {table} BEGIN
            SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM expected WHERE slot=1)
                THEN RAISE(ABORT, 'PLAN_MISSING')
                WHEN NEW.candidate IS NOT (SELECT candidate FROM expected WHERE slot=1)
                THEN RAISE(ABORT, 'PLAN_MISMATCH') END;
            END""")
    db.commit()


def trial(folder, actors, expected, other, offered, pair, mode):
    check(mode in EXPECTED and expected != other, "Trial definition")
    keys, public = actors
    q = offered[1].data["quota"]
    h.initialize(folder, public)
    path = folder/"state.db"
    ticket = None
    with closing(m.pilot.open_db(path)) as db:
        db.execute("CREATE TABLE local_proof(nonce TEXT PRIMARY KEY NOT NULL, signature TEXT NOT NULL)")
        if mode != "other_run_baseline":
            install(db, None if mode == "missing_plan" else expected)
        try:
            check(h.reserve(db, public, offered, q, pair) == "RESERVED", "Local reservation")
            if mode == "changed_before_record":
                db.execute("UPDATE expected SET candidate=? WHERE slot=1", (other,))
                db.commit()
            raw = h.writer.frame(offered, *pair)
            signer = sw.Ed25519PrivateKey.generate()
            ticket = rec.link.assign(keys["gate"], sw.key_id(signer.public_key()), raw)
            result = sw.record_assigned(db, public, signer, ticket, raw,
                stage=lambda conn, nonce: rec.stage(conn, nonce, signer, ticket))
        except sqlite3.IntegrityError as exc:
            if str(exc) not in ("PLAN_MISSING", "PLAN_MISMATCH"):
                raise
            result = str(exc)
        check(not db.in_transaction, "Unfinished transaction")
    targets, reservations, owners, approved, receipts = h.snapshot(folder)
    state = dict((r[0],r[1]) for r in targets)["cell-A"]
    with closing(m.pilot.open_db(path)) as db:
        if ticket is None:
            check(not any((reservations, owners, approved, receipts)) and
                  not db.execute("SELECT 1 FROM local_proof").fetchall(), "Reservation residue")
            evidence = "NO_RECORD"
        else:
            wanted = h.expected_receipt(offered, pair)
            check(reservations == [(wanted[0], wanted[4], "cell-A")] and
                  owners == [("cell-A", wanted[0])] and
                  approved == [(wanted[0], wanted[6], *pair)], "Reservation differs")
            evidence, _ = rec.recover(db, public, offered, pair, ticket)
    actual = (result, state, evidence)
    check(actual == EXPECTED[mode], "Unexpected outcome for " + mode)
    return actual


def run():
    data, _ = attr.inputs()
    actors, vectors = h.d4.actors(), h.vectors()
    # Both arms use the same bundles. The plan is fixed before selecting an input.
    bundles = {(run,i): h.issue(actors, q, run=f"r{run}-p{i}", nonce=f"n{run}-{i}")
               for i,q,*_ in data for run in (1,2)}
    plan = {k: m.root(*v[:3]) for k,v in bundles.items()}
    check(len(set(plan.values())) == 100, "Expected distinct candidates")
    counts = Counter()
    with TemporaryDirectory() as tmp:
        for key, original in bundles.items():
            run_id, pos = key
            alternate = (3-run_id, pos)
            other = bundles[alternate]
            q = original[1].data["quota"]
            check(q == other[1].data["quota"], "Unequal quotas")
            for mode in EXPECTED:
                offered = other if mode in ("other_run", "other_run_baseline") else original
                folder = Path(tmp)/f"{run_id}-{pos}-{mode}"
                outcome = trial(folder, actors, plan[key], plan[alternate], offered, vectors[q], mode)
                counts[(mode, *outcome)] += 1
    rows = [[*k, n] for k, n in counts.items()]
    check(rows == [[k, *v, 100] for k,v in EXPECTED.items()], "Coverage")
    return dict(scope="One synthetic slot per database. Logical clock, disposable keys, one process.",
                columns=["condition", "result", "target", "reopened", "count"], rows=rows,
                positions_per_run=50, runs=2, synthetic_trials=sum(counts.values()),
                new_radio_trials=0, e2_requests=0, deployment="UNVERIFIED", live_D4="OPEN", G2="OPEN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    files = attr.laptop_receipt(json.loads(attr.LAPTOP.read_bytes()))
    print("Reconstructed laptop attribution manifest matched.")
    if args.archive:
        attr.original(args.archive, files)
        print("Original attribution manifest and four files matched.")
    report = run()
    raw = (json.dumps(report, indent=2)+"\n").encode()
    check(raw == REPORT.read_bytes(), "Reference mismatch")
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(raw)
    print(*report["columns"])
    for row in report["rows"]:
        print(*row)
    print("500 synthetic trials. No dispatch. Deployment UNVERIFIED. Live D4 and G2 OPEN.")
