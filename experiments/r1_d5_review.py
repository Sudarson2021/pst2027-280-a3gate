"""Compare the D5 transcript, published WP2 bins and original D5 count table."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d5_guard as d5

check = d5.check
PIN = "e4fc3fa1277ac1f601c18f46e5116515d95ab1b9bbb94fbcf3c30cbe9df93aac"
FILES = ("environment.txt","tests.txt","bins.csv","summary.txt","replay.txt")


def longest(values):
    streak = best = 0
    for ok in values:
        streak = streak + 1 if ok else 0
        best = max(streak,best)
    return best


def public(doc):
    paired_doc = d5.wp.read("wp2_paired_20261222.json")
    ref, groups = d5.wp.public(paired_doc)
    raw = d5.wp.receipt(paired_doc, d5.wp.E/"wp2_paired_20261222")
    paired = d5.wp.parse(raw)
    d5.wp.compare(paired,ref,groups,paired_doc)
    check(sha256(raw).hexdigest() == doc["paired_csv_sha256"] and
          doc["writer_manifest_sha256"] == d5.PIN and doc["reported_manifest_sha256"] == PIN,
          "Archive link")
    check(doc["G2"] == "OPEN" and doc["new_radio_trials"] == 0 and
          doc["windows_ms_from_ack"] == {"at_ack":[[0,100],[100,200]],"frozen":[[50,150],[150,250]]},
          "Timing or scope")
    return paired


def reconstruct(doc, paired):
    # Only the frozen data can be scored here. The earlier labels use the reported delta.
    check(len(paired) == 50 and set(doc["reported"]) == {"run1","run2"}, "Schedule")
    outcomes = {"at_ack":[], "frozen":[]}
    changed = []
    for run, start in ((1,2),(2,10)):
        record = doc["reported"][f"run{run}"]
        frozen = []
        for i,row in enumerate(paired,1):
            check(row[:2] == [i,d5.w.BASIS[i]], "Attempt or maximum")
            frozen.append(d5.pairs.verdict(row[1],row[start:start+8])[1])
        early = frozen.copy()
        for i,before,after in record["changes"]:
            check(type(i) is int and 1 <= i <= 50 and before == "sparse_slots" and
                  after == early[i-1] == "cap_effect", "Changed position or reason")
            early[i-1] = before
            changed.append(dict(run=run, attempt=i, prior_pct=d5.w.BASIS[i-1],
                                maximum_pct=paired[i-1][1], frozen_slots=paired[i-1][start:start+8:4],
                                frozen_peaks_prbs=paired[i-1][start+1:start+8:4]))
        check(record["decreases"] == sum(a>b for a,b in zip(d5.w.BASIS,d5.w.BASIS[1:])) and
              record["candidates_at_ack"] == record["decreases_above_band_in_first_50ms"] == [],
              "Reported early screen")
        for key, labels in (("at_ack",early),("frozen",frozen)):
            ok = [r in ("cap_effect","restore_effect") for r in labels]
            totals = Counter("VERIFIED" if v else reason for v,reason in zip(ok,labels))
            check(dict(totals) == record[key] and set(totals) <= {"VERIFIED","sparse_slots"},
                  "Per-run totals")
            outcomes[key].append(ok)
    check(len(changed) == 1 and (changed[0]["run"],changed[0]["attempt"]) == (2,16),
          "Reported change")
    result = {"changed":changed[0]}
    for label,(a,b) in outcomes.items():
        verified = sum(a)+sum(b)
        result[label] = dict(verified=verified,unknown=100-verified,
                             jointly_verified_positions=sum(x and y for x,y in zip(a,b)),
                             longest_by_run=[longest(a),longest(b)])
    check(result == doc["derived"], "Derived values")
    return result


def archive(folder, doc, paired, *, pin=PIN):
    # Fixed filenames only. Do not follow names supplied by an untrusted manifest.
    manifest = d5.writer.verified(folder/"guard.sha256", pin)
    hashes = {name:d5.writer.entry(manifest,name) for name in FILES}
    check(manifest == "".join(f"{v}  {n}\n" for n,v in hashes.items()).encode(), "Manifest layout")
    raw = d5.writer.verified(folder/"bins.csv", hashes["bins.csv"])
    files = {n:d5.writer.verified(folder/n,hashes[n]) for n in FILES if n!="bins.csv"}
    env = [doc["commit"],doc["utc"],"Python "+doc["python"]]
    check(files["environment.txt"].decode().splitlines() == env, "Laptop environment")
    tests = files["tests.txt"].decode().splitlines()
    check(tests[-1]=="OK" and sum(line.endswith(" ... ok") for line in tests)
          == doc["tests_passed"] == doc["tests_total"], "Laptop tests")
    for name in ("summary.txt","replay.txt"):
        lines = files[name].decode().splitlines()
        check(lines[-4:-2] == [k+" "+json.dumps(doc["reported"][k],sort_keys=True)
                                for k in ("run1","run2")], "Printed comparisons")
    check(hashes["bins.csv"] == doc["bins_sha256"], "Derived CSV digest")
    rows = csv.reader(StringIO(raw.decode("ascii")))
    check(next(rows,None)==d5.HEADER, "Columns")
    data = [list(map(int,r)) for r in rows]
    check(d5.analyse(data,paired)==doc["reported"], "Derived table disagrees")
    return data


def coverage(data, paired):
    """Separately assemble bins without invoking the original scorer or its bin merger."""
    result = {}
    for offset,label in enumerate(("at_ack","frozen")):
        sparse, source, delivery = [], [], []
        exact = 0
        for run,i,prior,q,*v in data:
            for b in (0,1):
                j = 4*(offset+2*b)
                n,p,s,u,m,r,t,h = v[j:j+8]
                combined = [n+m,max(p,r),s+t,u+h]
                if offset:
                    k = 2 + (run-1)*8 + b*4
                    check(combined == paired[i-1][k:k+4], "Independent frozen assembly")
                if n+m < 50:
                    sparse.append([run,i,b+1,n+m])
                exact += max(p,r) == d5.w.REFERENCE[q]
                source.append(s+t)
                delivery.append(u+h)
        check(exact == 200 and min(source)*96 >= 30000 and min(delivery)>0,
              "Peak, demand or delivery differs")
        result[label] = dict(exact_peaks=exact,sparse_bins=sparse,min_source_packets=min(source),
                             min_ue_packets=min(delivery))
    return result


def details(data):
    for run, i in ((1,34),(2,16)):
        row = data[(run-1)*50+i-1]
        print(f"Run {run} attempt {i} | {row[2]}% to {row[3]}% | slots per 50 ms",row[4::4])
        for j in (0,1):
            bins = d5.combine(row[4:],j)
            status,reason = d5.pairs.verdict(row[3],bins)
            print(f"  start +{50*j} ms | slots",bins[::4],"peaks",bins[1::4],status,reason)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Original D5 laptop directory")
    args = parser.parse_args()
    doc = d5.wp.read("r1_d5_guard_20261222.json")
    paired = public(doc)
    result = reconstruct(doc,paired)
    for key in ("at_ack","frozen"):
        print(key, json.dumps(result[key],sort_keys=True))
    data = archive(d5.wp.E/"r1_d5_guard_20261222",doc,paired)
    check(coverage(data,paired) == doc["table_audit"], "Coverage audit")
    print("Public D5 manifest matched. Both starts reproduced. 200 exact peaks per start.")
    if args.archive:
        check(archive(args.archive,doc,paired) == data, "Laptop export differs")
        print("Original laptop manifest and all five files matched.")
    details(data)
    print("Same commands. Frozen verdicts unchanged. G2 OPEN.")


if __name__ == "__main__":
    main()
