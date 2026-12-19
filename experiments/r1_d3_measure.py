"""Offline measurements for a single lab restart. No UE continuity inference."""
import csv
from pathlib import Path
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_restart_review as e2
from r1_recovery_checks import require

MS = 1_000_000
FIELDS = ["frame.number", "frame.time_epoch", "ip.src", "sctp.srcport", "ip.dst", "sctp.dstport",
          "sctp.verification_tag", "e2ap.RANfunctionID", "e2ap.ricRequestorID",
          "e2ap.ricInstanceID", "_ws.col.Info"]


def complete(data):
    """Copy only complete classic pcap records for provisional reads of an active capture."""
    order = {bytes.fromhex(k): v for k,v in (("d4c3b2a1","<"), ("a1b2c3d4",">"),
                                              ("4d3cb2a1","<"), ("a1b23c4d",">"))}
    require(len(data)>=24 and data[:4] in order, "Expected tcpdump classic pcap")
    pos = 24
    while pos+16<=len(data):
        size = struct.unpack_from(order[data[:4]]+"I", data, pos+8)[0]
        require(0<size<=262144, "Unexpected capture length")
        if pos+16+size>len(data):
            break
        pos += 16+size
    return data[:pos]


def decode(src, dst, udp=False, live=False):
    if live:
        path = dst.with_suffix(".pcap")
        path.write_bytes(complete(src.read_bytes()))
    else:
        path = src
    args = ["tshark","-n","-2","-r",str(path),"-Y","udp.length == 1208" if udp else "e2ap",
            "-T","fields","-E","header=y"]
    for f in (["frame.time_epoch","udp.srcport","udp.dstport","udp.length"] if udp else FIELDS):
        args.extend(["-e",f])
    with dst.open("wb") as out:
        subprocess.run(args, stdout=out, check=True, timeout=25)
    if not udp:
        with dst.open(newline="") as f:
            reader = csv.DictReader(f, delimiter="\t")
            require(reader.fieldnames and [s.lower() for s in reader.fieldnames]==[s.lower() for s in FIELDS],
                    "TShark E2 field mismatch")
            reader.fieldnames = FIELDS
            return list(reader)


def controls(rows):
    return [r for r in rows if "riccontrol" in r[FIELDS[-1]].lower()]


def join(rows, setup, sent, end):
    require(len(rows)==2, "Missing or additional E2 control frames")
    req, ack = rows
    require("RICcontrolRequest" in req[FIELDS[-1]] and
            "RICcontrolAcknowledge" in ack[FIELDS[-1]], "Control failed or ACK missing")
    require(e2.endpoint(req)==e2.endpoint(setup[1]) and e2.endpoint(ack)==e2.endpoint(setup[0]),
            "SCTP association differs from setup")
    require(e2.endpoint(req)[:4]==e2.endpoint(ack)[2:4]+e2.endpoint(ack)[:2], "Reversed endpoints required")
    for r in rows:
        require([r[k] for k in FIELDS[7:10]]==["3","1","0"], "Check function/requestor/instance")
    request, response = map(e2.time_ns, rows)
    require(sent<=request<=response<=end, "Control outside recorded invocation")
    return {"frames":[int(r["frame.number"]) for r in rows], "request_ns":request,
            "ack_ns":response, "request_to_ack_ms":(response-request)/MS}


def classify(bins):
    if len(bins)!=2 or any(n<50 or tx<30 or rx<=0 for n,peak,tx,rx in bins):
        return "UNKNOWN"
    for ref,label in [(10,"LOW_BAND"),(48,"REFERENCE_BAND")]:
        if all(abs(p-ref)<=1 for _,p,_,_ in bins):
            return label
    return "OTHER_BAND"


def series(folder, w, port, live=False):
    prefix = "snapshot-" if live else ""
    streams = []
    for kind in ("source","ue"):
        dst = folder/(prefix+kind+".tsv")
        decode(folder/(kind+".pcap"), dst, True, live)
        streams.append(w.traffic(dst))
    (tx,flow),(rx,other) = streams
    require(flow==other and flow[0]==str(port), "Traffic flow mismatch")
    slots = w.load_slots(folder/(prefix+"du.log"))
    return slots, tx, rx


def measure(w, data, start, label):
    slots, tx, rx = data
    bins = [[n,p,x,y] for (n,p),x,y in zip(w.windows(slots,start),w.rates(tx,start),w.rates(rx,start))]
    band = classify(bins)
    if start<tx[0] or start+200*MS>tx[-1]:
        band = "UNKNOWN"
    print(label, band, bins)
    return dict(start_ns=start, band=band, bins=bins)
