#!/usr/bin/env python3
"""Review the benign WP1/G1 scheduler campaign using saved lab files."""

import argparse
from bisect import bisect_left
from collections import Counter
import csv
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
from statistics import median

NS = 1_000_000_000
BIN = NS // 10
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
BANDS = {20: (1, 10), 50: (11, 26), 100: (27, 52)}
GRANT = re.compile(
    r"\bDL: ue=(\d+) c-rnti=(0x[\da-f]+)\b[^,\n]*?\brb=\[(\d+)\.\.(\d+)\)([^,\n]*)",
    re.IGNORECASE,
)
NEW_TX = re.compile(r"\bnewtx=(?:true|1)\b", re.IGNORECASE)
ATTEMPT_COLUMNS = (
    "attempt_id", "prior_pct", "maximum_pct", "request_frame", "response_frame",
    "transport", "request_ns", "ack_ns", "request_to_ack_ms", "prior_peak_prbs",
    "steady_peak_prbs", "effect", "first_supporting_grant_ns", "confirmation_end_ns",
    "ack_to_first_supporting_grant_ms",
)


def read_rows(path, delimiter=","):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter, strict=True))


def epoch_ns(value):
    return int(Decimal(value) * NS)


def packet_time(row):
    return epoch_ns(row["frame.time_epoch"])


def direction(row):
    return tuple(row[key] for key in (
        "ip.src", "sctp.srcport", "ip.dst", "sctp.dstport", "sctp.verification_tag",
    ))


def load_grants(path, ue_index, rnti):
    records = []
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            for match in GRANT.finditer(line):
                ue, radio_id, start, stop, details = match.groups()
                if int(ue) != ue_index or int(radio_id, 16) != rnti or not NEW_TX.search(details):
                    continue
                stamp = datetime.fromisoformat(line.split()[0]).replace(tzinfo=timezone.utc) - EPOCH
                records.append(((stamp.days * 86400 + stamp.seconds) * NS + stamp.microseconds * 1000,
                                int(stop) - int(start)))
    return sorted(records)


def latency_stats(values):
    ordered = sorted(float(value) for value in values if value != "")
    if not ordered:
        return {"n": 0}
    return {"n": len(ordered), "min": ordered[0], "median": round(median(ordered), 4),
            "p95": ordered[(95 * len(ordered) + 99) // 100 - 1], "max": ordered[-1]}


def review(schedule, frames, reference, grants, function=3):
    if not schedule or len({int(row["attempt_id"]) for row in schedule}) != len(schedule):
        raise ValueError("schedule must have distinct attempt IDs")
    forward = direction(next(row for row in reference if "RICcontrolRequest" in row["_ws.col.info"]))
    reverse = direction(next(row for row in reference if "RICcontrolAcknowledge" in row["_ws.col.info"]))
    if not all(forward + reverse) or forward[:4] != reverse[2:4] + reverse[:2]:
        raise ValueError("reference capture does not supply reversed SCTP endpoints and tags")

    times = [tick for tick, _ in grants]
    widths = [width for _, width in grants]

    def peak(start, end):
        return max(widths[bisect_left(times, start):bisect_left(times, end)], default=0)

    def in_band(width, target):
        low, high = BANDS[target]
        return low <= width <= high

    def matching(attempt, endpoint, kinds):
        return [frame for frame in frames if direction(frame) == endpoint
                and (frame["e2ap.RANfunctionID"], frame["e2ap.ricRequestorID"],
                     frame["e2ap.ricInstanceID"]) == (str(function), str(attempt), "0")
                and any(kind in frame["_ws.col.info"] for kind in kinds)]

    rows = []
    requests = {int(row["attempt_id"]): matching(int(row["attempt_id"]), forward, ("RICcontrolRequest",))
                for row in schedule}
    previous = 100
    for planned in schedule:
        attempt, cap = int(planned["attempt_id"]), int(planned["maximum_pct"])
        if cap not in BANDS:
            raise ValueError(f"attempt {attempt}: unsupported G1 setting {cap}")
        result = dict.fromkeys(ATTEMPT_COLUMNS, "")
        result.update(attempt_id=attempt, prior_pct=previous, maximum_pct=cap, effect="unassessed")
        previous = cap
        rows.append(result)

        request = requests[attempt]
        if len(request) != 1:
            result["transport"] = "request ambiguous" if request else "request missing"
            continue
        request = request[0]
        start = packet_time(request)
        result.update(request_frame=request["frame.number"], request_ns=start)
        end = min([start + 5 * NS, *(
            packet_time(frame) for requests_at_id in requests.values() for frame in requests_at_id
            if packet_time(frame) > start
        )])
        replies = [row for row in matching(attempt, reverse, ("RICcontrolAcknowledge", "RICcontrolFailure"))
                   if start <= packet_time(row) < end]
        if len(replies) != 1:
            result["transport"] = "response ambiguous" if replies else "response missing"
            continue

        response = replies[0]
        result["response_frame"] = response["frame.number"]
        if "RICcontrolFailure" in response["_ws.col.info"]:
            result["transport"] = "failure"
            continue
        ack = packet_time(response)
        before = peak(start - NS // 4, start)
        steady = peak(ack + NS // 4, end - NS // 4)
        result.update(transport="ACK", ack_ns=ack, request_to_ack_ms=f"{(ack-start)/1e6:.3f}",
                      prior_peak_prbs=before, steady_peak_prbs=steady)
        if not in_band(before, result["prior_pct"]):
            result["effect"] = "prior state unconfirmed"
            continue
        if not in_band(steady, cap):
            result["effect"] = "steady peak outside band" if steady else "no steady grants"
            continue
        result["effect"] = "no sustained window"
        for tick, width in grants[bisect_left(times, start):bisect_left(times, end - 3 * BIN)]:
            if in_band(width, cap) and all(in_band(peak(tick+i*BIN, tick+(i+1)*BIN), cap) for i in range(3)):
                result.update(effect="observed", first_supporting_grant_ns=tick,
                              confirmation_end_ns=tick + 3 * BIN,
                              ack_to_first_supporting_grant_ms=f"{(tick-ack)/1e6:.3f}")
                break
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="local campaign evidence directory")
    parser.add_argument("--ue-index", type=int, required=True)
    parser.add_argument("--rnti", type=lambda value: int(value, 0), required=True)
    parser.add_argument("--output", type=Path, required=True, help="new attempt CSV path")
    args = parser.parse_args()
    root = args.run
    try:
        grants = load_grants(root / "du.log", args.ue_index, args.rnti)
        rows = review(read_rows(root / "schedule.csv"), read_rows(root / "e2-control-endpoints.tsv", "\t"),
                      read_rows(root / "first-pilot-endpoints.tsv", "\t"), grants)
        with args.output.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=ATTEMPT_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    except (OSError, ValueError, KeyError, StopIteration, csv.Error) as error:
        parser.exit(2, f"Input or output error: {error}\n")
    print(json.dumps({
        "planned": len(rows), "new_grants": len(grants),
        "transport": Counter(row["transport"] for row in rows),
        "effect": Counter(row["effect"] for row in rows),
        "request_to_ack_ms": latency_stats(row["request_to_ack_ms"] for row in rows),
        "ack_to_first_supporting_grant_ms": latency_stats(row["ack_to_first_supporting_grant_ms"] for row in rows),
    }, indent=2))


if __name__ == "__main__":
    main()
