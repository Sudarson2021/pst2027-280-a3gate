"""Recompute the disjoint-bin totals and reported audit manifest. No live operations."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import audit_r1_d3_rehearsal as review
from r1_d3_guard import read, check


def verify(doc, folder=None):
    ref=read("d3_rehearsal_20261221")
    review.public(ref)
    result=ref["result"]
    s=doc["summary"]
    check(doc["original_d3"]==ref["original_d3"] and doc["scope_continuity"]==ref["scope_continuity"]
          and s["rehearsal_manifest_sha256"]==ref["reported_manifest_sha256"], "Rehearsal link")
    parts=s["source_50ms_from_minus250"]
    reserve=s["reserve_100ms"]
    check(len(parts)==5 and len(reserve)==50 and
          all(type(x) is int and x>=0 for x in parts+reserve), "Incomplete bins")
    check([parts[0]+parts[1],parts[2]+parts[3]]==s["early"]==result["archived_early_counts"], "Early")
    check([parts[1]+parts[2],parts[3]+parts[4]]==s["final"] and
          [round(n*.096,3) for n in s["final"]]==[b[2] for b in result["final"]["bins"]],"Final")
    check(min(reserve)==result["minimum_reserve_count"] and min(reserve)>=313 and
          round(min(reserve)*.096,3)==s["minimum_reserve_mbps"],"Reserve")
    log=("Reported D3 rehearsal arithmetic and recovery link matched.\n"
         "OCUDU 12/12 source files matched. Static comparison only.\n"+json.dumps(s,sort_keys=True)+"\n"
         "Both captures matched their tables. Stored observer and fixed windows matched.\n"
         "No live action. Original D3 INCONCLUSIVE. Policy continuity UNESTABLISHED.\n")
    env=f'{doc["commit"]}\n{doc["utc"]}\nPython {doc["python"]}\n'
    hashes=doc["reconstructed_entries"]
    names=("environment.txt","tests.txt","summary.txt")
    check(doc["ocudu_sources_matched"]==12 and set(hashes)==set(names) and
          sha256(env.encode()).hexdigest()==hashes["environment.txt"] and
          sha256(log.encode()).hexdigest()==hashes["summary.txt"], "Transcript")
    manifest="".join(f"{hashes[n]}  {n}\n" for n in names).encode()
    check(sha256(manifest).hexdigest()==doc["reported_manifest_sha256"], "Audit manifest")
    if folder:
        check((folder/"audit.sha256").read_bytes()==manifest,"Private audit")
        for n in names:
            check(sha256((folder/n).read_bytes()).hexdigest()==hashes[n], n)
    return sum(reserve),sum(reserve)*9600/5_000_000


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit",type=Path)
    args=parser.parse_args()
    total,mean=verify(read("d3_archive_20261221"),args.audit)
    if args.audit:
        print("Private D3 audit and three files matched.")
    print(f"D3 reserve | {total} datagrams in five seconds | {mean:.5f} Mbit/s | one rehearsal")
