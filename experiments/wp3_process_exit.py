#!/usr/bin/env python3
"""Offline WP3 process-exit pilot. Only spawned workers exit abruptly.

Use a fresh temporary SQLite database per phase. Trace the pinned reserve()
function via its connection, without editing the original pilot. Test local
process loss, not power loss, storage failure, E2 dispatch or radio recovery.
"""

from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
import sqlite3
import sys
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

HERE = Path(__file__).resolve().parent
PIN = "0d6ee6e5a9cccb8f348fea4672f9ae06ee7ea9482a83931e28f137523436bbd6"
if sha256((HERE / "wp3_reservation.py").read_bytes()).hexdigest() != PIN:
    raise SystemExit("Unexpected reservation pilot version.")
sys.path.insert(0, str(HERE))
import wp3_reservation as pilot

PHASES = {"after_insert": 71, "after_update": 72, "after_commit": 73}


def worker(path, phase, public_keys, candidate, approval, token):
    if mp.parent_process() is None:
        raise RuntimeError("Worker requires a spawned process")
    keys = tuple(Ed25519PublicKey.from_public_bytes(k) for k in public_keys)
    original_open = pilot.open_db

    class ConnectionProbe:
        def __init__(self, db):
            self.db = db

        def __getattr__(self, name):
            return getattr(self.db, name)

        def execute(self, sql, *args):
            cursor = self.db.execute(sql, *args)
            if (phase == "after_insert" and sql.startswith("INSERT INTO reservations")) or (
                    phase == "after_update" and sql.startswith("UPDATE targets")):
                if not self.db.in_transaction or cursor.rowcount != 1:
                    raise RuntimeError("Unexpected write boundary")
                os._exit(PHASES[phase])
            return cursor

        def commit(self):
            self.db.commit()
            if phase == "after_commit" and not self.db.in_transaction:
                os._exit(PHASES[phase])

    pilot.open_db = lambda name: ConnectionProbe(original_open(name))
    pilot.reserve(path, keys, candidate, approval, token)
    raise RuntimeError("Worker missed the requested boundary")


def exercise(root):
    signer = pilot.binding.Ed25519PrivateKey.generate()
    issuer = pilot.binding.Ed25519PrivateKey.generate()
    keys = (signer.public_key(), issuer.public_key())
    public_keys = tuple(k.public_bytes(Encoding.Raw, PublicFormat.Raw) for k in keys)
    candidate = pilot.binding.Candidate("run-A", "cell-A", 20)
    fresh = replace(candidate, run_id="run-B")
    reports = []

    def issue(obj, number):
        proof = pilot.binding.approve(signer, obj)
        nonce = number.to_bytes(16, "big")
        signed = issuer.sign(pilot.token_message(obj, proof, nonce))
        return proof, (nonce, signed)

    approval, token = issue(candidate, 1)
    new_proof, new_token = issue(fresh, 2)
    ctx = mp.get_context("spawn")
    for phase, code in PHASES.items():
        path = root / (phase + ".db")
        pilot.initialize(path)
        child = ctx.Process(target=worker, args=(path, phase, public_keys, candidate, approval, token))
        child.start()
        child.join(30)
        if child.is_alive():
            child.kill()
            child.join()
            raise TimeoutError(f"Fixture worker timeout in {phase}")
        observed_exit = child.exitcode
        child.close()
        if observed_exit != code:
            raise RuntimeError(f"{phase}: worker exit {observed_exit}, expected {code}")

        def check(label, expected, actual):
            reports.append(dict(phase=phase, test=label, expected=expected,
                                observed=actual, passed=actual == expected))

        committed = phase == "after_commit"
        check("worker_exit", code, observed_exit)
        with closing(pilot.open_db(path)) as db:
            check("integrity", [("ok",)], db.execute("PRAGMA integrity_check").fetchall())
            check("unrelated_target", [("VERIFIED", 1)], db.execute(
                "SELECT status,version FROM targets WHERE name='cell-B'").fetchall())
            check("target_before_recovery", [("PENDING" if committed else "VERIFIED", 1)],
                  db.execute("SELECT status,version FROM targets WHERE name='cell-A'").fetchall())
            rows = db.execute("SELECT nonce,candidate,target FROM reservations").fetchall()
            exact = [(token[0], pilot.binding.commitment(candidate), candidate.target)] if committed else []
            check("exact_ledger", True, rows == exact)
        if committed:
            check("fresh_while_pending", "STATE_BLOCKED",
                  pilot.reserve(path, keys, fresh, new_proof, new_token))
            # Emulate startup reconciliation only after the untouched state was checked.
            with closing(pilot.open_db(path)) as db:
                db.execute("UPDATE targets SET status='UNKNOWN' WHERE status='PENDING'")
            check("after_recovery", ["UNKNOWN", "VERIFIED", 1], pilot.snapshot(path))
            check("fresh_while_unknown", "STATE_BLOCKED",
                  pilot.reserve(path, keys, fresh, new_proof, new_token))
        else:
            check("retry_after_uncommitted_exit", "RESERVED",
                  pilot.reserve(path, keys, candidate, approval, token))
        check("replay", "NONCE_USED", pilot.reserve(path, keys, candidate, approval, token))
        check("final_state", ["UNKNOWN" if committed else "PENDING", "VERIFIED", 1],
              pilot.snapshot(path))
    return reports


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wp3-process-exit-") as tmp:
        results = exercise(Path(tmp))
    passed = sum(r["passed"] for r in results)
    print(json.dumps({
        "scope": "Spawned worker exit in a local SQLite fixture only",
        "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
        "cryptography": pilot.binding.cryptography.__version__,
        "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "reservation_script_sha256": PIN, "approval_script_sha256": pilot.PILOT,
        "checks": results, "passed": passed, "total": len(results)
    }, indent=2))
    if passed != len(results):
        raise SystemExit(1)
