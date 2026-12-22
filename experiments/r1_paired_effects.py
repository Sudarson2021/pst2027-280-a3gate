"""Link the archived field report to the frozen WP2 outcomes. Offline only."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
import csv
from decimal import Decimal
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_control_fields as fields
from wp2_persistence import INPUTS, REVIEWERS

frames = fields.frames
wp, w, check = frames.wp, frames.w, fields.check
PIN = "5aed50a9da8ef4fa95256dc205f244bd8fe07f23439c5a91d7c038eb8be24f7b"
NAMES = ("environment.txt", "tests.txt", "fields.json", "summary.txt")
HEADER = ["position", "decoded_max_pct"] + [
    f"r{run}_b{n}_{key}" for run in (1, 2) for n in (1, 2)
    for key in ("slots", "peak_prbs", "source_packets", "ue_packets")]


def receipt(doc, folder=None):
    screen = frames.read("control_frames_20261221")
    check(doc["prior_frames_sha256"] == screen["reported_manifest_sha256"] and
          doc["prior_files_checked"] == 5, "Previous frame link")
    prior = fields.prior(screen)
    groups = {k: [[i, q, 0, q, 0] for i, q, _ in rows] for k, rows in prior.items()}
    check(doc["named_field_matches"] == {k: len(v) for k,v in groups.items()}
          and doc["request_ack_id_matches"] == 102, "Group sizes")
    check(doc["maxima_pct"] == {k: dict(Counter(str(r[3]) for r in rows))
                                for k,rows in groups.items()}, "Quota counts")
    check([doc[k] for k in ("procedure","ran_function","style","action","cu_ue_f1ap_id",
                             "header_ie","message_ie","minimum_pct","dedicated_pct")]
          == [4,3,2,6,0,22,23,0,0] and doc["ratio_parameter_ids"] == [11,12,13], "Field scope")
    data = dict(columns=["position","scheduled","minimum","maximum","dedicated"],groups=groups)
    raw = (json.dumps(data, indent=2)+"\n").encode()
    env = [doc["commit"],doc["utc"],"Python "+doc["python"]]
    env += [f"{key} {doc['packages'][key]}" for key in ("pycrate","asn1tools","bitstruct","pyparsing")]
    env.append("TShark (Wireshark) "+doc["tshark"]+".")
    hashes = doc["reconstructed_entries"]
    check(set(hashes)==set(NAMES) and hashes["fields.json"]==fields.digest(raw)
          and hashes["environment.txt"]==fields.digest(("\n".join(env)+"\n").encode()), "Reconstruction")
    manifest = "".join(f"{hashes[n]}  {n}\n" for n in NAMES).encode()
    check(fields.digest(manifest)==doc["reported_manifest_sha256"]==PIN,"Field manifest")
    if folder is not None:
        check((folder/"fields.sha256").read_bytes()==manifest, "Private field manifest")
        for name in NAMES:
            check(fields.digest((folder/name).read_bytes())==hashes[name],name)
        check((folder/"fields.json").read_bytes()==raw,"Private report differs")
    return groups


def packets(mbps):
    value = Decimal(str(mbps)) / Decimal("0.096")
    check(value.is_finite() and value >= 0 and value == int(value), "Invalid packet count")
    return int(value)


def compact(row, expected):
    i, q, low, maximum, dedicated = expected
    check((int(row["attempt_id"]), int(row["maximum_pct"]),row["transport"]) == (i,q,"ACK")
          and (low,maximum,dedicated)==(0,q,0), "Decoded join")
    cols = [json.loads(row[k]) for k in ("slot_counts","peaks","offered_mbps","ue_mbps")]
    check(all(len(c)==2 for c in cols),"Two bins required")
    values = []
    for n,p,x,y in zip(*cols):
        values.extend([n,p,packets(x),packets(y)])
    check(verdict(q,values)==(row["verdict"],row["reason"]),"Effect differs from frozen review")
    return values


def verdict(q, values):
    check(len(values)==8 and all(type(x) is int and x>=0 for x in values),"Invalid bin")
    if min(values[3::4]) <= 0:
        return "UNKNOWN","missing_ue_delivery"
    return w.decide(q, values[1::4], values[0::4], [x*.096 for x in values[2::4]])


def evaluate(rows, groups, ref):
    check(len(rows)==len(groups["run1"])==len(groups["run2"])==50,"Incomplete pairs")
    stats = {}
    for i,(row,a,b) in enumerate(zip(rows,groups["run1"],groups["run2"]),1):
        check(len(row)==len(HEADER) and all(type(x) is int for x in row), "Column count or type")
        q = row[1]
        check(a==b==[i,q,0,q,0] and row[0]==i and q==ref["targets_pct_in_order"][i-1],
              "Position or quota differs")
        bins = [row[2:10],row[10:18]]
        outcomes = [verdict(q,v) for v in bins]
        for run,(v,outcome) in enumerate(zip(bins,outcomes),1):
            if i==ref["audit"]["attempt"]:
                detail = ref["audit"][f"run{run}"]
                check(v[::4]==detail["new_dl_slots"] and v[1::4]==detail["peak_prbs"]
                      and v[2::4]==list(map(packets,detail["source_mbps"]))
                      and v[3::4]==list(map(packets,detail["ue_mbps"]))
                      and outcome==(detail["verdict"],detail["reason"]), "Attempt 34 mismatch")
            else:
                check(outcome==("VERIFIED","restore_effect" if q==100 else "cap_effect"),
                      "Unexpected outcome")
        s = stats.setdefault(q,Counter())
        s["pairs"] += 1
        s["both_verified"] += all(status=="VERIFIED" for status,_ in outcomes)
        s["identical_peak_pairs"] += bins[0][1::4]==bins[1][1::4]
        s["both_exact_reference"] += all(v[1::4]==[w.REFERENCE[q]]*2 for v in bins)
    return dict(sorted(stats.items()))


def replay(root, public, ref, key, decoded):
    wp.check_manifests(root, public)
    cap = root/"capture"
    rows = wp.rows(cap/"results.csv")
    wp.compare(rows,public,ref,key)
    for filename,module in (("wp2.py",w),("review_g1.py",w.g1)):
        check(fields.digest(Path(module.__file__).read_bytes())==REVIEWERS[filename]
              ==fields.digest((root/filename).read_bytes()), "Reviewer differs")
    # Redirect the original scorer's data directory and writes to a fresh directory.
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder/"schedule.csv").write_bytes((root/"schedule.csv").read_bytes())
        for name in INPUTS:
            (folder/name).symlink_to(cap/name)
        with patch.object(w,"ROOT",folder), redirect_stdout(StringIO()):
            w.score(folder)
        check(wp.rows(folder/"results.csv")==rows,"Frozen replay mismatch")
    return [compact(row, expected) for row,expected in zip(rows,decoded,strict=True)]


def controls(ref,groups):
    audit = ref["audit"]
    i = audit["attempt"]
    for key in ("run1","run2"):
        row = groups[key][i-1]
        d = audit[key]
        v = [item for b in zip(d["new_dl_slots"],d["peak_prbs"],map(packets,d["source_mbps"]),
                                map(packets,d["ue_mbps"]),strict=True) for item in b]
        check(row==[i,100,0,100,0] and verdict(row[3],v)==(d["verdict"],d["reason"]),
              "Public contrast")
        print(key,"attempt",i,"decoded",row[2:],"slots",v[::4],"peaks",v[1::4],d["verdict"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lab", nargs=2,type=Path,metavar=("EVIDENCE","NEW_CSV"))
    mode.add_argument("--table",type=Path)
    args = parser.parse_args()
    folder = args.lab[0]/"r1-control-fields-FKlro3" if args.lab else wp.EVIDENCE/"control_fields_reconstructed"
    groups = receipt(frames.read("control_fields_20261221"),folder)
    ref = json.loads((wp.EVIDENCE/frames.RUNS[1][1]).read_bytes())
    controls(ref,groups)
    if args.lab:
        print("Field manifest and all four private files matched. D3 excluded from pairing.")
        base, dest = args.lab
        runs = []
        for j,(name,report,_) in enumerate(frames.RUNS,1):
            key = f"run{j}"
            runs.append(replay(base/name,json.loads((wp.EVIDENCE/report).read_bytes()),ref,key,groups[key]))
        rows = [[i,group[3],*a,*b] for i,(group,a,b) in
                enumerate(zip(groups["run1"],*runs,strict=True),1)]
    elif args.table:
        with args.table.open(newline="") as stream:
            reader = csv.reader(stream)
            check(next(reader)==HEADER,"Unexpected columns")
            rows = [list(map(int,line)) for line in reader]
    else:
        print("102 decoded rows reconstructed. Public attempt 34 only. No capture replay.")
        return
    stats = evaluate(rows,groups,ref)
    if args.lab:
        with dest.open("x",newline="") as stream:
            csv.writer(stream,lineterminator="\n").writerows([HEADER,*rows])
    for q,s in stats.items():
        print(q,dict(s))
    print("All 50 positions retained. Peak equality includes sparse bins. No new trials.")


if __name__=="__main__":
    main()
