"""Offline single-worker timing of the pinned admission and local receipt fixture."""
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock, get_clock_info

import cryptography

HERE = Path(__file__).resolve().parent
WARM, N = 50, 1000
QUOTAS = (20, 35, 50, 75, 100)
FIELDS = ("issue_ns", "reserve_ns", "receipt_ns", "total_ns")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def pinned(path, digest):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == digest, "Unexpected file " + path.name)
    return data


pinned(HERE / "wp3_release_fixture.py", "985f962d82ade7ff1bdfa7dee4bb2afe62be120d8d1c19ca2789b8eef22104c9")
sys.path.insert(0, str(HERE))
import wp3_release_fixture as local

m = local.m


def audit(folder):
    """Verify the original audit and compare every published lead and example."""
    report = json.loads(pinned(HERE.parent / "evidence/wp3_readback_timing_20261219.json",
                               "47631625c1d86a8315962625273e24d63e2a7caa56cd4822c867183f2fa3fe5d"))
    pinned(HERE / "audit_wp3_readback.py", report["script_sha256"])
    pinned(folder / "audit.sha256", report["audit_manifest_sha256"])
    subprocess.run(["sha256sum", "-c", "audit.sha256"], cwd=folder, check=True)
    with (folder / "lead.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    grid = {(int(r["lead_ms"]), r["run"], int(r["previous"])): r for r in rows}
    check(len(grid) == len(rows) == 588, "Missing or duplicate lead rows")
    ref = report["reference_ms"]
    for entry in report["timing"]:
        lead = entry["lead_ms"]
        totals = Counter()
        for run in ("run1", "run2"):
            for prev in range(1, 50):
                row = grid[lead, run, prev]
                base = grid[ref, run, prev]
                check(int(row["next"]) == prev + 1 and row["old"] == base["old"], "Pair differs")
                allowed = row["old"] == row["recent"] == "VERIFIED"
                changed = row["eligibility"] != base["eligibility"]
                check(row["eligibility"] == ("RESERVED" if allowed else "STATE_BLOCKED")
                      and int(row["changed"]) == int(changed), "Decision differs")
                totals[run+"_eligible"] += allowed
                totals["recent_unknown"] += row["recent"] == "UNKNOWN"
                totals["divergence_flags"] += row["recent"] == "DIVERGED"
                if changed:
                    totals["gained_vs_reference" if allowed else "lost_vs_reference"] += 1
                    check((run, prev) == ("run2", 31), "Different pair changed")
        for name in ("run1_eligible", "run2_eligible", "recent_unknown", "divergence_flags",
                     "lost_vs_reference", "gained_vs_reference"):
            check(totals[name] == entry[name], "Count mismatch " + name)
        row = grid[lead, "run2", 31]
        check([b[0] for b in json.loads(row["bins_slots_peak_source_ue"])] == entry["run2_pair_31_32_slots"]
              and row["reason"] == entry["run2_pair_31_32_reason"], "Slot comparison differs")
    for item in report["reference_examples"]:
        row = grid[ref, "run"+str(item["run"]), item["previous"]]
        check((row["old"], row["recent"], row["reason"], row["eligibility"],
               json.loads(row["bins_slots_peak_source_ue"])) ==
              (item["frozen"], item["recent"], item["reason"], item["outcome"], item["bins"]),
              "Reference example differs")
    print("All 588 timing rows checked against the published counts and four reference windows.")


def stats(values):
    ordered = sorted(values)
    check(ordered and ordered[0] >= 0, "Invalid duration")
    return {name: ordered[(p*len(ordered)+99)//100-1]
            for name, p in (("p50", 50), ("p95", 95), ("p99", 99), ("max", 100))}


def logical_tick():
    return 1000


def measure(path, warm, n):
    # Pre-sign the four input events. Each target is used once, with no state reset.
    keys = {r: m.pilot.binding.Ed25519PrivateKey.generate()
            for r in ("sensor", "planner", "critic", "human", "gate")}
    public = {r: k.public_key() for r, k in keys.items()}
    issuer = {"gate": keys["gate"]}
    jobs = []
    for i in range(warm+n):
        name, nonce = f"target-{i:05}", f"nonce-{i:05}"
        quota = QUOTAS[i % len(QUOTAS)]
        chain = m.chain_for(keys, run=f"trial-{i:05}", target=name, quota=quota)
        jobs.append((name, nonce, quota, chain))
    local.initialize(path)
    samples = []
    with closing(m.pilot.open_db(path)) as db:
        mode = db.execute("PRAGMA journal_mode=DELETE").fetchone()[0]
        sync = db.execute("PRAGMA synchronous").fetchone()[0]
        check(mode == "delete" and sync == 2, "SQLite settings differ")
        db.execute("BEGIN IMMEDIATE")
        db.executemany("INSERT INTO targets(name,status,version) VALUES (?, 'VERIFIED',1)",
                       [(job[0],) for job in jobs])
        db.commit()
        for i, (_, nonce, quota, chain) in enumerate(jobs):
            if i == warm:
                start = clock()
            t0 = clock()
            token = m.issue(public, issuer, chain, 1000, nonce)
            t1 = clock()
            reserved = m.reserve(db, public, chain, token, logical_tick)
            t2 = clock()
            recorded = local.record(db, public, chain, token, logical_tick)
            t3 = clock()
            check((reserved, recorded) == ("RESERVED", "RECORDED") and not db.in_transaction,
                  f"Failed operation {i}")
            if i >= warm:
                samples.append((i-warm+1, quota, t1-t0, t2-t1, t3-t2, t3-t0))
        elapsed = clock() - start
    with closing(m.pilot.open_db(path)) as db:
        check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "Integrity")
        for table in ("receipt", "owner", "reservations"):
            check(db.execute("SELECT count(*) FROM "+table).fetchone()[0] == len(jobs), table)
        actual = db.execute("""SELECT r.target,r.nonce,r.quota,s.candidate,t.status
            FROM receipt r JOIN reservations s USING(target,nonce)
            JOIN owner o USING(target,nonce) JOIN targets t ON t.name=r.target
            ORDER BY r.target""").fetchall()
        check(actual == [(target, nonce, quota, m.root(*chain[:3]), "PENDING")
                         for target, nonce, quota, chain in jobs], "Reopened ledger mismatch")
    check(len(samples) == n and all(sum(r[2:5]) == r[5] for r in samples), "Sample count or split")
    return samples, elapsed


def main(out, prior=None):
    check(out.is_dir() and not any(out.iterdir()), "Choose a new empty output directory")
    if prior is not None:
        audit(prior)
    cpu = next((s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                if s.startswith("model name")), "unavailable")
    clock_info = get_clock_info("perf_counter")
    check(clock_info.monotonic, "Clock must be monotonic")
    meta = dict(utc=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
                sqlite=sqlite3.sqlite_version, cryptography=cryptography.__version__,
                kernel=platform.release(), arch=platform.machine(), cpu=cpu,
                available_cpus=len(os.sched_getaffinity(0)), clock=clock_info.implementation,
                clock_resolution_s=clock_info.resolution, warmup=WARM, measured=N,
                journal="DELETE", synchronous="FULL", audit_verified=prior is not None,
                script_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    print("=== WP8 LOCAL TIMING ===")
    print(json.dumps(meta, sort_keys=True))
    with TemporaryDirectory(dir=out) as tmp:
        samples, elapsed = measure(Path(tmp)/"local.db", WARM, N)
    with (out/"samples.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["trial", "quota_pct", *FIELDS])
        writer.writerows(samples)
    summary = {field: stats([row[j] for row in samples]) for j, field in enumerate(FIELDS, 2)}
    counts = {str(ms): sum(row[-1] >= ms * 1_000_000 for row in samples) for ms in (25, 50)}
    print("Stage | n | p50 p95 p99 max (ms, nearest rank)")
    for field, q in summary.items():
        print(field[:-3], N, *[f"{t/1e6:.6f}" for t in q.values()])
    print("Totals at or above 25 and 50 ms", counts)
    print(f"Serial local receipts/s {N*1e9/elapsed:.3f} | ledger verified after reopen {N+WARM}/{N+WARM}")
    result = dict(environment=meta, nearest_rank_ns=summary, batch_elapsed_ns=elapsed,
                  totals_ge_ms=counts, reopened_rows=N+WARM)
    with (out/"timing.json").open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print("Logical validity clock. Pre-signed inputs. Excludes telemetry collection, E2 and radio effects.")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit("Usage: wp8_local_timing.py EMPTY_DIRECTORY [PRIOR_AUDIT]")
    main(*map(Path, sys.argv[1:]))
