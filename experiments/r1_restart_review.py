"""Read archived WP2 restart context. No control, service changes or packet capture."""
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_wp2 as saved

check = saved.require


def verify_coverage(path):
    ref = json.loads((saved.EVIDENCE/"wp2_coverage_20261219.json").read_text())
    check(sha256((path/"coverage.sha256").read_bytes()).hexdigest() ==
          ref["coverage_manifest_sha256"], "Unexpected coverage manifest")
    subprocess.run(["sha256sum", "-c", "coverage.sha256"], cwd=path, check=True)
    check((path/"commit.txt").read_text().strip() == ref["source_commit"], "Coverage revision")
    original = json.loads((saved.EVIDENCE/"wp3_bindings_20261218.json").read_text())
    fresh = json.loads((path/"bindings.json").read_text())
    check(original == fresh, "Synthetic regression or environment differs")
    rows = saved.rows(path/"commands.csv")
    check(len(rows)==100, "Expected 100 coverage rows")
    joint = 0
    for index, row in enumerate(rows):
        key, attempt = "run"+str(index//50+1), index%50+1
        check(row["run"]==key and int(row["attempt"])==attempt, "Command order")
        refrows = {x["attempt"]:x for x in ref[key]["reported_rows"]}
        if attempt in refrows:
            record = refrows[attempt]
            for field in ("sparse_bins","affected_windows","target_pct","min_slots"):
                check(int(row[field])==record[field], "Coverage differs at " + field)
            check(json.loads(row["spans_ms"])==record["spans_ms"] and
                  row["frozen"]==record["frozen"], "Spans or primary label differ")
        else:
            check(int(row["sparse_bins"])==int(row["affected_windows"])==0
                  and row["frozen"]=="VERIFIED", "Unexpected affected command")
        joint += row["frozen"]=="VERIFIED" and int(row["affected_windows"])==0
    check(joint==ref["paired_counts"]["verified_all_match"], "Joint count")
    print(f"Coverage matched, {joint}/100 initially verified with all later windows matched.")
    print("A1–A3 synthetic regression and runtime matched the reference.")


def inspect_setup(pcap):
    """The older setup capture has no prospective digest. Record its digest at review."""
    print("Recovery setup SHA-256 at review", sha256(pcap.read_bytes()).hexdigest())
    fields = ["frame.number","frame.time_epoch","ip.src","sctp.srcport","ip.dst",
              "sctp.dstport","sctp.verification_tag","_ws.col.Info"]
    command = ["tshark","-n","-2","-r",str(pcap),"-Y","e2ap","-T","fields"]
    for field in fields:
        command.extend(["-e",field])
    output = subprocess.check_output(command, text=True, timeout=30)
    rows = list(csv.DictReader(output.splitlines(), delimiter="\t", fieldnames=fields))
    check(not any("e2setupfailure" in r[fields[-1]].lower() for r in rows), "Setup failure")
    pair = []
    for message in ("e2setuprequest","e2setupresponse"):
        found = [r for r in rows if message in r[fields[-1]].lower()]
        check(len(found)==1, "Ambiguous or missing " + message)
        pair.append(found[0])
    return pair


def endpoint(row):
    values = tuple(row[k] for k in ("ip.src","sctp.srcport","ip.dst","sctp.dstport","sctp.verification_tag"))
    check(all(values), "Incomplete SCTP evidence")
    return values


def time_ns(row):
    return int(Decimal(row["frame.time_epoch"])*1_000_000_000)


def control(root, row):
    frames = root/"capture/e2-control-endpoints.tsv"
    with frames.open(newline="") as f:
        by_number = {r["frame.number"]:r for r in csv.DictReader(f,delimiter="\t")}
    pair = []
    for field, event, stamp in (("request_frame","RICcontrolRequest","request_ns"),
                                ("response_frame","RICcontrolAcknowledge","ack_ns")):
        r = by_number[row[field]]
        check(event in r["_ws.col.info"] and time_ns(r)==int(row[stamp])
              and r["e2ap.ricRequestorID"]==row["attempt_id"] and r["e2ap.RANfunctionID"]=="3"
              and r["e2ap.ricInstanceID"]=="0", "Control join failed")
        pair.append(r)
    return pair


def review(before, after, old, setup, new):
    check(before["maximum_pct"]=="100" and before["verdict"]=="VERIFIED"
          and after["prior_pct"]=="100", "Unexpected restart context")
    check(time_ns(old[0]) <= time_ns(old[1]) < int(before["observation_end_ns"])
          < time_ns(setup[0]) <= time_ns(setup[1]) < time_ns(new[0]) <= time_ns(new[1]),
          "Ambiguous event order")
    for req, ack in (old, setup, new):
        a, b = endpoint(req), endpoint(ack)
        check(a[:4]==b[2:4]+b[:2], "Endpoint reversal mismatch")
    # gNB initiates Setup. The RIC initiates Control, so compare opposite directions.
    check(endpoint(setup[0])==endpoint(new[1]) and endpoint(setup[1])==endpoint(new[0]),
          "Setup and second run differ in endpoints or direction-specific tags")
    changed = any(endpoint(a)!=endpoint(b) for a,b in zip(old,new))
    print("Between holdouts, control endpoint or SCTP tag changed:", changed)
    print("Run 1 final control frames", before["request_frame"], before["response_frame"],
          "| target 100% | verified peaks", json.loads(before["peaks"]))
    print("Recovery E2 setup frames", setup[0]["frame.number"], setup[1]["frame.number"],
          "| matched run 2 transport")
    print("Run 2 before first request | prior 100% | peaks", json.loads(after["prior_peaks"]))
    print("Run 2 first control frames", after["request_frame"], after["response_frame"],
          "| target", after["maximum_pct"]+"%", "|", after["verdict"], json.loads(after["peaks"]))
    print("Seconds between archived final ACK and next run's first request",
          round((time_ns(new[0])-time_ns(old[1]))/1e9,3))
    print("D3 OPEN | Separate observation periods. No lower cap tested across this restart.")


def main(base, coverage):
    verify_coverage(coverage)
    radio = base/"wp2-radio-87OUWY"
    roots = [base/"wp2-frozen-Bpzrlj",radio/"replication-2"]
    pair = json.loads((saved.EVIDENCE/"wp2_replication_20261218.json").read_text())
    first = json.loads((saved.EVIDENCE/pair["first_holdout"]).read_text())
    edge = []
    for root, key, record, index in zip(roots,("run1","run2"),(first,pair),(-1,0)):
        saved.check_manifests(root, record)
        rows = saved.rows(root/"capture/results.csv")
        saved.compare(rows,record,pair,key)
        edge.append(rows[index])
    before, after = edge
    old, new = [control(root,row) for root,row in zip(roots,edge)]
    try:
        setup = inspect_setup(radio/"setup.pcap")
        review(before,after,old,setup,new)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
        print("Recovery link INCONCLUSIVE |", error)
        print("D3 OPEN | Retain both holdouts separately.")


if __name__ == "__main__":
    if len(sys.argv)!=3:
        raise SystemExit("Usage: r1_restart_review.py BASE COVERAGE")
    main(*map(Path, sys.argv[1:]))
