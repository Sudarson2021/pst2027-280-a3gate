#!/usr/bin/env python3
"""Exploratory WP2 replay. No radio access. Never writes into either run.

Keep the prior check, demand, coverage, 50 ms guard and deadline fixed.
Require every post-guard 100 ms bin to qualify. Vary only the number of
consecutive bins and the post-guard PRB tolerance. Flag persistent capped
overshoot for review. No flag here establishes a confirmed divergence.
"""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_wp2 as saved

require = saved.require
GRID = [(n, delta) for n in (2, 3, 5) for delta in (0, 1, 2)]


def classify(target, reference, bins, delta):
    # Each tuple holds populated slots, peak PRBs, offered and received Mbit/s.
    if any(b[3] <= 0 for b in bins):
        return "UNKNOWN", "missing_ue_delivery"
    if any(b[2] < 30 for b in bins):
        return "UNKNOWN", "low_source_demand"
    if any(b[0] < 50 for b in bins):
        return "UNKNOWN", "sparse_slots"
    if all(abs(b[1] - reference) <= delta for b in bins):
        return "VERIFIED", "restore_effect" if target == 100 else "cap_effect"
    if target < 100 and all(b[1] > reference + delta for b in bins):
        return "DIVERGED", "sustained_overshoot_requires_review"
    return "UNKNOWN", "inconclusive_peaks"


def replay(w, capture, rows, key):
    slots = w.load_slots(capture / "du.log")
    source, sf = w.traffic(capture / "source.tsv")
    ue, uf = w.traffic(capture / "ue.tsv")
    require(sf == uf, f"{key} flow mismatch")
    for i, row in enumerate(rows):
        req, ack = int(row["request_ns"]), int(row["ack_ns"])
        start = ack + w.GUARD
        target = int(row["maximum_pct"])
        prior = w.windows(slots, req - 2 * w.BIN)
        before = [b[1] for b in prior]
        require(min(n for n, _ in prior) >= w.MIN_SLOTS and
                w.matched(before, int(row["prior_pct"])) and
                before == json.loads(row["prior_peaks"]), f"{key} prior mismatch at {i+1}")
        bins = []
        for k in range(5):
            left = start + k * w.BIN
            count, peak = w.windows(slots, left)[0]
            bins.append((count, peak, w.rates(source, left)[0], w.rates(ue, left)[0]))
        for j, field in enumerate(("slot_counts", "peaks", "offered_mbps", "ue_mbps")):
            require([b[j] for b in bins[:2]] == json.loads(row[field]),
                    f"{key} {field} mismatch at {i+1}")
        for n, delta in GRID:
            end = start + n * w.BIN
            if end > req + w.g1.NS or (i+1 < len(rows) and end > int(rows[i+1]["request_ns"])):
                verdict, reason = "UNKNOWN", "deadline_or_overlap"
            elif any(t[0] > req - 2*w.BIN or t[-1] < end for t in (source, ue)):
                verdict, reason = "UNKNOWN", "incomplete_traffic_interval"
            else:
                verdict, reason = classify(target, w.REFERENCE[target], bins[:n], delta)
            if (n, delta) == (2, 1):
                require((verdict, reason) == (row["verdict"], row["reason"]),
                        f"{key} frozen replay mismatch at {i+1}")
            yield dict(run=key, attempt=i+1, target_pct=target, window_ms=n*100,
                       tolerance_prbs=delta, frozen=row["verdict"], replay=verdict,
                       reason=reason, bins_slots_peak_source_ue=json.dumps(bins[:n]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run1", type=Path)
    parser.add_argument("run2", type=Path)
    parser.add_argument("output", type=Path, help="New CSV outside both archives")
    args = parser.parse_args()
    pair = json.loads((saved.EVIDENCE / "wp2_replication_20261218.json").read_text())
    first = json.loads((saved.EVIDENCE / pair["first_holdout"]).read_text())
    roots = [args.run1.resolve(), args.run2.resolve()]
    output = args.output.resolve()
    require(not args.output.is_symlink() and not output.exists() and
            all(root not in output.parents for root in roots), "Choose a new external CSV")
    digests = {"wp2.py": "7ec320fb20aa5582f8188acdf822d525b1548401c3f9c3388ae2ad89ea49a3bb",
               "review_g1.py": "5cd706823a757c96d2aff0832e37e7662324d90d3f83544b5ca64ae605f0e774"}
    for root, public in zip(roots, (first, pair)):
        saved.check_manifests(root, public)
        for name, digest in digests.items():
            require(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest,
                    f"Unexpected reviewer in {name}")
    # Both runs used the same pinned reviewer. Load it once for the two archives.
    sys.path.append(str(roots[0]))
    import wp2 as w
    for mod in (w, w.g1):
        require(Path(mod.__file__).resolve() == (roots[0] / (mod.__name__ + ".py")).resolve(),
                "Unexpected reviewer import")
    data = []
    for root, public, key in zip(roots, (first, pair), ("run1", "run2")):
        rows = saved.rows(root / "capture/results.csv")
        saved.compare(rows, public, pair, key)
        data.extend(replay(w, root / "capture", rows, key))
    require(len(data) == 100 * len(GRID), "Incomplete replay")
    with output.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    print("Frozen replay matched all 100 rows. Exploratory comparisons only.")
    print("ms  +/-PRB   Run1 V/U/D   Run2 V/U/D   changed vs frozen (of 100)")
    for n, delta in GRID:
        subset = [r for r in data if (r["window_ms"], r["tolerance_prbs"]) == (100*n, delta)]
        groups = []
        for key in ("run1", "run2"):
            counts = Counter(r["replay"] for r in subset if r["run"] == key)
            groups.append("/".join(str(counts[s]) for s in ("VERIFIED", "UNKNOWN", "DIVERGED")))
        changes = sum(r["replay"] != r["frozen"] for r in subset)
        print(f"{n*100}    {delta}       {groups[0]:12} {groups[1]:12} {changes}")
    print("D denotes a candidate requiring independent review.")
    print("Saved", output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, csv.Error, subprocess.CalledProcessError) as exc:
        sys.exit(f"Replay stopped: {exc}")
