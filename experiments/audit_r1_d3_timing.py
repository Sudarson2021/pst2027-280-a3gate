"""Reproduce one archived pilot without touching its files or the live radio."""
from bisect import bisect_left
import hashlib
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d3_measure as m
from r1_recovery_checks import accepted, require

MS = m.MS
REFERENCE = HERE.parent / "evidence/r1_d3_pilot_20261219.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timeline(lines, ref, events):
    rows = [line.split() for line in lines]
    require([r[2] for r in rows] == list(ref), "Missing or reordered marker")
    for i, (wall, mono, label) in enumerate(rows):
        require(int(wall) == ref[label], "Marker mismatch " + label)
        if i:
            require(int(rows[i-1][0]) < int(wall) and int(rows[i-1][1]) < int(mono),
                    "Non-increasing timeline")
    require(events["stop_ns"] == ref["gnb_SIGINT_request"], "Stop marker mismatch")
    for key in ("cap", "restore"):
        require(events[key+"_span"] == [ref["send_"+key], ref["finished_"+key]],
                "Invocation differs " + key)


def counts(stream, stop):
    require(len(stream) > 0 and all(a <= b for a, b in zip(stream, stream[1:])),
            "Empty or unordered packet series")
    edges = [bisect_left(stream, stop+i*MS) for i in (-200, -100, 0)]
    return [edges[1]-edges[0], edges[2]-edges[1]]


def diagnose(tx, rx, marker, stop, duration_s):
    source, ue = counts(tx, stop), counts(rx, stop)
    require(marker <= tx[0] < stop-200*MS, "Pre-stop flow start out of range")
    if tx[-1] < stop-200*MS:
        finding = "LAST_CAPTURED_SOURCE_BEFORE_WINDOW"
    elif not sum(source):
        finding = "SOURCE_GAP_WITH_LATER_PACKET"
    else:
        finding = "SOURCE_PACKET_IN_WINDOW"
    return dict(finding=finding, source_counts=source, ue_counts=ue,
                baseline_marker_to_stop_ms=(stop-marker)/MS,
                first_source_after_marker_ms=(tx[0]-marker)/MS,
                source_span_ms=(tx[-1]-tx[0])/MS,
                last_source_relative_stop_ms=(tx[-1]-stop)/MS,
                last_ue_relative_stop_ms=(rx[-1]-stop)/MS,
                stop_minus_nominal_end_ms=(stop-tx[0])/MS-duration_s*1000)


def flow(folder, scratch, reader, port):
    streams = []
    for name in ("source", "ue"):
        dest = scratch / (name+".tsv")
        m.decode(folder/(name+".pcap"), dest, udp=True)
        stream, key = reader.traffic(dest)
        saved, previous_key = reader.traffic(folder/(name+".tsv"))
        require(key == previous_key and list(stream) == list(saved), "UDP replay differs")
        require(key[0] == str(port) and (not streams or key == streams[0][1]),
                "Wrong UDP flow")
        streams.append((stream, key))
    return reader.load_slots(folder/"du.log"), streams[0][0], streams[1][0]


def controls(run, scratch, pub, events):
    old = run.parent / "r1-radio-qs3fFo/setup.pcap"
    new = run / "setup.pcap"
    require(digest(old) == pub["old_setup_sha256"] and
            digest(new) == pub["new_setup_snapshot_sha256"], "Setup capture differs")
    first, second = map(m.e2.inspect_setup, (old, new))
    require([int(r["frame.number"]) for r in second] == events["setup_frames"]
            and accepted((run/"response.txt").read_text()), "Check new setup")
    rows = m.controls(m.decode(run/"e2.pcap", scratch/"e2.tsv"))
    require(len(rows) == 4, "Control count differs")
    for key, pair, setup in (("cap", rows[:2], first), ("restore", rows[2:], second)):
        require(m.join(pair, setup, *events[key+"_span"]) == events[key], "E2 mismatch "+key)
    require(events["cap"]["ack_ns"] < events["stop_ns"] < m.e2.time_ns(second[0])
            < m.e2.time_ns(second[1]) < events["post_before_write"]["start_ns"]
            < events["post_end_ns"] < events["restore"]["request_ns"], "Invalid chronology")


def audit(run, out):
    pub = json.loads(REFERENCE.read_text())
    require(digest(run/"pilot.sha256") == pub["pilot_manifest_sha256"] and
            (run/"commit.txt").read_text().strip() == pub["commit"], "Unexpected pilot")
    events = json.loads((run/"events.json").read_text())
    markers = pub["timeline_ns"]
    timeline((run/"timeline.txt").read_text().splitlines(), markers, events)
    require(events["final_capture_checked"] is True and
            all(events[k] == v for k, v in pub["observations"].items()), "Reported event differs")
    stop = events["stop_ns"]
    # The wrapper verifies both archived reader hashes before this import.
    sys.path.insert(0, str(run/"readers"))
    import wp2 as reader
    before = run/"before"
    tx, rx = [reader.traffic(before/(k+".tsv"))[0] for k in ("source", "ue")]
    result = diagnose(tx, rx, markers["baseline"], stop, pub["nominal_before_flow_s"])
    result["client_server_exit_codes"] = json.loads((before/"status.txt").read_text())
    print("=== D3 SOURCE TIMING ===")
    for key, value in result.items():
        print(key, value)
    print("Counts use [-200,-100) and [-100,0) ms relative to the stop request.")
    print("A last captured packet alone does not establish why traffic ceased.")
    windows = {}
    with tempfile.TemporaryDirectory(dir=out) as folder:
        scratch = Path(folder)
        controls(run, scratch, pub, events)
        print("Both E2 control joins and the new setup matched.")
        for name, port in (("before", 5210), ("post", 5211), ("restored", 5212)):
            data = flow(run/name, scratch, reader, port)
            start = data[1][0]+4000*MS
            if name == "before":
                anchors = {"baseline": start, "after_ack": events["cap"]["ack_ns"]+50*MS,
                           "last_before_stop": stop-200*MS}
            elif name == "post":
                require(data[1][-1] == events["post_end_ns"], "Post flow end differs")
                anchors = {"post_before_write": start}
            else:
                anchors = {"after_restore": events["restore"]["ack_ns"]+50*MS}
            for key, anchor in anchors.items():
                window = m.measure(reader, data, anchor, key)
                require(window == events[key] and
                        {k: window[k] for k in ("band", "bins")} == pub["windows"][key],
                        "Observation differs "+key)
                windows[key] = window
    for i, row in enumerate(windows["last_before_stop"]["bins"]):
        for field, col in (("source_counts", 2), ("ue_counts", 3)):
            require(abs(result[field][i]*0.096-row[col]) < 1e-8, "Packet count mismatch")
    result.update(windows=windows, pilot_manifest_sha256=pub["pilot_manifest_sha256"],
                  decision=pub["decision"], scope=events["scope"], interruption=events["interruption"])
    with (out/"timing.json").open("x") as f:
        print(json.dumps(result, indent=2), file=f)
    print("Six UDP captures and all five fixed windows matched. D3 remains inconclusive.")


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
