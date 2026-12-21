"""Check the reported rehearsal, optionally using the sealed private files. No live operations."""
import argparse
from bisect import bisect_left
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r1_d3_attachment as a
import r1_d3_rehearsal as r
from r1_d3_delivery import read_stream
from r1_d3_scope import digest

check = r.g.check
BIN = r.g.BIN
NS = r.SECOND
TIME_KEYS = ("marker_ns","cutoff_ns","observed_through_ns","finished_ns")


def relative(report):
    result = deepcopy(report)
    obs = result["observer"]
    marker = obs["marker_ns"]
    for key in TIME_KEYS:
        obs[key] -= marker
    return result


def ns(ms):
    exact = Decimal(str(ms))*r.MS
    check(exact == int(exact), "Sub-nanosecond value")
    return int(exact)


def public(ref):
    link = a.public()
    check(ref["binding"] == dict(recovery_manifest_sha256=link["reported_manifest_sha256"],
          setup_sha256=link["setup_sha256"], setup_frames=link["setup_frames"],
          recovery_commit=link["commit"]), "Recovery link")
    check(ref["probe"]["outcome"]=="DELIVERY_OBSERVED" and ref["probe"]["replies"]==5 and
          ref["probe"]["fresh_grant_lines"]>0 and ref["iperf_exit"]==[0,0], "Probe or traffic exit")
    check((ref["nominal_load_mbps"],ref["nominal_duration_s"],ref["marker_after_first_source_s"])
          == (35,45,35), "Protocol")
    result = ref["result"]
    obs = result["observer"]
    cutoff = -r.g.LEAD
    seen = cutoff+ns(obs["observation_offset_ms"])
    done = seen+ns(obs["work_ms"])
    check(obs["marker_ns"]==0 and obs["cutoff_ns"]==cutoff and
          cutoff<=obs["observed_through_ns"]<=seen<=done<0 and
          done==obs["finished_ns"]==-ns(obs["margin_ms"]), "Observer timeline")
    check(obs["provisional"]=="PASS" and obs["cutoff_covered"] is True and
          obs["source_counts"]==result["archived_early_counts"] and
          len(obs["source_counts"])==2 and min(obs["source_counts"])>=313, "Early demand")
    for name in ("baseline","final"):
        pair = result[name]
        check(pair["band"]==r.g.classify(pair["bins"])=="REFERENCE_BAND", name)
        for _,_,tx,rx in pair["bins"]:
            check(all(Decimal(str(v))%Decimal("0.096")==0 for v in (tx,rx)), "Payload rate")
    check(result["minimum_reserve_count"]>=313 and result["reserve_100ms_bins"]==50 and
          ns(result["source_after_marker_ms"])>=r.RESERVE, "Reserve")
    keys = "timely early_demand counts_agree baseline final delivery_span reserve_span reserve_demand"
    check(set(result["checks"])==set(keys.split()) and all(v is True for v in result["checks"].values())
          and result["outcome"]=="REHEARSAL_MATCH", "Recorded checks")
    check(ref["original_d3"]=="INCONCLUSIVE" and ref["scope_continuity"]=="UNESTABLISHED", "Scope")


def sources(root=None):
    pins = json.loads((HERE/"r1_d3_lifetime.json").read_bytes())["files"]
    prior = json.loads((HERE/"r1_d3_source.json").read_bytes())
    check(len(pins)==12 and prior.items()<=pins.items(), "Source set")
    if root is not None:
        for path, expected in pins.items():
            check(digest(root/path)==expected, "Source changed: "+path)
        print("OCUDU 12/12 source files matched. Static comparison only.")


def sealed(root, ref):
    manifest = root/"rehearsal.sha256"
    check(digest(manifest)==ref["reported_manifest_sha256"], "Rehearsal manifest")
    # This collector hashes a flat directory with LC_ALL=C and names beginning with ./.
    names = sorted(p.name for p in root.iterdir() if p!=manifest and not p.name.startswith("."))
    check(all((root/n).is_file() and not (root/n).is_symlink() for n in names), "Unexpected entry")
    content = "".join(f"{digest(root/n)}  ./{n}\n" for n in names)
    check(content.encode()==manifest.read_bytes(), "Archive changed")
    for name,pin in ref["reconstructed_file_sha256"].items():
        check(digest(root/name)==pin, "Transcript mismatch: "+name)


def recount(tx, observed, summary):
    """Partition the union of the two 200 ms windows into disjoint 50 ms bins."""
    t = tx[0]+r.OFFSET
    check(observed["marker_ns"]==t and observed["cutoff_ns"]==t-r.g.LEAD, "Marker")
    through = observed["observed_through_ns"]
    k = bisect_left(tx,through)
    check(k<len(tx) and tx[k]==through, "Observer endpoint absent")
    def counts(width, start, n):
        edges = [bisect_left(tx,start+i*width) for i in range(n+1)]
        return [b-a for a,b in zip(edges,edges[1:])]
    parts = counts(BIN//2,t-250*r.MS,5)
    early = [sum(parts[:2]),sum(parts[2:4])]
    final = [sum(parts[1:3]),sum(parts[3:])]
    check(early==observed["source_counts"] and
          [round(x*.096,3) for x in final]==[b[2] for b in summary["final"]["bins"]], "Window counts")
    reserve = counts(BIN,t,50)
    check(min(reserve)==summary["minimum_reserve_count"] and min(reserve)>=313 and
          tx[-1]-t==ns(summary["source_after_marker_ms"]), "Reserve series")
    return dict(source_50ms_from_minus250=parts,early=early,final=final,
                reserve_100ms=reserve,minimum_reserve_mbps=round(min(reserve)*.096,3))


def audit(root, ref):
    sealed(root,ref)
    check((root/"environment.txt").read_text().splitlines()[:3]==
          [ref["commit"],ref["utc"],"Python "+ref["python"]], "Environment")
    check((root/"exit-code.txt").read_text().strip()=="0" and
          json.loads((root/"exit.json").read_bytes())==[0,0], "Worker status")
    for name in ("probe","binding"):
        check(json.loads((root/(name+".json")).read_bytes())==ref[name],name)
    streams = []
    flow = None
    for kind in ("source","ue"):
        check("0 packets dropped by kernel" in (root/(kind+".log")).read_text().splitlines(),kind+" drops")
        # Compare every selected raw record with the corresponding archived TShark row.
        records = read_stream(root,kind)
        if flow is None:
            flow = records[0][1][:3]
        check(all(key[:3]==flow for _,key in records), "Mixed flow")
        times = [stamp for stamp,_ in records]
        if kind=="source":
            check(times==sorted(times), "Source time reversal")
        streams.append(sorted(times))
        del records
    obs = json.loads((root/"observer.json").read_bytes())
    replay = r.score(r.g.w.load_slots(root/"du.log"),*streams,obs)
    check(replay==json.loads((root/"result.json").read_bytes()) and
          relative(replay)==ref["result"], "Closed replay")
    summary = recount(streams[0],obs,replay)
    summary["packet_counts"] = list(map(len,streams))
    summary["rehearsal_manifest_sha256"] = ref["reported_manifest_sha256"]
    sealed(root,ref)
    return summary


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ocudu",type=Path)
    parser.add_argument("--archive",type=Path)
    args = parser.parse_args()
    ref = r.g.read("d3_rehearsal_20261221")
    public(ref)
    print("Reported D3 rehearsal arithmetic and recovery link matched.")
    sources(args.ocudu)
    if args.archive:
        print(json.dumps(audit(args.archive,ref),sort_keys=True))
        print("Both captures matched their tables. Stored observer and fixed windows matched.")
    print("No live action. Original D3 INCONCLUSIVE. Policy continuity UNESTABLISHED.")
