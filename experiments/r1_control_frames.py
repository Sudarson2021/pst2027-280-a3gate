"""Look for archived reference digests in already joined benign E2 frames. Offline only."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import audit_r1_d3_timing as pilot
import compare_wp2 as wp
import r1_d4_message as fixed
from r1_d3_delivery import FORMATS
from r1_d3_guard import read, check, w
from r1_d3_scope import manifest
from wp3_deployment_review import RUNS, archive, entry

m = pilot.m


def references():
    report=fixed.run()
    check(report==json.loads(fixed.REF.read_bytes()), "D4 message report")
    codec=read("d4_codec_20261220")
    messages={digest:q for q,size,digest,matched,_ in report["rows"] if size==79 and matched}
    check(len(messages)==101 and set(messages.values())==set(range(101)) and
          codec["header_bytes"]==8, "Reference grid")
    return codec["header_sha256"], messages


def selected(path, wanted):
    """Match classic pcap record numbers and exact host timestamps. Never concatenate frames."""
    data={}
    with path.open("rb") as stream:
        header=stream.read(24)
        check(len(header)==24 and header[:4] in FORMATS, "Expected classic pcap")
        order,scale=FORMATS[header[:4]]
        i=0
        while record:=stream.read(16):
            i+=1
            check(len(record)==16, "Short pcap header")
            sec,sub,size,wire=struct.unpack(order+"IIII",record)
            check(0<size<=min(wire,262144) and sub*scale<10**9, "Invalid capture record")
            blob=stream.read(size)
            check(len(blob)==size, "Short record")
            if i in wanted:
                check(size==wire and sec*10**9+sub*scale==wanted[i], "Truncation or time mismatch")
                data[i]=blob
    check(data.keys()==wanted.keys(), "Missing selected frame")
    return data


def hits(frame, size, table):
    result=[]
    for start in range(len(frame)-size+1):
        digest=sha256(frame[start:start+size]).hexdigest()
        if digest in table:
            result.append((start,table[digest]))
    return result


def classify(request, ack, target, refs):
    header, messages=refs
    h=hits(request,8,{header:True})
    msg=hits(request,79,messages)
    control=bool(hits(ack,8,{header:True}) or hits(ack,79,messages))
    if control:
        return "REVIEW_ACK_HIT"
    if len(h)>1 or len(msg)>1:
        return "AMBIGUOUS"
    if not msg:
        return "NO_MESSAGE_MATCH"
    if not h or h[0][0]+8>msg[0][0]:
        return "HEADER_OR_ORDER_UNRESOLVED"
    return "BOTH_MATCH" if msg[0][1]==target else "OTHER_REFERENCE"


def compare(path, pairs, refs, visit=None, group=None):
    wanted={}
    for frames, times, quota in pairs:
        check(len(frames)==len(times)==2 and frames[0]<frames[1] and times[0]<=times[1] and
              quota in w.REFERENCE, "Join order or target")
        for frame,tick in zip(frames,times):
            check(frame not in wanted,"Reused frame")
            wanted[frame]=tick
    data=selected(path,wanted)
    rows=[]
    for i,((req,ack),_,target) in enumerate(pairs,1):
        rows.append([i,target,classify(data[req],data[ack],target,refs)])
    if visit is not None:
        visit(group,path,pairs,data)
    return rows


def wp_pairs(frames, results):
    check(len(frames)==2*len(results)==100,"WP2 control count")
    # Normalise the TShark Info column name for the frozen join.
    for row in frames:
        row["_ws.col.info"]=row[m.FIELDS[-1]]
        check(row["e2ap.RANfunctionID"]=="3" and row["e2ap.ricInstanceID"]=="0","Function or instance")
    pairs=[]
    for attempt,item in enumerate(results,1):
        status,req,ack=w.join(frames,attempt)
        check(status=="ACK" and int(item["attempt_id"])==attempt,"WP2 transaction")
        numbers=[int(r["frame.number"]) for r in (req,ack)]
        times=[m.e2.time_ns(r) for r in (req,ack)]
        check(numbers==[int(item[k]) for k in ("request_frame","response_frame")] and
              times==[int(item[k]) for k in ("request_ns","ack_ns")],"Frozen join mismatch")
        pairs.append((numbers,times,int(item["maximum_pct"])))
    return pairs


def audit(base, visit=None):
    refs=references()
    second=json.loads((wp.EVIDENCE/RUNS[1][1]).read_bytes())
    groups={}
    with TemporaryDirectory() as scratch:
        tmp=Path(scratch)
        for index,(name,record,collector) in enumerate(RUNS,1):
            run=base/name
            public=json.loads((wp.EVIDENCE/record).read_bytes())
            key=f"run{index}"
            wp.check_manifests(run,public)
            check(archive(run,public["manifest_sha256"],collector)["writer"]=="WP2_DIRECT","Writer")
            results=wp.rows(run/"capture/results.csv")
            wp.compare(results,public,second,key)
            path=run/"capture/e2.pcap"
            check(pilot.digest(path)==entry((run/"capture/capture.sha256").read_bytes(),"e2.pcap"),
                  "Unbound WP2 capture")
            fields=m.controls(m.decode(path,tmp/(key+".tsv")))
            groups[key]=compare(path,wp_pairs(fields,results),refs,visit,key)
        root=base/"r1-d3-live-uC9ZvD"
        ref=read("d3_pilot_20261219")
        manifest(root,"pilot.sha256",ref["pilot_manifest_sha256"])
        events=json.loads((root/"events.json").read_bytes())
        check(events["final_capture_checked"] is True and
              all(events[k]==v for k,v in ref["observations"].items()),"Pilot events")
        check(pilot.digest(root/"e2.pcap")==entry((root/"pilot.sha256").read_bytes(),"e2.pcap"),
              "Unbound pilot capture")
        pilot.controls(root,tmp,ref,events)
        pairs=[]
        for label,target in (("cap",20),("restore",100)):
            e=events[label]
            pairs.append((e["frames"],[e["request_ns"],e["ack_ns"]],target))
        groups["pilot"]=compare(root/"e2.pcap",pairs,refs,visit,"pilot")
    return groups


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.archives is None:
        references()
        print("Reference grid matched. No private frames checked.")
    else:
        check(args.output and not args.output.exists(),"Choose a fresh output")
        groups=audit(args.archives)
        with args.output.open("x") as out:
            json.dump(dict(columns=["position","scheduled_maximum_pct","comparison"],groups=groups),out,indent=2)
            out.write("\n")
        for label,rows in groups.items():
            print(label,len(rows),dict(Counter(row[2] for row in rows)))
            for i,target,status in rows:
                if status!="BOTH_MATCH":
                    print("Review",label,i,target,status)
        print("Archived frame digests only. No new control, field decoding or live D4 result.")
