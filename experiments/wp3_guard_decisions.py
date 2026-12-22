"""Replay two observation starts for the same next reservation. Offline, one pair at a time."""
from collections import Counter
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import csv
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d5_review as review
import wp3_readback_replay as replay

check, d5 = review.check, review.d5
wp = d5.wp
STARTS = ("at_ack", "frozen")
READBACK = "68dc2f5a11c87c3bfe9d12e5e2138a4417e5b9a32ad4e9502e8f683b1c9f512b"
REPORT = wp.E/"wp3_guard_decisions_20261222.json"


def observed(folder=None):
    laptop = wp.read("r1_d5_review_laptop_20261222.json")
    doc = wp.read(laptop["review"])
    paired = review.public(doc)
    derived = review.reconstruct(doc,paired)
    data = review.archive(wp.E/"r1_d5_guard_20261222",doc,paired)
    if folder is not None:
        check(review.archive(folder,doc,paired)==data, "D5 archive")
    check(laptop["guard_manifest_sha256"] == review.PIN and laptop["original_files_matched"] == 5
          and laptop["tests_passed"] == laptop["tests_total"] == 10
          and laptop["new_radio_trials"] == 0 and laptop["G2"] == "OPEN", "Laptop receipt")
    audit = review.coverage(data,paired)
    check(audit == doc["table_audit"] and all(derived[k] == laptop[k] and
          audit[k]["exact_peaks"] == laptop["exact_peaks_per_start"] for k in STARTS), "D5 review")
    states, exceptions = {}, []
    for run,i,prior,q,*values in data:
        labels = [d5.pairs.verdict(q,d5.combine(values,j))[0] for j in (0,1)]
        states[run,i] = labels
        if "UNKNOWN" in labels:
            exceptions.append(dict(run=run,attempt=i,slots_50ms=values[::4],
                                   at_ack=labels[0],frozen=labels[1]))
    check(exceptions == laptop["exceptions"], "D5 sparse positions")
    return states


def refresh(doc):
    """Reconstruct labels only. The published counts and named exception fully specify them."""
    design = doc["design"]
    check(doc["readback_manifest_sha256"] == READBACK and
          design["previous_target_window_ms_relative_to_next_request"] == [-250,-50] and
          design["assumed_state_lease_ms"] == 200 and replay.LEASE == 200*replay.MS and
          doc["replay_sha256"] == sha256(Path(replay.__file__).read_bytes()).hexdigest(), "Refresh design")
    labels = {}
    for run in (1,2):
        r = doc["runs"][f"run{run}"]
        b = r["blocked_pair"]
        check((b["previous"], b["recent"]) == ((34,"VERIFIED") if run==1 else (31,"UNKNOWN")),
              "Refresh position")
        for i in range(1,50):
            labels[run,i] = b["recent"] if i==b["previous"] else "VERIFIED"
        check(dict(Counter(labels[run,i] for i in range(1,50))) == r["recent"], "Refresh totals")
    return labels


def private_rows(folder):
    names = ("environment.txt","tests.txt","pairs.csv","summary.txt")
    manifest = d5.writer.verified(folder/"readback.sha256",READBACK)
    hashes = {n:d5.writer.entry(manifest,n) for n in names}
    check(manifest == "".join(f"{h}  {n}\n" for n,h in hashes.items()).encode(),"Readback listing")
    files = {n:d5.writer.verified(folder/n,h) for n,h in hashes.items()}
    return list(csv.DictReader(StringIO(files["pairs.csv"].decode())))


def compare_private(rows, records):
    check(len(rows) == len(records) == 98, "Pair count")
    for old,new in zip(rows,records,strict=True):
        run,i,prior,nxt,_,frozen,recent,_,decision = new
        check((old["run"], int(old["previous"]), int(old["next"]), int(old["prior_pct"]),
               int(old["next_pct"]), old["frozen"], old["recent"], old["refresh"]) ==
              (f"run{run}",i,i+1,prior,nxt,frozen,recent,decision), "Original pair differs")
        check(int(old["gap_ns"]) >= 250*replay.MS,"Refresh overlaps previous window")
        bins = json.loads(old["bins_slots_peak_source_ue"])
        check(len(bins)==2 and all(len(b)==4 for b in bins), "Refresh bins")
        check(replay.sweep.classify(prior,d5.w.REFERENCE[prior],bins,1) == (recent,old["reason"]),
              "Refresh evidence")


def evaluate(states, recent, doc):
    keys = {role:replay.m.pilot.binding.Ed25519PrivateKey.generate()
            for role in ("sensor","planner","critic","human","gate")}
    public = {k:v.public_key() for k,v in keys.items()}
    records = []
    with TemporaryDirectory() as tmp:
        for run in (1,2):
            for i in range(1,50):
                prior,nxt = d5.w.BASIS[i:i+2]
                ident = f"run{run}-{i}"
                chain = replay.m.chain_for(keys,run=ident,quota=nxt)
                refreshed = recent[run,i]
                labels = states[run,i]
                check(len(labels)==2,"Observation pair")
                decisions = []
                for name,old in zip(STARTS,labels,strict=True):
                    # The two windows are disjoint from the refresh in all 98 pairs.
                    # views() uses elapsed only to check separation in the refresh arm.
                    lower = int(doc["runs"][f"run{run}"]["gap_ms_min_median_max"][0]*replay.MS)
                    status,age = replay.views(old,refreshed,lower)["refresh"]
                    x = replay.paired.Input(chain,ident,b"",ident,status=status,
                                            until=1000+(replay.LEASE-age)//replay.MS)
                    out = replay.paired.monitor(Path(tmp)/f"{ident}-{name}.db",x,public,
                                                {"gate":keys["gate"]},False)
                    expected = "RESERVED" if old==refreshed=="VERIFIED" else "STATE_BLOCKED"
                    check(out == "reserve/"+expected, "Unexpected monitor decision")
                    decisions.append(expected)
                records.append([run,i,prior,nxt,*labels,refreshed,*decisions])
    return records


def summarise(records,doc):
    check([(r[0],r[1]) for r in records] == [(run,i) for run in (1,2) for i in range(1,50)],
          "Adjacent pair grid")
    summaries = {}
    for run in (1,2):
        key = f"run{run}"
        subset = [r for r in records if r[0]==run]
        summaries[key] = {name:dict(Counter(r[col] for r in subset))
                          for name,col in zip(STARTS,(7,8))}
        ref = doc["runs"][key]
        check(summaries[key]["frozen"] == ref["refresh"] and
              [r[1] for r in subset if r[8]=="STATE_BLOCKED"] == [ref["blocked_pair"]["previous"]],
              "Frozen reservation changed")
    return dict(scope="One-step local reservations on existing schedules. No dispatch or state propagation.",
                pair_count=len(records),database_count=2*len(records),runs=summaries,
                changed=[[r[0],r[1],r[1]+1] for r in records if r[7]!=r[8]],
                columns=["run","previous","previous_pct","next_pct","initial_at_ack","initial_frozen",
                         "recent","reservation_at_ack","reservation_frozen"],rows=records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", type=Path, help="Original evidence base")
    parser.add_argument("--output", type=Path, help="New JSON report")
    args = parser.parse_args()
    doc = wp.read("wp3_readback_laptop_20261219.json")
    states = observed(args.lab/"r1-d5-guard-ZkWXNj" if args.lab else None)
    records = evaluate(states,refresh(doc),doc)
    result = summarise(records,doc)
    if args.lab:
        compare_private(private_rows(args.lab/"wp3-readback-t2SX0d"),records)
        print("Original D5 and WP3 manifests, nine files and all 98 refresh rows matched.")
    else:
        print("Refresh labels reconstructed from published counts and exception positions.")
    raw = (json.dumps(result,indent=2)+"\n").encode()
    check(REPORT.read_bytes()==raw,"Reference report changed")
    if args.output:
        with args.output.open("xb") as f:
            f.write(raw)
    print("Reference report matched byte for byte.")
    for j,name in enumerate(STARTS):
        blocks = [[r[0],r[1],r[1]+1] for r in records if r[7+j]=="STATE_BLOCKED"]
        print(name, "reserved",98-len(blocks),"of 98 | blocked [run, previous, next]",blocks)
    print("Changed [run, previous, next]",result["changed"])
    print("196 local decisions. No live dispatch or new radio trials. G2 OPEN.")


if __name__ == "__main__":
    main()
