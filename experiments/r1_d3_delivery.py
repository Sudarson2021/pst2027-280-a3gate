"""Offline only. Compare the two fixed receive bins with the entire pre-stop flow."""
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
from statistics import median
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d3_scope as scope

require = scope.require
MS = 1_000_000
NS = 1000 * MS
PREFIX = 32
FORMATS = {bytes.fromhex(key): value for key, value in (
    ("d4c3b2a1", ("<", 1000)), ("a1b2c3d4", (">", 1000)),
    ("4d3cb2a1", ("<", 1)), ("a1b23c4d", (">", 1)))}


def packets(f):
    """Classic raw-IP tcpdump with a 96-byte snapshot. Ignore small setup datagrams."""
    header = f.read(24)
    require(len(header) == 24 and header[:4] in FORMATS, "Unknown capture format")
    order, scale = FORMATS[header[:4]]
    snap, link = struct.unpack_from(order+"II", header, 16)
    require(link in (101, 228) and snap == 96, "Expected the pilot RAW IP captures")
    while record := f.read(16):
        require(len(record) == 16, "Short record header")
        sec, sub, size, wire = struct.unpack(order+"IIII", record)
        require(20 <= size <= min(snap, wire) and sub*scale < NS, "Invalid record")
        data = f.read(size)
        require(len(data) == size and data[0] >> 4 == 4 and data[9] == 17, "Expected IPv4 UDP")
        off = (data[0] & 15)*4
        require(20 <= off <= size-8 and not int.from_bytes(data[6:8], "big") & 0x3fff,
                "Truncated header or fragmented packet")
        src, dst, length = struct.unpack_from("!HHH", data, off)
        if length != 1208:
            continue
        require(src == 5210 and off+8+PREFIX <= size and wire >= off+length, "Unexpected flow or truncation")
        yield sec*NS + sub*scale, (data[12:20], src, dst, data[off+8:off+8+PREFIX])


def read_stream(folder, kind):
    with (folder/(kind+".pcap")).open("rb") as f:
        records = list(packets(f))
    with (folder/(kind+".tsv")).open(newline="") as f:
        expected = [(int(Decimal(r["frame.time_epoch"])*NS), int(r["udp.srcport"]),
                     int(r["udp.dstport"]), int(r["udp.length"]))
                    for r in csv.DictReader(f, delimiter="\t")]
    require(records and [(t, k[1], k[2], 1208) for t, k in records] == expected,
            "Raw records disagree with archived "+kind+" timestamps or flow")
    return records


def compare(tx, rx, stop):
    require(tx and rx, "Empty input")
    tx_count = Counter(key for _, key in tx)
    rx_count = Counter(key for _, key in rx)
    sent = {key: t for t, key in tx}
    result = []
    for start in (-200, -100):
        left = stop+start*MS
        delay = []
        counts = dict(unique=0, absent=0, ambiguous=0, reversed_time=0)
        for t, key in rx:
            if not left <= t < left+100*MS:
                continue
            if tx_count[key] == 0:
                counts["absent"] += 1
            elif tx_count[key] != 1 or rx_count[key] != 1:
                counts["ambiguous"] += 1
            elif sent[key] > t:
                counts["reversed_time"] += 1
            else:
                counts["unique"] += 1
                delay.append(t-sent[key])
        stats = [v/MS for v in (min(delay), median(delay), max(delay))] if delay else None
        result.append(dict(start_ms=start, received=sum(counts.values()), **counts,
                           capture_gap_min_median_max_ms=stats))
    return result


def epochs(events):
    old, new = events["old_pair"], events["new_pair"]
    for pair in (old, new):
        require(len(pair) == 2 and all(len(p) == 2 and all(str(v).isdecimal() for v in p)
                                      for p in pair), "Invalid process record")
    return {name+"_process_changed": old[i] != new[i] for i, name in enumerate(("gnb", "ue"))}


def main(run, audit, out):
    evidence = HERE.parent/"evidence"
    ref = json.loads((evidence/"r1_d3_timing_20261219.json").read_text())
    pilot = json.loads((evidence/ref["pilot_summary"]).read_text())
    scope.manifest(run, "pilot.sha256", ref["pilot_manifest_sha256"])
    scope.manifest(audit, "audit.sha256", ref["audit_manifest_sha256"])
    require((audit/"commit.txt").read_text().strip() == ref["audit_commit"], "Timing commit")
    timing = json.loads((audit/"timing.json").read_text())
    for key, value in ref["timing"].items():
        require(abs(timing[key]-value) < 1e-8 if isinstance(value, float) else timing[key] == value,
                "Timing report differs at "+key)
    events = json.loads((run/"events.json").read_text())
    stop = events["stop_ns"]
    require(stop == pilot["timeline_ns"]["gnb_SIGINT_request"] and
            timing["pilot_manifest_sha256"] == ref["pilot_manifest_sha256"], "Pilot linkage")
    for key, row in pilot["windows"].items():
        require(timing["windows"][key] == events[key] and all(events[key][k] == v for k,v in row.items()),
                "Window mismatch "+key)
    old, new = run.parent/"r1-radio-qs3fFo/setup.pcap", run/"setup.pcap"
    require(scope.digest(old) == pilot["old_setup_sha256"] and
            scope.digest(new) == pilot["new_setup_snapshot_sha256"], "Setup digest")
    a, b = map(scope.restart.inspect_setup, (old, new))
    context = dict(**epochs(events), **scope.compare_setup(a, b))
    require(scope.restart.time_ns(a[1]) < events["cap"]["request_ns"] < stop
            < scope.restart.time_ns(b[0]) < scope.restart.time_ns(b[1])
            < pilot["timeline_ns"]["reattached"] < events["post_before_write"]["start_ns"]
            < events["restore"]["request_ns"], "Chronology")
    print("=== D3 DELIVERY AND CONTEXT ===")
    print("Archived process and E2 comparison", context)
    tx, rx = (read_stream(run/"before", name) for name in ("source", "ue"))
    require(len({key[:3] for _,key in tx+rx}) == 1, "Multiple flows")
    for series, key in ((tx, "last_source_relative_stop_ms"), (rx, "last_ue_relative_stop_ms")):
        require(max(t for t,_ in series)-stop == round(timing[key]*MS), "Capture end differs")
    require(max(t for t,_ in tx) < stop-200*MS, "Unexpected traffic in scored interval")
    rows = compare(tx, rx, stop)
    require([r["received"] for r in rows] == timing["ue_counts"], "UE bin counts")
    print("Fixed receive bins relative to stop. Capture gaps in ms are min, median and max.")
    for row in rows:
        print(row)
    print("Unique earlier source matches", sum(r["unique"] for r in rows), "of", sum(timing["ue_counts"]))
    print("Packet prefixes only. No queue location or policy continuity inferred. D3 INCONCLUSIVE.")
    report = dict(context=context, bins=rows, prefix_bytes=PREFIX, decision="INCONCLUSIVE",
                  timing_manifest_sha256=ref["audit_manifest_sha256"])
    with (out/"delivery.json").open("x") as f:
        print(json.dumps(report, indent=2), file=f)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
