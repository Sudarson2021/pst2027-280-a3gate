"""Synthetic local SQLite receipt recovery. No dispatch, service or radio interface."""
import argparse
from contextlib import closing
from itertools import product
import json
import os
from pathlib import Path
import select
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wp3_signed_link as link
from wp3_deployment_review import verified

h, sw, check, m = link.h, link.sw, link.check, link.m
META = h.d4.E / "wp3_signed_link_laptop_20261227.json"
REPORT = h.d4.E / "wp3_receipt_recovery_20261227.json"
PIN = "bb87c35b512bed1494ff18e284e4aa80e64de449cdd99e28940afa56532ac0b6"
FILES = ("environment.txt", "tests.txt", "run/public_keys.json", "run/proofs.json",
         "run/results.json", "summary.txt", "verification.txt")
MODES = ("post_commit", "same_transaction")
CUTS = {"before_commit": 81, "after_commit": 82, "before_reply": 83, "normal": 0}
DOMAIN = "writer-prepared-v1"
# Separate storage control. Keep the two original modes and their 40 rows unchanged.
SPLIT = "second_transaction"


def prior(folder=None):
    doc = json.loads(META.read_bytes())
    report = link.audit(link.ARCHIVE)
    check(doc["reported_manifest_sha256"] == PIN and doc["manifest_entries"] == len(FILES)
          and doc["tests_passed"] == 11 and doc["counts"] == report["counts"]
          and sum(doc["counts"].values()) == doc["attempts"] == 35
          and doc["saved_signatures_verified"] == report["reopened_receipts"] == 5
          and doc["result_table_byte_match"] is True and doc["e2_requests"] == 0
          and doc["live_writer"] == "UNVERIFIED" and doc["G2"] == "OPEN", "Prior scope")
    if folder is None:
        return
    lines = verified(folder/"signed-link.sha256", PIN).decode().splitlines()
    for name, line in zip(FILES, lines, strict=True):
        digest, path = line.split("  ", 1)
        check(path == name, "Archive layout")
        data = verified(folder/name, digest)
        if name == "environment.txt":
            check(data.decode().splitlines() == [doc["commit"], doc["utc"], *doc["environment"]],
                  "Laptop environment")
        if name == "run/results.json":
            check(data == (link.ARCHIVE/"results.json").read_bytes(), "Prior result table")
    check(link.audit(folder/"run") == report, "Prior proofs")


def prepared(ticket):
    # A pre-commit signature cannot assert that COMMIT completed.
    return {"ticket": ticket, "phase": "PREPARED", "logical_ms": sw.TICK}


def sign_preparation(db, nonce, signer, ticket):
    check(db.in_transaction, "Outside transaction")
    return nonce, signer.sign(sw.signed_input(DOMAIN, prepared(ticket))).hex()


def stage(db, nonce, signer, ticket):
    db.execute("INSERT INTO local_proof VALUES (?,?)", sign_preparation(db, nonce, signer, ticket))


def store_separately(db, pending):
    check(not db.in_transaction and pending is not None, "Expected a completed first transaction")
    db.execute("BEGIN IMMEDIATE")
    try:
        check(db.execute("SELECT nonce FROM byte_receipt").fetchall() == [(pending[0],)],
              "Missing first commit")
        db.execute("INSERT INTO local_proof VALUES (?,?)", pending)
        db.commit()
    finally:
        if db.in_transaction:
            db.rollback()


def worker(mode, cut):
    keys = json.loads(Path("registry.json").read_bytes(), object_pairs_hook=h.handoff.unique)
    check(set(keys) == set(h.handoff.ACTORS) and len(set(keys.values())) == 5, "Registry")
    registry = {n: sw.Ed25519PublicKey.from_public_bytes(bytes.fromhex(v)) for n,v in keys.items()}
    signer = sw.Ed25519PrivateKey.generate()
    print(sw.key_id(signer.public_key()), flush=True)
    ticket, frame = json.loads(sys.stdin.buffer.read(65536), object_pairs_hook=h.handoff.unique)
    raw = bytes.fromhex(frame)

    held = None

    def before_commit(db, nonce):
        nonlocal held
        if mode == "same_transaction":
            stage(db, nonce, signer, ticket)
        elif mode == SPLIT:
            held = sign_preparation(db, nonce, signer, ticket)
        if cut == "before_commit":
            os._exit(CUTS[cut])

    with closing(m.pilot.open_db("state.db")) as db:
        check(db.execute("PRAGMA synchronous").fetchone() == (2,) and
              db.execute("PRAGMA journal_mode").fetchone() == ("delete",), "SQLite mode")
        result = sw.record_assigned(db, registry, signer, ticket, raw, stage=before_commit)
        check(result == "RECORDED" and not db.in_transaction, "Commit")
        if cut == "after_commit":
            os._exit(CUTS[cut])
        if mode == SPLIT:
            store_separately(db, held)
        if mode == "post_commit":
            reply = signer.sign(sw.signed_input("writer-receipt-v1", sw.statement(ticket))).hex()
        else:
            reply, = db.execute("SELECT signature FROM local_proof").fetchone()
        if cut == "before_reply":
            os._exit(CUTS[cut])
        print(reply, flush=True)


def launch(folder, gate, raw, mode, cut):
    with subprocess.Popen([sys.executable, "-IB", str(Path(__file__).resolve()),
                           "--worker", mode, cut], cwd=folder, env={"LC_ALL": "C"},
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          close_fds=True) as proc:
        try:
            check(select.select([proc.stdout], [], [], 15)[0], "Worker startup")
            worker_id = proc.stdout.readline().strip().decode("ascii")
            check(len(worker_id) == 64, "Worker key")
            ticket = link.assign(gate, worker_id, raw)
            out, err = proc.communicate(json.dumps([ticket, raw.hex()]).encode(), timeout=20)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        check(proc.returncode == CUTS[cut] and not err, "Unexpected worker exit")
        check((cut == "normal" and len(out) == 129 and out.endswith(b"\n")) or
              (cut != "normal" and out == b""), "Response")
    return ticket, out.strip().decode("ascii")


def recover(db, public, events, pair, ticket):
    """Use a reopened database and the retained assignment. Never sign or retry."""
    check(not db.in_transaction, "Use a fresh connection")
    # Check the retained assignment at its original logical tick, never as new authority.
    candidate, cmd = m.validate(public, events[:-1], sw.TICK)
    cap = m.verify(public, events[-1], "capability")
    check(cmd["target"] == "cell-A" and cap["candidate"] == candidate and
          cap["approval"] == events[3].key() and
          cap["issued"] <= sw.TICK < cap["expires"] <= cap["issued"] + m.TTL,
          "Expected reservation")
    check(set(ticket) == {"assignment", "signature"}, "Ticket fields")
    job = ticket["assignment"]
    key = sw.Ed25519PublicKey.from_public_bytes(bytes.fromhex(job["worker"]))
    check(sw.authentic(public["gate"], "writer-assignment-v1", job, ticket["signature"]) and
          job == sw.assignment(h.writer.frame(events, *pair), sw.key_id(key)), "Ticket")
    db.execute("BEGIN")
    try:
        records = db.execute("SELECT * FROM byte_receipt").fetchall()
        proofs = db.execute("SELECT nonce, signature FROM local_proof").fetchall()
        if not records:
            check(not proofs, "Orphan signature")
            return "NO_RECORD", None
        wanted = h.expected_receipt(events, pair)
        check(records == [wanted], "Wrong committed record")
        if not proofs:
            return "RECORD_ONLY", None
        check(len(proofs) == 1 and proofs[0][0] == wanted[0], "Proof ownership")
        sig = proofs[0][1]
        check(sw.authentic(key, DOMAIN, prepared(ticket), sig), "Stored signature")
        return "RECORD_AND_PROOF", sig
    finally:
        db.rollback()


def trial(folder, q, pair, mode, cut):
    actors = h.d4.actors()
    events = h.prepare(folder, actors, q, pair)
    path = folder/"state.db"
    with closing(m.pilot.open_db(path)) as db:
        db.execute("CREATE TABLE local_proof(nonce TEXT PRIMARY KEY NOT NULL, signature TEXT NOT NULL)")
    before = h.snapshot(folder)
    ticket, reply = launch(folder, actors[0]["gate"], h.writer.frame(events, *pair), mode, cut)
    # The first reopen may cause SQLite to roll back an interrupted transaction.
    with closing(m.pilot.open_db(path)) as db:
        outcome, stored = recover(db, actors[1], events, pair, ticket)
    if reply:
        if mode in ("same_transaction", SPLIT):
            check(reply == stored, "Response differs from stored signature")
        else:
            key = sw.Ed25519PublicKey.from_public_bytes(bytes.fromhex(ticket["assignment"]["worker"]))
            check(sw.authentic(key, "writer-receipt-v1", sw.statement(ticket), reply),
                  "Post-commit signature")
    after = h.snapshot(folder)
    check(before[:-1] == after[:-1], "Reservation changed")
    with closing(m.pilot.open_db(path)) as db:
        check(recover(db, actors[1], events, pair, ticket) == (outcome, stored), "Repeat lookup")
    return [q, mode, cut, bool(reply), outcome]


def run():
    pairs = h.vectors()
    rows = []
    with TemporaryDirectory() as tmp:
        for q, mode, cut in product(h.QUOTAS, MODES, CUTS):
            row = trial(Path(tmp)/str(len(rows)), q, pairs[q], mode, cut)
            expected = "NO_RECORD" if cut == "before_commit" else (
                "RECORD_ONLY" if mode == "post_commit" else "RECORD_AND_PROOF")
            check(row[3:] == [cut == "normal", expected], "Unexpected recovery")
            rows.append(row)
    return dict(scope="Synthetic process exits on individual SQLite databases. No power loss test.",
                columns=["quota", "mode", "cut", "verified_reply", "reopened_database"],
                rows=rows, target_after="PENDING", e2_requests=0, G2="OPEN", live_writer="UNVERIFIED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", nargs=2, help=argparse.SUPPRESS)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.worker:
        mode, cut = args.worker
        check(mode in (*MODES, SPLIT) and cut in CUTS, "Worker case")
        worker(mode, cut)
    else:
        prior(args.archive)
        if args.archive:
            print("Original laptop manifest, seven files and five signed proofs matched.")
        data = run()
        encoded = (json.dumps(data, indent=2)+"\n").encode()
        check(encoded == REPORT.read_bytes(), "Reference mismatch")
        if args.output:
            with args.output.open("xb") as dest:
                dest.write(encoded)
        print("Mode | exit point | cases | verified replies | records | stored proofs")
        for mode, cut in product(MODES, CUTS):
            group = [r for r in data["rows"] if r[1:3] == [mode, cut]]
            print(mode, cut, len(group), sum(r[3] for r in group),
                  sum(r[4] != "NO_RECORD" for r in group),
                  sum(r[4] == "RECORD_AND_PROOF" for r in group))
        print("40 cases matched. All reservations PENDING. No E2 requests. G2 OPEN.")
