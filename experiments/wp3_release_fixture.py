#!/usr/bin/env python3
"""Offline release-boundary experiment with a local SQLite receipt as the only sink.

Synthetic keys, logical ticks, one cell under test. No E2, radio or network API.
All rows concern the new fixture, not an existing deployed component.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Barrier

HERE = Path(__file__).resolve().parent
PIN = "c76e5b03ee6d356d4053b37dbbd052ed93deff0080b94f6a35695591a40d7b3b"
if sha256((HERE / "wp3_monitor.py").read_bytes()).hexdigest() != PIN:
    raise SystemExit("Unexpected offline fixture")
sys.path.insert(0, str(HERE))
import wp3_monitor as m


def initialize(path):
    m.pilot.initialize(path)
    with closing(m.pilot.open_db(path)) as db:
        # Historical ledger membership cannot identify today's pending owner.
        # The trigger and PENDING update share the original reservation transaction.
        db.executescript("""
            ALTER TABLE targets ADD COLUMN policy TEXT DEFAULT 'human-policy-v1';
            ALTER TABLE targets ADD COLUMN valid_until INTEGER DEFAULT 1200;
            CREATE TABLE owner(target TEXT PRIMARY KEY, nonce TEXT UNIQUE NOT NULL);
            CREATE TRIGGER remember_owner AFTER INSERT ON reservations BEGIN
                INSERT INTO owner VALUES (new.target, new.nonce);
            END;
            CREATE TABLE receipt(nonce TEXT PRIMARY KEY, target TEXT, quota INTEGER);
        """)


def record(db, public, chain, token, clock):
    """Prototype only. Record one local decision after rechecking under lock."""
    db.execute("BEGIN IMMEDIATE")
    try:
        now = clock()
        cap = m.verify(public, token, "capability")
        m.require(cap["issued"] <= now < cap["expires"] <= cap["issued"] + m.TTL, "CAP_TIME")
        candidate, cmd = m.validate(public, chain, now)
        m.require((cap["candidate"], cap["approval"]) == (candidate, chain[3].key()), "BINDING")
        target, nonce = cmd["target"], cap["nonce"]
        row = db.execute("""SELECT r.candidate, o.nonce, t.status, t.version, t.policy, t.valid_until
            FROM targets t JOIN owner o ON o.target=t.name
            JOIN reservations r ON r.target=t.name AND r.nonce=o.nonce
            WHERE t.name=?""", (target,)).fetchone()
        m.require(row is not None and row[:2] == (candidate, nonce), "OWNER")
        m.require(row[2] == "PENDING", "STATE")
        m.require(row[3:5] == (cmd["version"], cmd["policy"]), "VERSION")
        m.require(now < row[5], "LEASE")
        m.require(not db.execute("SELECT 1 FROM receipt WHERE nonce=?", (nonce,)).fetchone(),
                  "ALREADY_RECORDED")
        db.execute("INSERT INTO receipt VALUES (?,?,?)", (nonce, target, cmd["quota"]))
        db.commit()
        return "RECORDED"
    except m.Denied as err:
        return str(err)
    finally:
        if db.in_transaction:
            db.rollback()


def snapshot(db):
    return [db.execute(f"SELECT * FROM {name} ORDER BY 1").fetchall()
            for name in ("targets", "reservations", "owner", "receipt")]


def check(ok, text):
    if not ok:
        raise RuntimeError(text)


def exercise(folder):
    keys = {n: m.pilot.binding.Ed25519PrivateKey.generate()
            for n in ("sensor", "planner", "critic", "human", "gate")}
    public = {n: key.public_key() for n, key in keys.items()}
    gate = {"gate": keys["gate"]}
    cases = [
        ("fresh", 1000, 970, "RECORDED"),
        ("last_tick", 1049, 970, "RECORDED"),
        ("expired", 1050, 970, "CAP_TIME"),
        ("evidence_at_limit", 1001, 901, "RECORDED"),
        ("evidence_too_old", 1002, 901, "EVIDENCE_TIME"),
        ("policy_advanced", 1001, 970, "VERSION"),
        ("state_advanced", 1001, 970, "VERSION"),
        ("lease_end", 1001, 970, "LEASE"),
        ("restart_unknown", 1001, 970, "STATE"),
        ("observed_mismatch", 1001, 970, "STATE"),
        ("different_command", 1001, 970, "BINDING"),
        ("previous_owner", 1001, 970, "OWNER"),
        ("sequential_repeat", 1001, 970, "ALREADY_RECORDED"),
        ("two_workers", 1001, 970, "ALREADY_RECORDED+RECORDED"),
    ]
    rows = []
    for name, tick, sample, expected in cases:
        path = folder / (name + ".db")
        initialize(path)
        chain = m.chain_for(keys, sample=sample)
        token = m.issue(public, gate, chain, 1000, "N1")
        with closing(m.pilot.open_db(path)) as db:
            check(m.reserve(db, public, chain, token, lambda: 1000) == "RESERVED", name)
            setup = {
                "policy_advanced": ("policy", "human-policy-v2"),
                "state_advanced": ("version", 2), "lease_end": ("valid_until", 1001),
                "restart_unknown": ("status", "UNKNOWN"),
                "observed_mismatch": ("status", "DIVERGED"),
            }
            if name in setup:
                field, value = setup[name]
                db.execute(f"UPDATE targets SET {field}=? WHERE name='cell-A'", (value,))
            if name == "different_command":
                chain = m.chain_for(keys, quota=35)
            if name == "previous_owner":
                # Simulate completed trusted reconciliation, keeping the old ledger row.
                db.executescript("""BEGIN IMMEDIATE;
                    UPDATE targets SET status='VERIFIED' WHERE name='cell-A';
                    DELETE FROM owner WHERE target='cell-A';
                    COMMIT;""")
                new = m.chain_for(keys, run="run-B", quota=35)
                cap = m.issue(public, gate, new, 1000, "N2")
                check(m.reserve(db, public, new, cap, lambda: 1000) == "RESERVED", name)
            if name == "sequential_repeat":
                check(record(db, public, chain, token, lambda: 1000) == "RECORDED", name)
            before = snapshot(db)

        if name == "two_workers":
            barrier = Barrier(2, timeout=15)

            def worker():
                with closing(m.pilot.open_db(path)) as connection:
                    barrier.wait()
                    return record(connection, public, chain, token, lambda: tick)

            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(worker) for _ in range(2)]
                actual = "+".join(sorted(f.result() for f in futures))
        else:
            with closing(m.pilot.open_db(path)) as db:
                actual = record(db, public, chain, token, lambda: tick)
        with closing(m.pilot.open_db(path)) as db:
            after = snapshot(db)
        receipt = [("N1", "cell-A", 20)]
        want = receipt if "RECORDED" in expected.split("+") else before[3]
        check(before[:3] == after[:3] and after[3] == want, f"Unexpected state in {name}")
        check(actual == expected, f"{name}: {actual} vs {expected}")
        rows.append(dict(case=name, tick=tick, expected=expected, observed=actual,
                         receipts_after=len(after[3]), state_ok=True))
    return rows


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wp3-local-receipt-") as temp:
        rows = exercise(Path(temp))
    print(json.dumps({"scope": "Synthetic SQLite receipts only. No E2 or credential isolation test.",
                      "monitor_sha256": PIN, "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                      "checks": rows, "passed": len(rows)}, indent=2))
