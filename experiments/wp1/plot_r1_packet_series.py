#!/usr/bin/env python3
"""Plot DU grants and UE UDP payload arrivals on the lab packet clock."""

import argparse
from collections import Counter
import csv
from decimal import Decimal
from pathlib import Path
import re

BIN_NS = 100_000_000
NS = 1_000_000_000


def read_rows(path, delimiter=","):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter, strict=True))


def receiver_bins(path, origin_ns):
    counts = Counter()
    flows = set()
    for row in read_rows(path, "\t"):
        if int(row["udp.length"]) != 1208:
            raise ValueError("expected 1200-byte UDP data payloads")
        flows.add(tuple(row[key] for key in ("ip.src", "udp.srcport", "ip.dst", "udp.dstport")))
        timestamp_ns = int(Decimal(row["frame.time_epoch"]) * NS)
        counts[(timestamp_ns - origin_ns) // BIN_NS] += 1200
    if len(flows) != 1 or not counts:
        raise ValueError(f"expected one UE-bound flow, found {len(flows)}")
    for index in range(min(counts), max(counts) + 1):
        payload_bytes = counts[index]
        yield index / 10, (index + 1) / 10, payload_bytes, payload_bytes * 8 / 100_000


def plot(du, receiver, requests, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, (upper, lower) = plt.subplots(2, 1, sharex=True, figsize=(7.1, 3.65),
                                           layout="constrained")
    du_x = [float(row["start_s"]) for row in du]
    du_y = [float(row["peak_newtx_prbs"]) if row["peak_newtx_prbs"] else float("nan") for row in du]
    upper.step(du_x, du_y, where="post", linewidth=1.3, color="#235789")
    lower.stairs([row[3] for row in receiver], [row[0] for row in receiver] + [receiver[-1][1]],
                 linewidth=1.3, color="#16755a", baseline=None)
    for marker in requests:
        when = float(marker["relative_s"])
        for axis in (upper, lower):
            axis.axvline(when, color="#555555", linestyle="--", alpha=0.65, linewidth=0.8)
        upper.annotate(f'{marker["maximum_pct"]}%', (when, 0.97),
                       xycoords=upper.get_xaxis_transform(), xytext=(4, -2),
                       textcoords="offset points", va="top", fontsize=9)
    upper.set(ylabel="Peak DL grant (PRBs)", ylim=(0, 56))
    lower.set(ylabel="UE UDP payload (Mbit/s)", xlabel="Seconds from first E2 request")
    for axis in (upper, lower):
        axis.grid(axis="y", alpha=0.2, linewidth=0.6)
        axis.spines[["right", "top"]].set_visible(False)
    figure.savefig(output / "R1_Benign_Quota_Timeline.pdf")
    figure.savefig(output / "R1_Benign_Quota_Timeline.png", dpi=220)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture_dir", type=Path)
    parser.add_argument("attempts_csv", type=Path)
    parser.add_argument("series_dir", type=Path)
    parser.add_argument("output_dir", type=Path, help="new output directory")
    args = parser.parse_args()
    try:
        for name in ("e2-capture.log", "ue-capture.log"):
            report = (args.capture_dir / name).read_text()
            if not re.search(r"^0 packets? dropped by kernel$", report, re.MULTILINE):
                raise ValueError(f"{name} lacks a verified zero kernel-drop count")
        attempts = read_rows(args.attempts_csv)
        if [(row["maximum_pct"], row["transport"], row["effect"]) for row in attempts] != [
            (str(setting), "ACK", "observed") for setting in (20, 50, 100)
        ]:
            raise ValueError("review the scheduled 20→50→100 transitions before plotting")
        origin = int(attempts[0]["request_ns"])
        markers = read_rows(args.series_dir / "e2_and_effect_markers.csv")
        requests = [row for row in markers if row["event"] == "request"]
        if [Decimal(row["relative_s"]) for row in requests] != [
            Decimal(int(row["request_ns"]) - origin) / NS for row in attempts
        ]:
            raise ValueError("control markers do not match the review timestamps")
        du = read_rows(args.series_dir / "du_grants_100ms.csv")
        if not du:
            raise ValueError("DU series is empty")
        receiver = list(receiver_bins(args.capture_dir / "ue-datagrams.tsv", origin))
        if receiver[0][0] >= 0 or receiver[-1][1] <= float(requests[-1]["relative_s"]) + 0.3:
            raise ValueError("receiver capture does not bracket all three transitions")
        out = args.output_dir
        out.mkdir()
        with (out / "ue_payload_100ms.csv").open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("start_s", "end_s", "udp_payload_bytes", "ue_udp_payload_mbps"))
            writer.writerows(receiver)
        plot(du, receiver, requests, out)
        print(f"UE payload bins: {len(receiver)} | DU grant bins: {len(du)} | verified transitions: {len(requests)}")
        print(f"R1 outputs: {out}")
    except (ImportError, OSError, ValueError, KeyError, csv.Error) as error:
        parser.exit(2, f"R1 input or output error: {error}\n")


if __name__ == "__main__":
    main()
