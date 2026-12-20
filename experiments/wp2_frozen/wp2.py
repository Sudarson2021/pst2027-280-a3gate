"""Offline calibration checks and fixed-window scoring for one WP2 lab bench."""
from array import array
from bisect import bisect_left
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import csv
import re
import sys

import review_g1 as g1

ROOT = Path(__file__).resolve().parent
MS = 1_000_000
BIN = 100 * MS
GUARD = 50 * MS
MIN_SLOTS = 50
MIN_LOAD = 30
DELTA = 1
REFERENCE = {20: 10, 35: 18, 50: 26, 75: 39, 100: 48}
SLOT = re.compile(r"\[\s*(\d+)\.(\d+)\]\s+Slot decisions pci=(\d+)\b")
BASIS = (100, 20, 35, 100, 35, 20, 100, 35, 100, 20, 50, 75, 35,
         75, 50, 100, 75, 100, 75, 35, 75, 50, 35, 50, 75, 20, 50,
         75, 100, 50, 100, 20, 75, 20, 100, 35, 50, 20, 75, 100, 50,
         20, 50, 35, 75, 20, 35, 20, 35, 50, 100)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def save_csv(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_slots(path):
    """Sum disjoint new allocations per physical slot. Keep SFN wraps distinct."""
    slots = []
    last_seen = {}
    with path.open(errors="replace") as stream:
        for line in stream:
            if "dl: ue=0 c-rnti=0x4601" not in line.lower():
                continue
            marker = SLOT.search(line)
            check(marker, "Unknown DU slot layout. Review the slot sample.")
            frame, slot, pci = map(int, marker.groups())
            check(pci == 1, "Unexpected PCI for the selected UE")
            masks = 0
            matches = 0
            for grant in g1.GRANT.finditer(line):
                ue, rnti, start, stop, details = grant.groups()
                if int(ue) or int(rnti, 16) != 0x4601:
                    continue
                matches += 1
                if not g1.NEW_TX.search(details):
                    continue
                start, stop = int(start), int(stop)
                check(0 <= start < stop <= 52, "RB span outside the 52-PRB carrier")
                mask = ((1 << (stop - start)) - 1) << start
                check(not (masks & mask), "Overlapping allocations in a single slot")
                masks |= mask
            check(matches == line.lower().count("dl: ue=0 c-rnti=0x4601"), "Unparsed target DL entry")
            if not masks:
                continue
            stamp = datetime.fromisoformat(line.split()[0]).replace(tzinfo=timezone.utc)
            elapsed = stamp - g1.EPOCH
            tick = (elapsed.days * 86400 + elapsed.seconds) * g1.NS + elapsed.microseconds * 1000
            key = (pci, frame, slot)
            if key in last_seen:
                check(tick - last_seen[key] > g1.NS, "Duplicate slot decision or clock reversal")
            last_seen[key] = tick
            slots.append((tick, bin(masks).count("1")))
    check(slots, "No new DU grants for PCI 1, UE 0, C-RNTI 0x4601")
    return sorted(slots)


def windows(slots, start):
    bins = []
    for left in (start, start + BIN):
        lo = bisect_left(slots, (left,))
        hi = bisect_left(slots, (left + BIN,))
        bins.append((hi - lo, max((width for _, width in slots[lo:hi]), default=0)))
    return bins


def rates(times, start):
    return [round((bisect_left(times, left + BIN) - bisect_left(times, left)) * 0.096, 3)
            for left in (start, start + BIN)]


def traffic(path):
    times = array("q")
    flows = set()
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            check(row["udp.length"] == "1208", "Expected a 1200-byte UDP payload")
            flows.add((row["udp.srcport"], row["udp.dstport"]))
            times.append(g1.packet_time(row))
    check(len(flows) == 1 and times, f"Expected one measured UDP flow in {path.name}")
    if any(a > b for a, b in zip(times, times[1:])):
        times = array("q", sorted(times))
    return times, flows.pop()


def matched(peaks, cap):
    return all(abs(peak - REFERENCE[cap]) <= DELTA for peak in peaks)


def decide(cap, peaks, counts, offered):
    if min(offered) < MIN_LOAD:
        return "UNKNOWN", "low_source_demand"
    if min(counts) < MIN_SLOTS:
        return "UNKNOWN", "sparse_slots"
    if matched(peaks, cap):
        return "VERIFIED", "restore_effect" if cap == 100 else "cap_effect"
    if cap < 100 and min(peaks) > REFERENCE[cap] + DELTA:
        return "DIVERGED", "sustained_overshoot_requires_review"
    return "UNKNOWN", "inconclusive_peaks"


def prepare(evidence):
    prior = g1.read_rows(evidence / "wp2-calibration-ToQj5v/wp2-window-calibration.csv")
    comparison = {(row["run"], int(row["attempt"])): row for row in prior
                  if row["window_ms"] == "200"}
    check(len(comparison) == 36, "Expected 36 historical calibration rows")
    paths = [
        ("g1", "wp1_gnb_20261216T140027Z_8YEQSm/rc-g1-30-IXxVXs", 30),
        ("aligned", "r1-aligned-20261217T193213Z", 3),
        ("pilot", "r1-pilot-35-75-KybTYp/capture", 3),
    ]
    audit = []
    print("=== SLOT REPLAY ===")
    for label, directory, count in paths:
        run = evidence / directory
        slots = load_slots(run / "du.log")
        schedule = g1.read_rows(run / "schedule.csv")
        check(len(schedule) == count, f"{label}: schedule length changed")
        g1.BANDS = {cap: (width, width) for cap, width in REFERENCE.items()}
        attempts = g1.review(schedule, g1.read_rows(run / "e2-control-endpoints.tsv", "\t"),
                             g1.read_rows(run / "first-pilot-endpoints.tsv", "\t"), slots)
        cover = []
        for row in attempts:
            check(row["transport"] == "ACK", f"{label}: unmatched control")
            bins = windows(slots, row["ack_ns"] + GUARD)
            cap = row["maximum_pct"]
            old = comparison[label, row["attempt_id"]]
            peaks = [peak for _, peak in bins]
            minimum = min(n for n, _ in bins)
            check(int(old["cap_pct"]) == cap, "Calibration target differs")
            check(peaks == list(map(int, old["bin_peaks_prbs"].split())), "Slot/grant peak disagreement")
            check(minimum >= MIN_SLOTS and matched(peaks, cap), "Replayed slots fail candidate rule")
            cover.append(minimum)
            audit.append(dict(run=label, attempt=row["attempt_id"], cap=cap,
                              slots_1=bins[0][0], slots_2=bins[1][0], peak_1=peaks[0], peak_2=peaks[1]))
        print(f"{label}: {count}/{count} compatible with DU rule, minimum {min(cover)} slots/bin")
    source = evidence / "wp2-source-check-SUzYzn"
    for rate in (35, 5):
        times, _ = traffic(source / f"source-{rate}.tsv")
        check(times[-1] - times[0] >= 5500 * MS, "Source check has incomplete coverage")
        samples = [rates(times, times[0] + i * BIN)[0] for i in range(5, 55)]
        check(min(samples) >= MIN_LOAD if rate == 35 else max(samples) < MIN_LOAD,
              "Source gate did not separate loads")
        print(f"Source {rate}: {min(samples):.3f} to {max(samples):.3f} Mbit/s")
    save_csv(ROOT / "slot-replay.csv", audit)
    pairs = list(zip(BASIS, BASIS[1:]))
    check(len(pairs) == 50 and BASIS[0] == BASIS[-1] == 100, "Invalid endpoints")
    check(Counter(BASIS[1:]) == Counter({cap: 10 for cap in REFERENCE}), "Unbalanced targets")
    check(len(set(pairs)) == 20 and all(a != b for a, b in pairs), "Invalid transition coverage")
    save_csv(ROOT / "schedule.csv", [dict(attempt_id=i, prior_pct=a, maximum_pct=b)
                                    for i, (a, b) in enumerate(pairs, 1)])
    print("Schedule: 50 planned commands, 10 per target, last target 100%")


def baseline(path):
    slots = load_slots(path)
    first = slots[-1][0] - 2 * BIN
    bins = windows(slots, first)
    print("Pre-control (slots, PRBs):", bins)
    check(min(n for n, _ in bins) >= MIN_SLOTS and matched([p for _, p in bins], 100),
          "High-grant baseline unavailable. No quotas sent.")


def join(frames, attempt):
    rows = [r for r in frames if r["e2ap.ricRequestorID"] == str(attempt)]
    requests = [r for r in rows if "RICcontrolRequest" in r["_ws.col.info"]]
    replies = [r for r in rows if "RICcontrolAcknowledge" in r["_ws.col.info"]
               or "RICcontrolFailure" in r["_ws.col.info"]]
    if len(requests) != 1 or len(replies) != 1:
        return "missing_or_ambiguous", None, None
    request, reply = requests[0], replies[0]
    if g1.direction(request)[:4] != g1.direction(reply)[2:4] + g1.direction(reply)[:2]:
        return "endpoint_mismatch", None, None
    if "RICcontrolFailure" in reply["_ws.col.info"]:
        return "failure", request, reply
    return "ACK", request, reply


def score(run):
    planned = g1.read_rows(ROOT / "schedule.csv")
    frames = g1.read_rows(run / "e2-control-endpoints.tsv", "\t")
    check(len(planned) == 50, "Expected 50 rows in the frozen schedule")
    issues = []
    slots, source, ue = [], [], []
    for name in ("source", "ue", "e2"):
        report = (run / f"{name}-capture.log").read_text()
        if not re.search(r"^0 packets? dropped by kernel$", report, re.M):
            issues.append(f"{name}_capture_quality")
    try:
        slots = load_slots(run / "du.log")
        source, src_flow = traffic(run / "source.tsv")
        ue, ue_flow = traffic(run / "ue.tsv")
        check(src_flow == ue_flow, "Source and UE flows differ")
    except (ValueError, OSError, KeyError) as exc:
        issues.append(str(exc))
    sends = re.findall(r"attempt=(\S+) maximum_pct=(\d+)", (run / "xapp.log").read_text())
    expected = [(row["attempt_id"], row["maximum_pct"]) for row in planned]
    if sends != expected:
        issues.append("send_schedule_mismatch")
    if (run / "status.txt").read_text().strip() != "0 0 0":
        issues.append("traffic_or_xapp_error")
    for row in frames:
        if (row["e2ap.RANfunctionID"] != "3" or row["e2ap.ricInstanceID"] != "0"
                or row["e2ap.ricRequestorID"] not in {str(i) for i in range(1, 51)}
                or not all(g1.direction(row))):
            issues.append("unexpected_control")
            break
    forward = {g1.direction(r) for r in frames if "RICcontrolRequest" in r["_ws.col.info"]}
    reverse = {g1.direction(r) for r in frames if "RICcontrolRequest" not in r["_ws.col.info"]}
    if len(forward) != 1 or len(reverse) != 1:
        issues.append("association_ambiguous")
    requests = sorted(g1.packet_time(r) for r in frames if "RICcontrolRequest" in r["_ws.col.info"])
    if any(b - a < g1.NS for a, b in zip(requests, requests[1:])):
        issues.append("overlapping_requests")
    print("=== WP2 HOLDOUT REVIEW ===")
    if issues:
        print("Evidence quality:", issues)
    results = []
    for item in planned:
        attempt = int(item["attempt_id"])
        cap = int(item["maximum_pct"])
        transport, request, reply = join(frames, attempt)
        row = dict(item, transport=transport, request_frame="", response_frame="", request_ns="",
                   ack_ns="", observation_end_ns="", prior_peaks="", slot_counts="", peaks="",
                   offered_mbps="", ue_mbps="", verdict="UNKNOWN", reason=transport)
        results.append(row)
        if request is None:
            continue
        start = g1.packet_time(request)
        row.update(request_frame=request["frame.number"], response_frame=reply["frame.number"],
                   request_ns=start)
        if transport != "ACK":
            continue
        ack = g1.packet_time(reply)
        left = ack + GUARD
        end = left + 2 * BIN
        row.update(ack_ns=ack, observation_end_ns=end)
        if issues:
            row["reason"] = "run_quality"
            continue
        if not start <= ack or end > start + g1.NS:
            row["reason"] = "timing_or_timeout"
            continue
        if any(ts[0] > start - 2 * BIN or ts[-1] < end for ts in (source, ue)):
            row["reason"] = "incomplete_traffic_interval"
            continue
        prior = windows(slots, start - 2 * BIN)
        before = [peak for _, peak in prior]
        bins = windows(slots, left)
        counts = [n for n, _ in bins]
        peaks = [peak for _, peak in bins]
        offered = rates(source, left)
        received = rates(ue, left)
        row.update(prior_peaks=before, slot_counts=counts, peaks=peaks,
                   offered_mbps=offered, ue_mbps=received)
        if min(n for n, _ in prior) < MIN_SLOTS or not matched(before, int(item["prior_pct"])):
            row["reason"] = "prior_unconfirmed"
            continue
        if min(received) <= 0:
            row["reason"] = "missing_ue_delivery"
            continue
        row["verdict"], row["reason"] = decide(cap, peaks, counts, offered)
    save_csv(run / "results.csv", results)
    for key in ("transport", "verdict", "reason"):
        print(key, dict(Counter(r[key] for r in results)))
    for cap in REFERENCE:
        group = [r for r in results if int(r["maximum_pct"]) == cap]
        print(f"{cap}%: {sum(r['verdict'] == 'VERIFIED' for r in group)}/{len(group)} VERIFIED")
    for row in results:
        if row["verdict"] != "VERIFIED":
            print(row["attempt_id"], row["verdict"], row["reason"], row["peaks"], row["slot_counts"])
    print("Final 100% restoration:", results[-1]["verdict"], results[-1]["peaks"])
    print("All 50 consecutive effects verified:", all(r["verdict"] == "VERIFIED" for r in results))
    print("Results:", run / "results.csv")


if __name__ == "__main__":
    try:
        {"prepare": prepare, "baseline": baseline, "score": score}[sys.argv[1]](Path(sys.argv[2]))
    except (ValueError, OSError, KeyError, StopIteration, csv.Error) as exc:
        sys.exit(f"WP2 stopped during {sys.argv[1]}: {exc or 'input unavailable'}")
