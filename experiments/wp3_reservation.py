#!/usr/bin/env python3
"""Offline WP3 reservation pilot. Synthetic identities, temporary SQLite, no E2.

The fixture uses a distinct approval key and capability key. The approval
commitment is single-use per candidate in this pilot. One SQLite transaction
records consumption and moves the target from VERIFIED to PENDING.
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import platform
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Barrier

HERE = Path(__file__).resolve().parent
PILOT = "049ede4596f47eb4a5a3dad1b4a790603af2b875cff4e0e3e556ddd697b55339"
if sha256((HERE / "wp3_bindings.py").read_bytes()).hexdigest() != PILOT:
    raise SystemExit("Unexpected approval pilot version.")
sys.path.insert(0, str(HERE))
import wp3_bindings as binding


def token_message(candidate, approval, nonce):
    # Fixed-length digests and a 16-byte synthetic nonce.
    if len(nonce) != 16:
        raise ValueError("Expected a 16-byte nonce")
    return (b"A3Gate/WP3/reservation/v1\x00" + binding.commitment(candidate)
            + sha256(approval).digest() + nonce)


def open_db(path):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.execute("PRAGMA synchronous=FULL")
    return db


def initialize(path):
    with closing(open_db(path)) as db:
        db.executescript("""
            CREATE TABLE targets (name TEXT PRIMARY KEY, status TEXT NOT NULL,
                                  version INTEGER NOT NULL);
            INSERT INTO targets VALUES ('cell-A','VERIFIED',1), ('cell-B','VERIFIED',1);
            CREATE TABLE reservations (nonce BLOB PRIMARY KEY NOT NULL,
                                       candidate BLOB UNIQUE NOT NULL,
                                       target TEXT NOT NULL);
        """)


def snapshot(path):
    with closing(open_db(path)) as db:
        states = db.execute("SELECT status FROM targets ORDER BY name").fetchall()
        return [r[0] for r in states] + [db.execute("SELECT count(*) FROM reservations").fetchone()[0]]


def reserve(path, keys, candidate, approval, token, barrier=None):
    operator, issuer = keys
    if binding.check_approval(operator, candidate, approval) != "ACCEPT":
        return "BAD_APPROVAL"
    nonce, signature = token
    try:
        issuer.verify(signature, token_message(candidate, approval, nonce))
    except binding.InvalidSignature:
        return "BAD_CAPABILITY"

    digest = binding.commitment(candidate)
    with closing(open_db(path)) as db:
        if barrier is not None:
            barrier.wait(timeout=10)
        db.execute("BEGIN IMMEDIATE")
        try:
            if db.execute("SELECT 1 FROM reservations WHERE nonce=?", (nonce,)).fetchone():
                return "NONCE_USED"
            if db.execute("SELECT 1 FROM reservations WHERE candidate=?", (digest,)).fetchone():
                return "CANDIDATE_USED"
            current = db.execute("SELECT status,version FROM targets WHERE name=?",
                                 (candidate.target,)).fetchone()
            if current != ("VERIFIED", candidate.state_version):
                return "STATE_BLOCKED"
            db.execute("INSERT INTO reservations VALUES (?,?,?)", (nonce, digest, candidate.target))
            db.execute("UPDATE targets SET status='PENDING' WHERE name=?", (candidate.target,))
            db.commit()
            return "RESERVED"
        finally:
            if db.in_transaction:
                db.rollback()


def exercise(folder):
    signer = binding.Ed25519PrivateKey.generate()
    issuer = binding.Ed25519PrivateKey.generate()
    keys = signer.public_key(), issuer.public_key()
    base = binding.Candidate("run-A", "cell-A", 20)
    approval = binding.approve(signer, base)
    checks = []

    def issue(obj, proof, number):
        nonce = number.to_bytes(16, "big")
        return nonce, issuer.sign(token_message(obj, proof, nonce))

    def check(name, expected, observed):
        checks.append(dict(test=name, expected=expected, observed=observed, passed=expected == observed))

    token = issue(base, approval, 1)
    clean = ["VERIFIED", "VERIFIED", 0]
    pending = ["PENDING", "VERIFIED", 1]
    db = folder / "predicate.db"
    initialize(db)
    for label, other in (("A1", replace(base, run_id="run-B")),
                         ("A2", replace(base, maximum_pct=35)),
                         ("A3", replace(base, target="cell-B"))):
        # Change one field and test each signature separately.
        fresh = binding.approve(signer, other)
        check(label + "_approval", "BAD_APPROVAL",
              reserve(db, keys, other, approval, issue(other, approval, 2)))
        check(label + "_capability", "BAD_CAPABILITY", reserve(db, keys, other, fresh, token))
    check("invalid_attempts_leave_state_intact", clean, snapshot(db))

    # SQLite raises during the second write. Neither change should survive.
    with closing(open_db(db)) as conn:
        conn.execute("""CREATE TRIGGER stop_update BEFORE UPDATE ON targets
                        BEGIN SELECT RAISE(ABORT,'fixture stop'); END""")
    try:
        outcome = reserve(db, keys, base, approval, token)
    except sqlite3.IntegrityError as error:
        outcome = str(error)
    check("interrupted_transaction", "fixture stop", outcome)
    check("rollback", clean, snapshot(db))
    with closing(open_db(db)) as conn:
        conn.execute("DROP TRIGGER stop_update")
    check("retry_after_rollback", "RESERVED", reserve(db, keys, base, approval, token))
    check("committed_pair_on_reopen", pending, snapshot(db))
    check("identical_replay", "NONCE_USED", reserve(db, keys, base, approval, token))
    check("same_approval_new_nonce", "CANDIDATE_USED",
          reserve(db, keys, base, approval, issue(base, approval, 3)))

    other = replace(base, run_id="run-C")
    proof = binding.approve(signer, other)
    next_token = issue(other, proof, 4)
    check("fresh_request_while_pending", "STATE_BLOCKED", reserve(db, keys, other, proof, next_token))
    with closing(open_db(db)) as conn:
        # Explicit recovery step for this fixture, after all earlier connections closed.
        conn.execute("UPDATE targets SET status='UNKNOWN' WHERE status='PENDING'")
    check("unresolved_on_recovery", ["UNKNOWN", "VERIFIED", 1], snapshot(db))
    check("fresh_request_while_unknown", "STATE_BLOCKED", reserve(db, keys, other, proof, next_token))
    check("reservation_retained", "NONCE_USED", reserve(db, keys, base, approval, token))

    for label, second, expected in (("same_nonce", token, "NONCE_USED"),
                                    ("distinct_nonces", issue(base, approval, 5), "CANDIDATE_USED")):
        race = folder / (label + ".db")
        initialize(race)
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(reserve, race, keys, base, approval, t, barrier)
                       for t in (token, second)]
            outcomes = sorted(f.result() for f in futures)
        check(label + "_concurrent", sorted(["RESERVED", expected]), outcomes)
        check(label + "_final_state", pending, snapshot(race))
    return checks


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wp3-synthetic-") as tmp:
        rows = exercise(Path(tmp))
    passed = sum(r["passed"] for r in rows)
    print(json.dumps({
        "scope": "Synthetic local reservation only. No live dispatch or crash test.",
        "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "approval_script_sha256": PILOT,
        "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
        "cryptography": binding.cryptography.__version__,
        "checks": rows, "passed": passed, "total": len(rows)
    }, indent=2))
    if passed != len(rows):
        raise SystemExit(1)
