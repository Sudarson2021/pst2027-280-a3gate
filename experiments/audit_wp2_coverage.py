"""Reconstruct distinct later WP2 bins from the pinned laptop persistence CSV."""
from collections import Counter
import csv
from hashlib import sha256
from itertools import groupby
import json
import math
from pathlib import Path
import subprocess
import sys

DATA = Path(__file__).resolve().parents[1] / "evidence"


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def unpack(rows, run, attempt, target, reference):
    """Require two identical observations of every interior bin."""
    ident = f"{run} attempt {attempt}"
    check(len(rows) == 39, "Incomplete series " + ident)
    bins = []
    frozen = "UNKNOWN" if (run, attempt) == ("run1", 34) else "VERIFIED"
    counts = Counter()
    for i, row in enumerate(rows):
        start = 250 + 100*i
        check((row["run"], int(row["attempt"]), int(row["target_pct"]), row["frozen"],
               int(row["start_ms"]), int(row["end_ms"])) ==
              (run, attempt, target, frozen, start, start+200), "Metadata " + ident)
        pair = json.loads(row["bins_slots_peak_source_ue"])
        check(isinstance(pair, list) and len(pair) == 2, "Pair " + ident)
        for item in pair:
            check(isinstance(item, list) and len(item)==4 and
                  all(type(x) in (int, float) and math.isfinite(x) for x in item),
                  "Incomplete bin " + ident)
            n, peak, source, ue = item
            check(type(n) is int and n >= 0 and type(peak) is int and 0 <= peak <= 52
                  and source >= 30 and ue > 0, "Unexpected bin " + ident)
        if i:
            check(bins[-1] == pair[0], "Shared bin mismatch " + ident)
        else:
            bins.append(pair[0])
        bins.append(pair[1])
        # Independently re-derive the two observed outcomes for this archive only.
        if min(x[0] for x in pair) < 50:
            expected = ("UNKNOWN", "sparse_slots")
        else:
            check(all(abs(x[1]-reference) <= 1 for x in pair), "Peak outside band " + ident)
            expected = ("MATCH", "restore_effect" if target == 100 else "cap_effect")
        check((row["result"], row["reason"]) == expected, "Label " + ident)
        counts[expected[1]] += 1
    return bins, counts


def summarise(bins, reference):
    check(len(bins)==40, "Incomplete bin sequence")
    sparse = [i for i, b in enumerate(bins) if b[0] < 50]
    # Merge only adjacent sparse bins within this particular command.
    groups = [list(group) for _, group in groupby(enumerate(sparse), lambda x: x[1]-x[0])]
    spans = [[250+100*g[0][1], 350+100*g[-1][1]] for g in groups]
    touched = {j for i in sparse for j in (i-1, i) if 0 <= j < 39}
    return dict(sparse_bins=len(sparse), affected_windows=len(touched), episodes=len(groups),
                longest_ms=max((b-a for a,b in spans), default=0),
                min_slots=min(b[0] for b in bins),
                sparse_outside_band=sum(abs(bins[i][1]-reference)>1 for i in sparse),
                spans_ms=json.dumps(spans))


def audit(rows, public, schedule):
    check(len(rows)==3900 and len(schedule["targets_pct_in_order"])==50, "Wrong grid size")
    refs = schedule["frozen_rule"]["reference_peak_prbs_by_pct"]
    results = []
    affected = []
    for run in ("run1", "run2"):
        reasons = Counter()
        batch = []
        for attempt, target in enumerate(schedule["targets_pct_in_order"], 1):
            offset = len(results)*39
            part = rows[offset:offset+39]
            ref = refs[str(target)]
            bins, counts = unpack(part, run, attempt, target, ref)
            if attempt == 9:
                check(bins[1][0] == (48 if run=="run1" else 94), "Prior 350–450 ms audit differs")
            info = summarise(bins, ref)
            check(info["affected_windows"] == counts["sparse_slots"], "Window accounting")
            rec = dict(run=run, attempt=attempt, target_pct=target, frozen=part[0]["frozen"], **info)
            results.append(rec)
            batch.append(rec)
            reasons.update(counts)
        positions = {x["attempt"] for x in batch if x["sparse_bins"]}
        affected.append(positions)
        unknown = reasons["sparse_slots"]
        check(public[run] == dict(commands=dict(ALL_MATCH=50-len(positions),UNKNOWN=len(positions),CANDIDATE=0),
                                   windows=dict(MATCH=1950-unknown,UNKNOWN=unknown,CANDIDATE=0),
                                   reasons=dict(reasons)), "Published counts differ for " + run)
        print(run, "| sparse bins", sum(r["sparse_bins"] for r in batch), "/ 2000",
              "| episodes", sum(r["episodes"] for r in batch),
              "| longest ms", max(r["longest_ms"] for r in batch),
              "| sparse bins outside band", sum(r["sparse_outside_band"] for r in batch))
        for r in batch:
            if r["sparse_bins"] or r["frozen"]=="UNKNOWN":
                print(f"  attempt {r['attempt']:2} target {r['target_pct']:3}% frozen {r['frozen']}",
                      f"min slots {r['min_slots']} affected windows {r['affected_windows']}",
                      "sparse spans [start,end) ms", r["spans_ms"])
    print("Affected schedule positions common to both runs", sorted(affected[0] & affected[1]))
    print("4,000 distinct bins checked against 3,900 overlapping windows.")
    print("Sparse spans describe coverage only. Frozen labels unchanged.")
    return results


def main(source, output):
    root, dest = Path(source).resolve(), Path(output)
    check(not dest.exists() and not dest.is_symlink() and root not in dest.resolve().parents,
          "Choose a new CSV outside the original evidence directory")
    public = json.loads((DATA/"wp2_persistence_20261219.json").read_text())
    schedule = json.loads((DATA/"wp2_replication_20261218.json").read_text())
    check(sha256((root/"persistence.sha256").read_bytes()).hexdigest() ==
          public["persistence_manifest_sha256"], "Unexpected persistence manifest")
    subprocess.run(["sha256sum", "-c", "persistence.sha256"], cwd=root, check=True)
    check((root/"commit.txt").read_text().strip() == public["source_commit"], "Source revision")
    with (root/"windows.csv").open(newline="") as f:
        results = audit(list(csv.DictReader(f, strict=True)), public, schedule)
    with dest.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: audit_wp2_coverage.py PERSISTENCE_DIR NEW_CSV")
    main(*sys.argv[1:])
