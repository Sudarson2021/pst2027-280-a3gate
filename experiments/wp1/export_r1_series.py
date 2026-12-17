#!/usr/bin/env python3
"""Export R1 grant bins, control markers and receiver throughput for plotting."""

import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path
import re

from review_g1 import BIN, NS, load_grants, read_rows

RECEIVER = re.compile(
    r"^\[\s*\d+\]\s+(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s+sec\s+"
    r"[\d.]+\s+\S+\s+([\d.]+)\s+([KMG]?)bits/sec\s+([\d.]+)\s+ms\s+"
    r"(-?\d+)\s*/\s*(\d+)\s*\([^)]*\)\s*$"
)
UNIT_TO_MBPS = {"": Decimal("0.000001"), "K": Decimal("0.001"), "M": Decimal(1), "G": Decimal(1000)}


def grant_bins(grants, origin):
    buckets = {}
    for tick, prbs in grants:
        key = (tick - origin) // BIN
        highest, count = buckets.get(key, (0, 0))
        buckets[key] = max(highest, prbs), count + 1
    if not buckets:
        raise ValueError("no matching new DU scheduler grants")
    for key in range(min(buckets), max(buckets) + 1):
        highest, count = buckets.get(key, ("", 0))
        yield (Decimal(key) / 10, Decimal(key + 1) / 10, highest, count)


def receiver_intervals(path, offset):
    previous = None
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            interval = RECEIVER.fullmatch(line.rstrip())
            if not interval:
                continue
            start, end, rate, unit, jitter, lost, total = interval.groups()
            start, end = Decimal(start), Decimal(end)
            if end <= start or (previous is not None and start < previous):
                raise ValueError("overlapping or unordered intervals; select one UDP receiver stream")
            previous = end
            yield (start, end, "" if offset is None else start + offset,
                   "" if offset is None else end + offset,
                   Decimal(rate) * UNIT_TO_MBPS[unit], jitter, lost, total)


def control_markers(attempts, origin):
    for row in attempts:
        for event, column in (("request", "request_ns"), ("ack", "ack_ns"),
                              ("first_supporting_grant", "first_supporting_grant_ns"),
                              ("confirmation_end", "confirmation_end_ns")):
            if row[column]:
                yield (row["attempt_id"], row["maximum_pct"], event,
                       Decimal(int(row[column]) - origin) / NS, row["transport"], row["effect"])


def save_csv(path, columns, rows):
    with path.open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("attempts", type=Path, help="timestamped CSV from review_g1.py")
    parser.add_argument("output_dir", type=Path, help="a new output directory")
    parser.add_argument("--ue-index", type=int, required=True)
    parser.add_argument("--rnti", type=lambda value: int(value, 0), required=True)
    parser.add_argument("--ue-zero-offset-s", type=Decimal, help="measured UE t=0 relative to first E2 request")
    parser.add_argument("--ue-alignment-uncertainty-ms", type=Decimal, help="measured clock-alignment uncertainty")
    args = parser.parse_args()
    offset, uncertainty = args.ue_zero_offset_s, args.ue_alignment_uncertainty_ms
    if (offset is None) != (uncertainty is None):
        parser.error("provide the measured UE offset and its uncertainty together")
    if offset is not None and (not offset.is_finite() or not uncertainty.is_finite() or uncertainty < 0):
        parser.error("alignment needs finite values and a non-negative uncertainty")
    try:
        attempts = read_rows(args.attempts)
        origin = min((int(row["request_ns"]) for row in attempts if row["request_ns"]), default=None)
        if origin is None:
            raise ValueError("attempt CSV contains no request timestamps")
        du = list(grant_bins(load_grants(args.run / "du.log", args.ue_index, args.rnti), origin))
        ue = list(receiver_intervals(args.run / "ue-iperf.log", offset))
        if not ue:
            raise ValueError("receiver log contains no matched UDP interval rows")
        markers = list(control_markers(attempts, origin))
        out = args.output_dir
        out.mkdir()
        save_csv(out / "du_grants_100ms.csv", ("start_s", "end_s", "peak_newtx_prbs", "grants"), du)
        save_csv(out / "ue_receiver.csv", ("ue_start_s", "ue_end_s", "aligned_start_s", "aligned_end_s",
                                           "receive_mbps", "jitter_ms", "lost_datagrams", "total_datagrams"), ue)
        save_csv(out / "e2_and_effect_markers.csv", ("attempt_id", "maximum_pct", "event", "relative_s",
                                                     "transport", "effect"), markers)
        summary = {"du_e2_origin": "first E2 request", "du_bins": len(du), "ue_intervals": len(ue),
                   "markers": len(markers), "ue_time_origin": "iperf3 receiver start",
                   "ue_zero_offset_s": str(offset) if offset is not None else None,
                   "ue_alignment_uncertainty_ms": str(uncertainty) if uncertainty is not None else None}
        (out / "time_basis.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, csv.Error) as error:
        parser.exit(2, f"Input or output error: {error}\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
