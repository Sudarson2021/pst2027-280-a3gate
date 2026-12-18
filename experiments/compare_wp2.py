#!/usr/bin/env python3
"""Reconcile two archived WP2 reviews with the published records. No radio access."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median
import subprocess

EVIDENCE = Path(__file__).resolve().parents[1] / "evidence"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_manifests(root, public):
    for name, expected in public["manifest_sha256"].items():
        digest = hashlib.sha256((root / (name + ".sha256")).read_bytes()).hexdigest()
        require(digest == expected, f"{name} digest differs from published record")
    for directory, name in [(root, "review"), (root, "freeze"), (root / "capture", "capture")]:
        subprocess.run(["sha256sum", "--quiet", "-c", name + ".sha256"],
                       cwd=directory, check=True)


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def compare(data, public, pair, key):
    expected = public["holdout"]
    targets = pair["targets_pct_in_order"]
    require(len(data) == len(targets) == expected["scheduled"] == 50, "Unexpected row count")
    delays = []
    counts = dict.fromkeys(expected["verdicts"], 0)
    restores = []
    streak = longest = 0
    for i, (row, target) in enumerate(zip(data, targets), 1):
        prior = 100 if i == 1 else targets[i - 2]
        require((int(row["attempt_id"]), int(row["prior_pct"]), int(row["maximum_pct"]))
                == (i, prior, target), f"Schedule mismatch at {i}")
        require(row["transport"] == "ACK", f"Missing ACK at {i}")
        request, ack = int(row["request_ns"]), int(row["ack_ns"])
        require(request <= ack and int(row["observation_end_ns"]) - ack == 250_000_000,
                f"Timing mismatch at {i}")
        delays.append((ack - request) / 1_000_000)
        verdict = row["verdict"]
        counts[verdict] += 1
        streak = streak + 1 if verdict == "VERIFIED" else 0
        longest = max(longest, streak)
        if target == 100:
            restores.append((i, json.loads(row["slot_counts"])))
        if i == pair["audit"]["attempt"]:
            detail = pair["audit"][key]
            require((verdict, row["reason"]) == (detail["verdict"], detail["reason"]),
                    "Audited verdict differs")
            for col, field in [("slot_counts", "new_dl_slots"), ("peaks", "peak_prbs"),
                               ("offered_mbps", "source_mbps"), ("ue_mbps", "ue_mbps")]:
                require([round(v, 3) for v in json.loads(row[col])] == detail[field],
                        f"Audited {col} differs")
    restore = pair["restores"]
    require(restores == list(zip(restore["attempts"], restore[key + "_new_dl_slots"])),
            "Restoration coverage differs")
    require(counts == expected["verdicts"] and len(delays) == expected["matched_acks"],
            "Summary differs")
    require(longest == max(s["count"] for s in expected["verified_streaks"]), "Streak differs")
    require(json.loads(data[-1]["peaks"]) == expected["final_restoration"]["peak_prbs"],
            "Final peaks differ")
    delays.sort()
    p95 = delays[math.ceil(.95 * len(delays)) - 1]
    print(f"{key} | ACK {len(delays)} | {counts} | longest VERIFIED {longest}")
    print(f"Request to ACK (ms) | median {median(delays):.4f} | p95 {p95:.3f} | max {max(delays):.3f}")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run1", type=Path)
    parser.add_argument("run2", type=Path)
    args = parser.parse_args()
    try:
        pair = json.loads((EVIDENCE / "wp2_replication_20261218.json").read_text())
        first = json.loads((EVIDENCE / pair["first_holdout"]).read_text())
        total = dict.fromkeys(pair["combined"]["verdicts"], 0)
        for key, root, public in [("run1", args.run1, first), ("run2", args.run2, pair)]:
            check_manifests(root, public)
            data = rows(root / "capture/results.csv")
            schedule = rows(root / "schedule.csv")
            require(len(data) == len(schedule) and all(
                row[k] == val for row, item in zip(data, schedule) for k, val in item.items()
            ), f"{key} results differ from frozen schedule")
            for verdict, n in compare(data, public, pair, key).items():
                total[verdict] += n
        require(total == pair["combined"]["verdicts"], "Pooled totals differ")
        print("Both reviews match the published counts.", total)
        print("Fixed observation endpoint: ACK + 250 ms. Online decision latency unmeasured.")
    except (OSError, KeyError, ValueError, TypeError, csv.Error, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Comparison stopped: {exc}\n")


if __name__ == "__main__":
    main()
