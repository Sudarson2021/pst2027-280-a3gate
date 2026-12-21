"""Retrospective D3 source coverage. No radio, network or process actions."""
import argparse
from bisect import bisect_left
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
E = HERE.parent / "evidence"
sys.path[:0] = [str(HERE / "wp2_frozen"), str(HERE / "wp1"), str(HERE)]
import wp2 as w
from r1_d3_measure import classify

MS, BIN = 1_000_000, 100_000_000
LEAD = 50 * MS
REF = E / "r1_d3_guard_20261221.json"


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(name):
    return json.loads((E / ("r1_" + name + ".json")).read_bytes())


def verify_message(folder=None):
    m = read("d4_message_laptop_20261221")
    entries = m["reconstructed_entries"]
    names = ("environment.txt", "tests.txt", "message.json", "summary.txt")
    check(set(entries) == set(names), "D4 entries")
    manifest = "".join(f"{entries[k]}  {k}\n" for k in names).encode()
    check(sha256(manifest).hexdigest() == m["reported_manifest_sha256"], "D4 manifest")
    ref = (E / "r1_d4_message_20261221.json").read_bytes()
    check(sha256(ref).hexdigest() == entries["message.json"] and
          json.loads(ref)["counts"] == m["counts"], "D4 report")
    check(m["prior_integer_manifest_sha256"] ==
          read("d4_integer_laptop_20261221")["reported_manifest_sha256"], "D4 predecessor")
    if folder is not None:
        check((folder / "message.sha256").read_bytes() == manifest, "local D4 manifest")
        for k in names:
            check(sha256((folder / k).read_bytes()).hexdigest() == entries[k], k)


def ns(value):
    scaled = Decimal(str(value)) * MS
    check(scaled == int(scaled), "sub-nanosecond time")
    return int(scaled)


def bounds(pilot, timing):
    check(pilot["pilot_manifest_sha256"] == timing["pilot_manifest_sha256"], "pilot link")
    t = timing["timing"]
    markers = pilot["timeline_ns"]
    stop = markers["gnb_SIGINT_request"]
    first = markers["baseline"] + ns(t["first_source_after_marker_ms"])
    last = first + ns(t["source_span_ms"])
    ack = pilot["observations"]["cap"]["ack_ns"]
    check(first < ack < last < stop and last - stop == ns(t["last_source_relative_stop_ms"]),
          "source chronology")
    return first, last, ack, stop


def empty_tail(last, stop):
    # At exactly the left edge a packet belongs to its bin.
    return max(0, (stop - last - 1) // BIN)


def public_report():
    p, t = read("d3_pilot_20261219"), read("d3_timing_20261219")
    first, last, ack, stop = bounds(p, t)
    elapsed = stop-first
    duration = p["nominal_before_flow_s"]
    check(elapsed - duration * 1000 * MS == ns(t["timing"]["stop_minus_nominal_end_ms"]),
          "duration")
    check(last < stop-LEAD-2*BIN and t["timing"]["source_counts"] == [0, 0], "tail")
    check(p["windows"]["last_before_stop"]["band"] == "UNKNOWN" and
          p["decision"] == t["decision"] == "INCONCLUSIVE", "frozen outcome")
    return dict(scope="Timing arithmetic for one archived pilot. No new traffic or restart.",
                pilot_manifest_sha256=p["pilot_manifest_sha256"],
                first_source_to_stop_ms=elapsed/MS, cap_ack_to_stop_ms=(stop-ack)/MS,
                last_source_to_stop_ms=(stop-last)/MS, empty_tail_bins=empty_tail(last, stop),
                bin_ms=100, lead_ms=50, diagnostic_source_counts=[0, 0],
                planning_only=dict(original_nominal_seconds=duration,
                                   proposed_rehearsal_seconds=45, proposed_reserve_seconds=5,
                                   original_margin_ms=(duration*1000*MS-elapsed)/MS,
                                   hypothetical_margin_ms=(45000*MS-elapsed)/MS),
                original_band="UNKNOWN", original_decision="INCONCLUSIVE",
                scope_continuity=p["observations"]["scope"])


def counts(series, end):
    edges = [bisect_left(series, end+i*BIN) for i in (-2, -1, 0)]
    return [b-a for a, b in zip(edges, edges[1:])]


def demand(tx, cutoff):
    # A 1200-byte payload contributes 0.096 Mbit/s to a 100 ms bin.
    # Use only datagrams strictly before the cutoff.
    n = counts(tx, cutoff)
    return n, all(k*96 >= 30000 for k in n)


def assess(slots, tx, rx, end):
    start = end-2*BIN
    bins = [[n, p, x, y] for (n, p), x, y in zip(w.windows(slots, start),
             w.rates(tx, start), w.rates(rx, start), strict=True)]
    band = classify(bins) if tx[0] <= start and tx[-1] >= end else "UNKNOWN"
    return dict(band=band, bins=bins)


def sweep(slots, tx, rx, ack, stop):
    # Enumerate every pair of adjacent, stop-aligned bins fully after ACK+50 ms.
    n = (stop - ack - 50*MS) // BIN
    check(n >= 2, "short interval")
    stats = dict(windows=n-1, guard_pass=0, guard_pass_then_low=0,
                 guard_pass_then_other=0, guard_pass_then_unknown=0,
                 guard_block_then_low=0, empty_source_both=0, empty_but_ue_and_low_peaks=0)
    for i in range(n-2, -1, -1):
        end = stop-i*BIN
        _, ok = demand(tx, end-LEAD)
        observation = assess(slots, tx, rx, end)
        band = observation["band"]
        if ok:
            stats["guard_pass"] += 1
            suffix = {"UNKNOWN": "unknown", "LOW_BAND": "low"}.get(band, "other")
            stats["guard_pass_then_" + suffix] += 1
        elif band == "LOW_BAND":
            stats["guard_block_then_low"] += 1
        if counts(tx, end) == [0, 0]:
            stats["empty_source_both"] += 1
            if all(s >= 50 and abs(p-10) <= 1 and y > 0 for s, p, _, y in observation["bins"]):
                stats["empty_but_ue_and_low_peaks"] += 1
    return stats


def replay(run):
    p, t = read("d3_pilot_20261219"), read("d3_timing_20261219")
    first, last, ack, stop = bounds(p, t)
    check(sha256((run/"pilot.sha256").read_bytes()).hexdigest() == p["pilot_manifest_sha256"],
          "private pilot")
    events = json.loads((run/"events.json").read_bytes())
    check(events["stop_ns"] == stop and events["cap"] == p["observations"]["cap"], "events")
    path = run / "before"
    tx, flow = w.traffic(path/"source.tsv")
    rx, other = w.traffic(path/"ue.tsv")
    check(flow == other and flow[0] == "5210" and (tx[0], tx[-1]) == (first, last), "flow")
    slots = w.load_slots(path/"du.log")
    for name, end in (("baseline", first+4200*MS), ("after_ack", ack+250*MS),
                      ("last_before_stop", stop)):
        check(assess(slots, tx, rx, end) == p["windows"][name], name)
    check(counts(rx, stop) == t["timing"]["ue_counts"] and
          counts(tx, stop) == t["timing"]["source_counts"], "final counts")
    tail = 0
    while tail < (stop-first)//BIN and counts(tx, stop-tail*BIN)[1] == 0:
        tail += 1
    check(tail == empty_tail(last, stop), "empty tail")
    provisional, ok = demand(tx, stop-LEAD)
    check(not ok and provisional == [0, 0], "guard")
    return dict(fixed_windows_reproduced=3, empty_tail_bins=tail,
                diagnostic_source_counts=provisional, diagnostic="BLOCK",
                final_source_counts=counts(tx, stop), final_ue_counts=counts(rx, stop),
                final_band="UNKNOWN", overlapping_windows=sweep(slots, tx, rx, ack, stop))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path)
    parser.add_argument("--message", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    verify_message(args.message)
    print("D4 reconstructed manifest matched." if not args.message else
          "D4 local manifest and all four files matched.")
    result = public_report()
    check(result == json.loads(REF.read_bytes()), "public timing reference")
    print(json.dumps(result, indent=2))
    if args.pilot:
        result = replay(args.pilot)
        print(json.dumps(result, indent=2))
    if args.output:
        with args.output.open("x") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    print("Offline diagnostic only. No restart. D3 remains inconclusive.")
