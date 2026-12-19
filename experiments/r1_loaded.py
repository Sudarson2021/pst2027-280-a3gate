"""Review a bounded, control-free baseline on the single-UE ZeroMQ bench."""
import json
from pathlib import Path
import sys


def score(bins, source, received):
    if any(len(x) != 2 for x in (bins, source, received)):
        raise ValueError("Expected two complete bins")
    rows = []
    for i, ((slots, peak), tx, rx) in enumerate(zip(bins, source, received)):
        issues = []
        if slots < 50:
            issues.append("sparse_slots")
        if tx < 30:
            issues.append("low_demand")
        if rx <= 0:
            issues.append("no_delivery")
        if not 47 <= peak <= 49:
            issues.append("outside_reference")
        rows.append(dict(start_ms=4000 + i*100, slots=slots, peak_prbs=peak,
                         source_mbps=tx, ue_mbps=rx, issues=issues))
    return dict(bins=rows, outcome="INCONCLUSIVE" if any(r["issues"] for r in rows)
                else "BASELINE_MATCH")


def review(path, wp2):
    tx, flow = wp2.traffic(path/"source.tsv")
    rx, other = wp2.traffic(path/"ue.tsv")
    if flow != other or flow[0] != "5209":
        raise ValueError("UDP flow mismatch")
    start = tx[0] + 4_000_000_000
    if min(tx[-1], rx[-1]) < start + 200_000_000:
        raise ValueError("Capture ended before the scoring window was covered")
    slots = wp2.load_slots(path/"du.log")
    return score(wp2.windows(slots, start), wp2.rates(tx, start), wp2.rates(rx, start))


if __name__ == "__main__":
    # The wrapper stages the two digest-checked WP2 readers in a new private directory.
    root = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(root/"readers"))
    import wp2
    result = review(root, wp2)
    print(json.dumps(result, indent=2))
    if result["outcome"] != "BASELINE_MATCH":
        sys.exit(2)
