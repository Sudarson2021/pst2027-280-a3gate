"""Read-only WP3 evidence review. No xApp execution, radio, or remote Docker access."""
import argparse
import ast
from collections import Counter
import csv
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d4_attribution as attr
import wp3_transport_review as transport
import wp3_service_roles as roles
import wp3_deployment_review as deploy
import r1_d2_services as services

wp, logs, check = attr.wp, attr.logs, attr.check
pairs, frames = wp.pairs, wp.pairs.frames
POSITION = 34
MARK = re.compile(r"wp3|a3gate|restricted[-_]?adapter", re.I)
CONTROL = "control_slice_level_prb_quota"


def previous(folder):
    """Verify only the three expected local files. Never print their contents."""
    doc = wp.read("wp3_deployment_20261227.json")
    listing = deploy.verified(folder/"review.sha256", doc["reported_review_manifest_sha256"])
    names = ("private.json", "roles.json", "summary.txt")
    check(len(listing.splitlines()) == 3, "Review length")
    data = {n: deploy.verified(folder/n, deploy.entry(listing, n)) for n in names}
    check(data["summary.txt"].decode().splitlines()[:2] == [doc["commit"], doc["utc"]],
          "Review source")
    current = json.loads(data["private.json"])
    sample = json.loads(data["roles.json"])
    check(current["script_sha256"] == deploy.digest((HERE/"wp3_deployment_review.py").read_bytes()),
          "Deployment reviewer changed")
    check([r.get("writer") for r in current["archive"]] == ["WP2_DIRECT"]*2 and
          all(sample[k] == "UNVERIFIED" for k in
              ("writer_identity", "restricted_adapter", "exclusive_writer", "credential_isolation")),
          "Prior review scope")
    return "MATCHED"


def classify_names(names):
    # comm is the short executable name only. A Python interpreter does not identify a script.
    return dict(named_adapter=sum(bool(MARK.search(n)) for n in names),
                generic_python=sum(bool(re.fullmatch(r"python[0-9.]*", n)) for n in names))


QUERY_ERRORS = (OSError, ValueError, subprocess.SubprocessError)


def executable_names(output):
    """Validate the PID column required by Docker top, then discard IDs."""
    lines = output.splitlines()
    if len(lines) < 2 or lines[0].split() not in (["PID", "COMMAND"], ["PID", "COMM"], ["PID", "CMD"]):
        raise ValueError("Unexpected top header or empty sample")
    seen, names = set(), []
    for line in lines[1:]:
        pid, name = line.strip().split(maxsplit=1)
        if not re.fullmatch("[1-9][0-9]{0,9}", pid) or pid in seen:
            raise ValueError("Invalid process row")
        seen.add(pid)
        names.append(name)
    return names


def legacy_format(cid):
    """Diagnostic only. Compare the earlier query without exposing daemon output."""
    try:
        lines = roles.query("top", cid, "-eo", "comm").splitlines()
    except subprocess.CalledProcessError as exc:
        if "pid field" in str(exc.stderr).lower():
            return "PID_REQUIRED"
        return "QUERY_FAILED"
    except QUERY_ERRORS:
        return "QUERY_FAILED"
    if len(lines) < 2 or lines[0].strip() not in ("COMMAND", "COMM", "CMD"):
        return "UNEXPECTED_OUTPUT"
    return "ACCEPTED"


def runtime(compare=False):
    snapshot = services.snapshot()
    candidates = [s for s in snapshot["services"] if MARK.search(s["service"])]
    report = dict(project=snapshot["status"], runner="UNAVAILABLE", authority="UNVERIFIED",
                  process_sample="NOT_SAMPLED", revision_label="NOT_SAMPLED")
    if snapshot["status"] == "OBSERVED":
        runners = [s for s in snapshot["services"] if s["service"] == roles.ROLES["runner"][1]]
        report.update(candidate_service_instances=sum(s["count"] for s in candidates),
                      candidate_running=sum(s["count"] for s in candidates if s["state"] == "running"),
                      runner_service_instances=sum(s["count"] for s in runners),
                      runner_service_running=sum(s["count"] for s in runners if s["state"] == "running"))
    private = {"candidate_services": candidates}
    try:
        before = roles.inspect("runner")
    except QUERY_ERRORS:
        report["inspection"] = "QUERY_FAILED"
        return report, private
    if before is None:
        report["inspection"] = "RUNNING_ROLE_UNCONFIRMED"
        return report, private

    # Hold results until the same container, start and restart count are confirmed.
    sample = {}
    if compare:
        sample["previous_top_format"] = legacy_format(before[0])
    try:
        output = roles.query("top", before[0], "-eo", "pid,comm")
    except QUERY_ERRORS:
        sample["process_sample"] = "QUERY_FAILED"
    else:
        try:
            names = executable_names(output)
            sample.update(process_sample="OBSERVED", **classify_names(names))
        except ValueError:
            sample["process_sample"] = "UNEXPECTED_OUTPUT"
    try:
        rev = roles.query("inspect", "--format",
                          '{{index .Config.Labels "org.opencontainers.image.revision"}}', before[0])
    except QUERY_ERRORS:
        sample["revision_label"] = "QUERY_FAILED"
    else:
        if re.fullmatch("[0-9a-f]{7,64}", rev):
            sample["revision_label"] = "HEX_REFERENCE"
        else:
            sample["revision_label"] = "ABSENT" if rev in ("", "<no value>") else "OTHER"
    try:
        after = roles.inspect("runner")
    except QUERY_ERRORS:
        report["inspection"] = "RECHECK_FAILED"
        return report, private
    if after != before:
        report.update(runner="CHANGED_DURING_SAMPLE", inspection="RECHECK_MISMATCH")
        return report, private
    if sample["revision_label"] == "HEX_REFERENCE":
        private["runner_image_revision"] = rev
    report.update(runner="OBSERVED", inspection="STABLE", **sample,
                  runner_image_revision_present="runner_image_revision" in private)
    return report, private


def source_inventory(folder):
    """Only the lab's Python xApp entry files. No recursion or source execution."""
    if not folder.is_dir() or folder.is_symlink():
        return {"status": "UNAVAILABLE"}, []
    counts = Counter()
    items = []
    for p in sorted(folder.glob("*.py")):
        counts["entries"] += 1
        try:
            if p.is_symlink() or not p.is_file() or p.stat().st_size > 2**20:
                counts["skipped"] += 1
                continue
            data = p.read_bytes()
            tree = ast.parse(data)
        except (SyntaxError, ValueError, OSError, RecursionError):
            counts["skipped"] += 1
            continue
        calls = [n.lineno for n in ast.walk(tree) if isinstance(n,ast.Call)
                 and isinstance(n.func,ast.Attribute) and n.func.attr == CONTROL]
        marker = bool(MARK.search(p.stem))
        counts["quota_call_files"] += bool(calls)
        counts["adapter_names"] += marker
        if marker or calls:
            digest = sha256(data).hexdigest()
            counts["archived_writer_matches"] += digest == deploy.WRITER
            items.append(dict(file=p.name, digest=digest, quota_call_lines=calls, named_adapter=marker))
    return dict(status="PARTIAL" if counts["skipped"] else "CHECKED",
                **{k:counts[k] for k in ("entries","skipped","quota_call_files",
                                         "adapter_names","archived_writer_matches")}), items


def public():
    data, groups = attr.inputs()
    transport.verify()
    rows = transport.scope.receipt()
    report = []
    for run, offset in ((1,2),(2,10)):
        label = f"run{run}"
        field = groups[label][POSITION-1]
        row, = [r for r in rows if r[:2] == (label,POSITION)]
        values = data[POSITION-1][offset:offset+8]
        check(field == [POSITION,100,0,100,0] and row[2:5] == (POSITION,0,3), "Decoded command")
        verdict, _ = pairs.verdict(100, values)
        report.append(dict(run=run, position=POSITION, maximum_pct=100,
                           recorded_request_ack_ids=list(row[2:5]), slots=values[::4],
                           peaks=values[1::4], ue_datagrams=values[3::4], effect=verdict))
    return report, data, groups


def timing(record, stamp, value):
    req, ack, end = (int(record[k]) for k in ("request_ns","ack_ns","observation_end_ns"))
    a, b = (int(record[k]) for k in ("request_frame","response_frame"))
    check(record["transport"] == "ACK" and int(record["attempt_id"]) == POSITION
          and int(record["maximum_pct"]) == value == 100 and int(record["prior_pct"]) == 20
          and 0 < a < b and stamp <= req <= ack and end == ack + 250_000_000
          and end-req <= 1_000_000_000, "Transaction order")
    return dict(request_frame=a, ack_frame=b, writer_to_request_us=(req-stamp)/1000,
                request_to_ack_us=(ack-req)/1000, observation_end_after_ack_ms=250)


def trace(base, run, table, groups):
    name, record, collector = deploy.RUNS[run-1]
    key, root = f"run{run}", base/name
    doc = wp.read(record)
    ref = wp.read(deploy.RUNS[1][1])
    check(deploy.archive(root, doc["manifest_sha256"], collector)["writer"]=="WP2_DIRECT", "Writer")
    script = deploy.verified(root/"collect.sh",collector)
    logged, bounds = logs.holdout(root,doc,collector,groups[key])
    focus = [r[0] for r in groups[key] if r[3]==100]
    expected = wp.read("r1_writer_values_20261222.json")["report"]["groups"][key]
    check(logs.compare(groups[key],focus,logged,bounds) == expected, "Writer history")
    # Replay the frozen scorer from the repository, in its own temporary directory.
    # The pinned archive contains data only. No archived program is launched.
    with redirect_stdout(StringIO()):
        bins = pairs.replay(root, doc, ref, key, groups[key])
    offset = 2 if run == 1 else 10
    check(bins == [row[offset:offset+8] for row in table], "Scored bins")
    cap = root/"capture"
    row = pairs.wp.rows(cap/"results.csv")[POSITION-1]
    result = timing(row,*logged[POSITION-1])
    control = pairs.w.g1.read_rows(cap/"e2-control-endpoints.tsv", "\t")
    status, req, ack = pairs.w.join(control,POSITION)
    check(status=="ACK", "Join")
    for item, name, stamp in ((req,"request_frame","request_ns"),(ack,"response_frame","ack_ns")):
        check(int(item["frame.number"]) == int(row[name]) and
              pairs.w.g1.packet_time(item) == int(row[stamp]), "Event mismatch")
    # Recheck the saved request bytes against the fixed header and quota references.
    # The request/ACK IDs above come from the authenticated E2 table, not a byte search.
    a, b = result["request_frame"], result["ack_frame"]
    review = deploy.verified(root/"review.sha256", doc["manifest_sha256"]["review"])
    listing = deploy.verified(cap/"capture.sha256", deploy.entry(review,"capture/capture.sha256"))
    with (cap/"e2.pcap").open("rb") as stream:
        h = sha256()
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
    check(h.hexdigest() == deploy.entry(listing, "e2.pcap"), "Capture mismatch")
    packets = frames.selected(cap/"e2.pcap", {a:int(row["request_ns"]), b:int(row["ack_ns"])})
    check(frames.classify(packets[a],packets[b],100,frames.references()) == "BOTH_MATCH",
          "Control reference mismatch")
    result.update(effect=row["verdict"], reference_bytes="MATCHED", writer="WP2_DIRECT",
                  collector_mentions_runner=b"python_xapp_runner" in script,
                  collector_mentions_writer=b"writer.py" in script, scored_bins=100,
                  reservation_link="UNESTABLISHED", approval_link="UNESTABLISHED")
    return result


def attempt(function, *args):
    try:
        return function(*args)
    except (OSError, ValueError, KeyError, TypeError, IndexError, csv.Error, ArithmeticError, subprocess.SubprocessError) as e:
        return {"incomplete":type(e).__name__}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",type=Path)
    p.add_argument("--previous",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--runner-only", action="store_true",
                   help="Compare local process query formats and print only categories and counts")
    args=p.parse_args()
    if args.runner_only:
        if args.lab or args.previous or args.output:
            p.error("--runner-only cannot be combined with archive options")
        print("Runner indicators:", json.dumps(runtime(compare=True)[0], sort_keys=True))
        print("Deployment and dispatch authority remain unverified. No E2 request sent.")
        return
    check(bool(args.lab)==bool(args.previous)==bool(args.output),"Supply all three lab options together")
    report, data, groups = public()
    print("Published reconstruction only. IDs are requestor, instance, function.")
    for line in report:
        print(json.dumps(line))
    if args.lab:
        state, local = runtime()
        summary, files = source_inventory(args.lab/"platform/oran-sc-ric/xApps/python")
        prior = attempt(previous,args.previous)
        print("Original deployment manifest and three files:",prior)
        print("Project and runner indicators:",json.dumps(state))
        print("Local Python xApp source indicators:",json.dumps(summary))
        traces=[]
        for run in (1,2):
            result=attempt(trace,args.lab/"evidence",run,data,groups)
            traces.append(result)
            print("Archived run",run,"position",POSITION,json.dumps(result))
        with args.output.open("x") as stream:
            json.dump(dict(runtime=state, private_indicators=local, xapp_files=files,
                           archive=traces, previous=prior, reference=report),stream,indent=2)
        if prior != "MATCHED" or any("incomplete" in t for t in traces):
            print("INCOMPLETE archive review. Keep the original files.")
    print("Names and source matches are leads only. No proof of installation or authorised dispatch.")
    print("Historical approval and reservation links UNESTABLISHED. No E2 request sent.")


if __name__=="__main__":
    main()
