"""Read previously recorded writer lines and join them to archived control records."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wp2_pair_review as wp
from wp3_deployment_review import RUNS, WRITER, entry, verified

check = wp.check
PIN = "1adb6ad4fd94d421d3ac5fb64f38e9357b767c60291df4bbc8018aea6463ba78"
PILOT_WRITER = "04b6cee656853c7b80cdd128d631a642e3241ffd48ecb9c344f4668428e5771b"
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
STAMP = r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{6})?\+00:00)"


def receipt(folder=None):
    record = wp.read("r1_january_laptop_20261222.json")
    names = ("environment.txt", "tests.txt", "review.json", "summary.txt")
    hashes = record["reconstructed_entries"]
    listing = "".join(f"{hashes[n]}  {n}\n" for n in names).encode()
    check(sha256(listing).hexdigest() == record["reported_manifest_sha256"] == PIN,
          "January manifest")
    header = f"{record['commit']}\n{record['utc']}\nPython {record['python']} cryptography {record['cryptography']}\n"
    check(sha256(header.encode()).hexdigest() == hashes["environment.txt"], "January environment")
    report = verified(wp.E/"r1_january_review_20261222.json", hashes["review.json"])
    check(record["reference_byte_match"] is True and record["new_radio_trials"] == 0
          and record["G2"] == json.loads(report)["G2"] == "OPEN", "January scope")
    if folder is not None:
        check(verified(folder/"january.sha256", PIN) == listing, "January file list")
        for name in names:
            verified(folder/name, hashes[name])
    return json.loads(report)["message_review"]["positions_with_two_matches"]


def parse(raw, pilot=False):
    pattern = STAMP + (r" maximum_pct (-?\d+)" if pilot else r" attempt=(\d+) maximum_pct=(-?\d+)")
    rows = []
    for line in raw.decode(errors="replace").splitlines():
        if "maximum_pct" not in line and "attempt=" not in line:
            continue
        match = re.fullmatch(pattern, line.strip(), re.ASCII)
        check(match is not None, "Malformed or unexpected writer record")
        delta = datetime.fromisoformat(match[1]) - EPOCH
        ns = ((delta.days*86400 + delta.seconds)*1000000 + delta.microseconds)*1000
        if not pilot:
            check(match[2] == str(len(rows)+1), "Missing, duplicate or reordered attempt")
        rows.append((ns, int(match[2 if pilot else 3])))
    check(len(rows) == (1 if pilot else 50), "Incomplete or extra writer records")
    return rows


def holdout(root, record, collector, group):
    pins = record["manifest_sha256"]
    review = verified(root/"review.sha256", pins["review"])
    check(entry(review, "freeze.sha256") == pins["freeze"], "Freeze link")
    freeze = verified(root/"freeze.sha256", pins["freeze"])
    check(entry(freeze, "writer.py") == WRITER and entry(freeze, "collect.sh") == collector,
          "Unrecognised direct writer or collector")
    verified(root/"writer.py", WRITER)
    verified(root/"collect.sh", collector)
    capture = verified(root/"capture/capture.sha256", entry(review, "capture/capture.sha256"))
    logged = parse(verified(root/"capture/xapp.log", entry(capture, "xapp.log")))
    schedule = verified(root/"schedule.csv", entry(freeze, "schedule.csv"))
    results = verified(root/"capture/results.csv", entry(review, "capture/results.csv"))
    planned, scored = [list(csv.DictReader(StringIO(x.decode()))) for x in (schedule, results)]
    bounds = []
    for (i, q, *_), a, b in zip(group, planned, scored, strict=True):
        for row in (a, b):
            check((int(row["attempt_id"]), int(row["maximum_pct"])) == (i, q), "Schedule link")
        check(b["transport"] == "ACK", "Response")
        bounds.append((int(b["request_ns"]), int(b["ack_ns"])))
    return logged, bounds


def pilot(root, ref):
    verified(HERE/"r1_d3_writer.py", PILOT_WRITER)
    listing = verified(root/"pilot.sha256", ref["pilot_manifest_sha256"])
    events = json.loads(verified(root/"events.json", entry(listing, "events.json")))
    check(events["final_capture_checked"] is True, "Incomplete pilot")
    logged, bounds = [], []
    for name in ("cap", "restore"):
        data = verified(root/(name+".log"), entry(listing, name+".log"))
        (stamp, value), = parse(data, pilot=True)
        obs = events[name]
        req, ack = obs["request_ns"], obs["ack_ns"]
        start, end = events[name+"_span"]
        timeline = ref["timeline_ns"]
        check(obs == ref["observations"][name] and
              [start, end] == [timeline["send_"+name], timeline["finished_"+name]]
              and start <= req <= ack <= end, "Pilot transaction")
        # Keep an out-of-span timestamp as an explicit timing exception.
        logged.append((stamp, value, start <= stamp <= end))
        bounds.append((req, ack))
    return logged, bounds


def compare(group, focus, logged, bounds):
    check(focus == [row[0] for row in group if row[3] == 100], "Restoration positions")
    diffs, timing, gaps, focused = [], [], [], []
    previous_ack = None
    for pos, (row, line, times) in enumerate(zip(group, logged, bounds, strict=True), 1):
        q = row[3]
        check(row == [pos, q, 0, q, 0], "Decoded field or position")
        stamp, value = line[:2]
        req, ack = times
        check(req <= ack and (previous_ack is None or previous_ack < req), "Transaction order")
        if value != q:
            diffs.append(pos)
        if pos in focus:
            focused.append(value)
        if stamp > req or (previous_ack is not None and stamp <= previous_ack) or (len(line)>2 and not line[2]):
            timing.append(pos)
        gaps.append(req-stamp)
        previous_ack = ack
    return dict(records=len(group), value_matches=len(group)-len(diffs), value_exceptions=diffs,
                scheduled_100=len(focus), logged_100_at_these=focused.count(100),
                logged_101_at_these=focused.count(101), timing_exceptions=timing,
                request_minus_writer_ns_min_max=[min(gaps), max(gaps)])


def review(base):
    focus = receipt(base/"r1-january-BZaJSh")
    groups = wp.pairs.receipt(wp.read("r1_control_fields_20261221.json"), base/"r1-control-fields-FKlro3")
    results = {}
    for index, (folder, record, collector) in enumerate(RUNS, 1):
        key = f"run{index}"
        values = holdout(base/folder, wp.read(record), collector, groups[key])
        results[key] = compare(groups[key], focus[key], *values)
    values = pilot(base/"r1-d3-live-uC9ZvD", wp.read("r1_d3_pilot_20261219.json"))
    results["pilot"] = compare(groups["pilot"], focus["pilot"], *values)
    flagged = any(r["value_exceptions"] or r["timing_exceptions"] for r in results.values())
    return dict(groups=results, status="REVIEW_REQUIRED" if flagged else "CONSISTENT",
                scope="Writer log versus recorded control. No proof of upstream approval, authority or radio effect.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    check(bool(args.lab) == bool(args.output), "Provide both lab and new output path or neither")
    if args.lab:
        result = review(args.lab)
        with args.output.open("x") as stream:
            print(json.dumps(result, indent=2), file=stream)
        print("January receipt and four files matched. Named field receipt matched.")
        for name, stats in result["groups"].items():
            print(name, json.dumps(stats, sort_keys=True))
        print(result["status"], result["scope"])
    else:
        focus = receipt()
        _, groups = wp.public(wp.read("wp2_paired_20261222.json"))
        check(focus == {key: [r[0] for r in group if r[3] == 100] for key, group in groups.items()},
              "January quota positions")
        print("January receipt reconstructed. 21 scheduled restorations. No private writer logs read.")
