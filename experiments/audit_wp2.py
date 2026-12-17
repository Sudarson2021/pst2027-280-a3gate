#!/usr/bin/env python3
"""Audit a frozen WP2 run locally without changing its scores or evidence."""

import argparse
from bisect import bisect_left
from collections import Counter
import csv
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys


def check(value, message):
    if not value:
        raise ValueError(message)


def verify_run(root):
    run = root / "capture"
    for folder, filename in ((root, "review.sha256"), (root, "freeze.sha256"),
                             (run, "capture.sha256")):
        subprocess.run(["sha256sum", "--quiet", "-c", filename], cwd=folder, check=True)
    for name, digest in (
        ("wp2.py", "7ec320fb20aa5582f8188acdf822d525b1548401c3f9c3388ae2ad89ea49a3bb"),
        ("review_g1.py", "5cd706823a757c96d2aff0832e37e7662324d90d3f83544b5ca64ae605f0e774"),
    ):
        check(sha256((root / name).read_bytes()).hexdigest() == digest,
              f"Unrecognised reviewer version in {name}")
    print("Review manifest SHA-256", sha256((root / "review.sha256").read_bytes()).hexdigest())


def logged_decisions(path, wp2, start, end):
    """Count distinct logged cell decisions, including slots without new target data."""
    decisions = set()
    with path.open(errors="replace") as stream:
        for line in stream:
            match = wp2.SLOT.search(line)
            if not match or int(match[3]) != 1:
                continue
            stamp = datetime.fromisoformat(line.split()[0]).replace(tzinfo=timezone.utc)
            elapsed = stamp - wp2.g1.EPOCH
            tick = (elapsed.days * 86400 + elapsed.seconds) * wp2.g1.NS + elapsed.microseconds * 1000
            if start <= tick < end:
                decisions.add(((tick - start) // wp2.BIN, int(match[1]), int(match[2])))
    return Counter(index for index, _, _ in decisions)


def audit(root, attempt):
    verify_run(root)
    sys.path.insert(0, str(root))
    import wp2
    run = root / "capture"
    schedule = wp2.g1.read_rows(root / "schedule.csv")
    rows = wp2.g1.read_rows(run / "results.csv")
    check(len(rows) == len(schedule) == 50, "Expected the full 50-row schedule and results")
    check(all(row[key] == item[key] for row, item in zip(rows, schedule) for key in item),
          "Trial order or setting differs from the frozen schedule")
    check(1 <= attempt <= len(rows), "Attempt outside schedule")
    row = rows[attempt - 1]
    check(int(row["attempt_id"]) == attempt and row["transport"] == "ACK", "No matching ACK")
    ack = int(row["ack_ns"])
    first = ack + wp2.GUARD
    slots = wp2.load_slots(run / "du.log")
    source, source_flow = wp2.traffic(run / "source.tsv")
    receiver, ue_flow = wp2.traffic(run / "ue.tsv")
    check(source_flow == ue_flow, "Source and receiver flow differ")
    bins = wp2.windows(slots, first)
    for field, actual in (
        ("slot_counts", [n for n, _ in bins]), ("peaks", [width for _, width in bins]),
        ("offered_mbps", wp2.rates(source, first)), ("ue_mbps", wp2.rates(receiver, first)),
    ):
        check(json.loads(row[field]) == actual, f"Replay mismatch for {field}")

    print("=== WP2 COVERAGE AUDIT ===")
    print("Frozen verdicts", dict(Counter(r["verdict"] for r in rows)))
    print(f"Attempt {attempt}: {row['prior_pct']}% -> {row['maximum_pct']}% | "
          f"{row['verdict']} | {row['reason']} | replay matched")
    print("Restores (attempt, populated slots)", [
        (int(r["attempt_id"]), json.loads(r["slot_counts"]) if r["slot_counts"] else None)
        for r in rows if r["maximum_pct"] == "100"
    ])
    start = first - 2 * wp2.BIN
    decisions = logged_decisions(run / "du.log", wp2, start, first + 4 * wp2.BIN)
    print("ACK-relative ms | cell decisions logged | new UE slots | peak PRBs | "
          "largest gap incl. edges (ms) | source and UE payload (Mbit/s)")
    for index in range(6):
        left = start + index * wp2.BIN
        right = left + wp2.BIN
        lo, hi = bisect_left(slots, (left,)), bisect_left(slots, (right,))
        times = [left] + [t for t, _ in slots[lo:hi]] + [right]
        gap = max(b - a for a, b in zip(times, times[1:])) / wp2.MS
        peak = max((width for _, width in slots[lo:hi]), default=0)
        offered = wp2.rates(source, left)[0]
        received = wp2.rates(receiver, left)[0]
        label = "scored" if index in (2, 3) else "context"
        print(f"{(left-ack)//wp2.MS:+4}..{(right-ack)//wp2.MS:+4} {label:7} | "
              f"{decisions[index]:3} | {hi-lo:3} | {peak:2} | {gap:6.3f} | "
              f"{offered:6.3f} {received:6.3f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("freeze_directory", type=Path)
    parser.add_argument("--attempt", type=int, default=34)
    args = parser.parse_args()
    try:
        audit(args.freeze_directory.resolve(), args.attempt)
    except (OSError, ValueError, KeyError, csv.Error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Audit stopped: {error}\n")
