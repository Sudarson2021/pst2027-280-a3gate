#!/usr/bin/env python3
"""Check the archived sensitivity sweep, then print paired observations for changed rows."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

INDEX = Path(__file__).resolve().parents[1] / "evidence" / "wp2_replication_20261218.json"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def audit(folder, record):
    sweep = record["exploratory_sensitivity"]
    manifest = (folder / "sensitivity.sha256").read_bytes()
    check(sha256(manifest).hexdigest() == sweep["manifest_sha256"], "Manifest hash mismatch")
    entries = {name: digest for digest, name in
               (line.split() for line in manifest.decode().splitlines())}
    check(set(entries) == {"sensitivity.csv", "summary.txt"}, "Unexpected manifest entries")
    for name, expected in entries.items():
        check(sha256((folder / name).read_bytes()).hexdigest() == expected, f"{name} mismatch")

    rows = {}
    with (folder / "sensitivity.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = (row["run"], int(row["attempt"]), int(row["window_ms"]), int(row["tolerance_prbs"]))
            check(key not in rows, f"Duplicate row {key}")
            rows[key] = row
    check(len(rows) == sweep["replay_rows"] == 900, "Incomplete grid")
    targets = record["targets_pct_in_order"]
    changed = set()
    for setting in sweep["per_window"]:
        ms = setting["window_ms"]
        for delta in sweep["post_guard_tolerances_prbs"]:
            differences = 0
            for run in ("run1", "run2"):
                counts = Counter()
                for i, target in enumerate(targets, 1):
                    row = rows[run, i, ms, delta]
                    frozen = rows[run, i, 200, 1]["replay"]
                    check(int(row["target_pct"]) == target and row["frozen"] == frozen,
                          f"Target or frozen result differs at {run}/{i}")
                    counts[row["replay"]] += 1
                    if row["replay"] != frozen:
                        differences += 1
                        changed.add(i)
                        print(f"{run} attempt {i} | {ms} ms +/-{delta} PRBs | "
                              f"{frozen} -> {row['replay']} | {row['reason']}")
                check(counts == Counter(setting[run]), f"Counts differ for {run}/{ms}/{delta}")
            check(differences == setting["changed_vs_frozen"], "Change count differs")
    print("Verified manifest, both files and all nine comparisons.")
    rule = record["frozen_rule"]
    for i in sorted(changed):
        cap = targets[i-1]
        prior = targets[i-2] if i > 1 else 100
        ref = rule["reference_peak_prbs_by_pct"][str(cap)]
        print(f"Attempt {i}: {prior}% -> {cap}% | reference {ref} PRBs")
        print("Run | ACK-relative ms | slots | peak | source Mbps | UE Mbps | bin checks at +/-1 PRB")
        for run in ("run1", "run2"):
            row = rows[run, i, 500, 1]
            bins = json.loads(row["bins_slots_peak_source_ue"])
            check(len(bins) == 5, "Expected five bins")
            for j, (slots, peak, source, ue) in enumerate(bins):
                left = rule["ack_guard_ms"] + rule["bin_duration_ms"] * j
                flags = []
                if slots < rule["minimum_new_dl_slots_per_bin"]:
                    flags.append("sparse_slots")
                if source < rule["minimum_source_mbps_per_bin"]:
                    flags.append("low_source_demand")
                if ue <= 0:
                    flags.append("missing_ue_delivery")
                if abs(peak - ref) > rule["tolerance_prbs"]:
                    flags.append("outside_peak_band")
                print(f"{run} | {left:3}..{left+100:3} | {slots:3} | {peak:2} | "
                      f"{source:6.3f} | {ue:6.3f} | {','.join(flags) or 'OK'}")
            print(f"{run} 500 ms +/-1 verdict: {row['replay']} ({row['reason']})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        audit(args.directory, json.loads(INDEX.read_text()))
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as error:
        parser.exit(1, f"Audit stopped: {error}\n")
