"""Offline named-field comparison on the 102 previously screened transactions."""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_control_frames as frames
import r1_d4_codec as rc

check = frames.check
E = frames.wp.EVIDENCE
PIN = "db4558a7c5c8300c0de9a1e351095e05c354819006e5bb4754ea979ccee07e8e"


def digest(data):
    return sha256(data).hexdigest()


def prior(doc, folder=None):
    """Reconstruct the earlier report. Only the lab can check the complete manifest."""
    wp = json.loads((E / frames.RUNS[1][1]).read_bytes())
    values = wp["targets_pct_in_order"]
    schedules = {"run1": values, "run2": values, "pilot": [20, 100]}
    groups = {name: [[i, q, "BOTH_MATCH"] for i, q in enumerate(qs, 1)]
              for name, qs in schedules.items()}
    report = dict(columns=["position", "scheduled_maximum_pct", "comparison"], groups=groups)
    raw = (json.dumps(report, indent=2) + "\n").encode()
    expected = doc["reconstructed_entries"]
    check(doc["reported_manifest_sha256"] == PIN and digest(raw) == expected["report.json"],
          "Earlier report digest")
    check(doc["prior_audit_sha256"] == frames.read("d3_archive_20261221")["reported_manifest_sha256"],
          "Prior D3 link")
    check({k:len(v) for k,v in groups.items()} == doc["both_match"] ==
          {"run1":50,"run2":50,"pilot":2} and doc["matched_requests"] == 102 and
          doc["paired_acks_with_any_reference"] == 0 and
          doc["reference_octets"] == {"header":8,"message":79}, "Frame counts")
    check(Counter(str(q) for qs in schedules.values() for q in qs) == doc["counts_by_scheduled_pct"],
          "Quota counts")
    check(doc["wp2_review"] == wp["combined"]["verdicts"] and
          wp["audit"]["run1"]["verdict"] == "UNKNOWN" and
          doc["unknown_included"] == dict(run=1,attempt=wp["audit"]["attempt"],
                                          maximum_pct=values[wp["audit"]["attempt"]-1]) and
          doc["original_d3"] == frames.read("d3_pilot_20261219")["decision"] and
          doc["live_d4"] == "OPEN", "Review scope")
    if folder is not None:
        manifest = (folder/"frames.sha256").read_bytes()
        check(digest(manifest) == PIN, "Private frame manifest")
        names = ["environment.txt","tests.txt","previous.txt","report.json","summary.txt"]
        entries = {n:digest((folder/n).read_bytes()) for n in names}
        check(manifest == "".join(f"{h}  {n}\n" for n,h in entries.items()).encode(), "Private entries")
        check({k:entries[k] for k in names[1:]} == expected, "Reconstructed entries")
        head = (folder/names[0]).read_text().splitlines()[:4]
        check(head == [doc["commit"],doc["utc"],"Python "+doc["python"],
                       "TShark (Wireshark) "+doc["tshark"]+"."], "Previous environment")
    return groups


def payload(frame, link):
    """Extract one complete DATA user message. No search for reference bytes."""
    offset, proto = {1:(14,12),113:(16,14),276:(20,0)}.get(link,(0,0))
    check(offset and frame[proto:proto+2] == b"\x08\x00", "Expected Ethernet/SLL/SLL2 IPv4")
    ip = frame[offset:]
    check(len(ip) >= 20 and ip[0] >> 4 == 4 and ip[9] == 132, "Expected IPv4 SCTP")
    ihl = (ip[0] & 15)*4
    end = int.from_bytes(ip[2:4],"big")
    check(20 <= ihl <= end-12 and end <= len(ip) and
          not int.from_bytes(ip[6:8],"big") & 0x3fff, "Truncated or fragmented IP")
    pos = ihl + 12
    found = []
    while pos < end:
        check(pos + 4 <= end, "Short chunk")
        kind, flags, size = struct.unpack_from("!BBH",ip,pos)
        padded = (size + 3) & ~3
        check(size >= 4 and pos + padded <= end and kind != 64, "Unsupported SCTP chunk")
        if kind == 0:
            check(size > 16 and flags & 3 == 3, "Incomplete DATA")
            found.append(ip[pos+16:pos+size])
        pos += padded
    check(len(found) == 1, "Expected one DATA chunk")
    return found[0]


def ies(value, request, requestor):
    kind, body = value
    label, content = body["value"]
    expected = (("initiatingMessage","RICcontrolRequest") if request else
                ("successfulOutcome","RICcontrolAcknowledge"))
    check((kind,label) == expected and body["procedureCode"] == 4, "Control type")
    fields = {}
    for item in content["protocolIEs"]:
        key = item["id"]
        check(key not in fields, "Duplicate IE")
        fields[key] = item["value"]
    check(fields.get(29) == ("RICrequestID",{"ricRequestorID":requestor,"ricInstanceID":0})
          and fields.get(5) == ("RANfunctionID",3), "Control identity")
    if not request:
        check(22 not in fields and 23 not in fields, "Command field in ACK")
        return
    check(fields[22][0] == "RICcontrolHeader" and fields[23][0] == "RICcontrolMessage",
          "Field labels")
    return fields[22][1],fields[23][1]


def outer(data, request, requestor):
    from pycrate_asn1dir.E2AP import E2AP_PDU_Descriptions
    from pycrate_core.charpy import Charpy
    obj = E2AP_PDU_Descriptions.E2AP_PDU
    cursor = Charpy(data)
    obj.from_aper(cursor)
    check(cursor.len_bit() == 0, "Trailing E2AP bytes")
    return ies(obj.get_val(),request,requestor)


def schema(lib):
    import asn1tools
    pins = dict(frames.read("d4_codec_20261220")["packages"], pycrate="0.8.1")
    check(all(version(k)==v for k,v in pins.items()), "Codec versions")
    sources = [rc.pre.pinned(lib/name,pin).decode() for name,pin in rc.PINS.items()
               if name.endswith(".asn")]
    check(len(sources)==2,"Expected two schemas")
    return asn1tools.compile_string("\n".join(sources)+"\n", "per")


def decode_pair(codec, refs, request, ack, requestor, target):
    header, message = outer(request,True,requestor)
    outer(ack,False,requestor)
    header_pin, grid = refs
    check(len(header)==8 and digest(header)==header_pin, "Header digest")
    check(len(message)==79 and grid.get(digest(message))==target, "Message digest")
    rc.decoded(codec,rc.HEADER,header,rc.EXPECTED)
    tree = codec.decode(rc.MESSAGE,message,check_constraints=True)
    check(codec.encode(rc.MESSAGE,tree,check_constraints=True)==message, "Message round trip")
    ratios = rc.pre.ratios(tree)
    check(ratios == [0,target,0], "Decoded ratios")
    return ratios


def audit(base, lib, expected):
    codec,refs = schema(lib),frames.references()
    results = {}

    def visit(group,path,pairs,data):
        with path.open("rb") as stream:
            header = stream.read(24)
        order = frames.FORMATS[header[:4]][0]
        link = struct.unpack_from(order+"I",header,20)[0] & 0xffff
        rows = []
        for i,((req,ack),_,q) in enumerate(pairs,1):
            requestor = 1 if group == "pilot" else i
            try:
                ratios = decode_pair(codec,refs,payload(data[req],link),payload(data[ack],link),
                                     requestor,q)
            except Exception as exc:
                raise ValueError(f"Unresolved {group} pair {i}, {type(exc).__name__}. "
                                 "Review privately. No aggregate verdict.") from None
            rows.append([i,q,*ratios])
        results[group] = rows

    check(frames.audit(base,visit) == expected, "Frame replay differs")
    check(set(results) == set(expected) and all(len(results[k]) == len(expected[k]) for k in expected),
          "Missing group or pair")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab",nargs=3,metavar=("BASE","LIB","OUTPUT"),type=Path)
    args = parser.parse_args()
    doc = frames.read("control_frames_20261221")
    if not args.lab:
        prior(doc)
        print("Reconstructed 102 frame outcomes from the reported totals and schedules. No captures read.")
    else:
        base,lib,out = args.lab
        expected = prior(doc,base/"r1-control-frames-UCOjAY")
        print("Earlier frame manifest and five laptop files matched.")
        results = audit(base,lib,expected)
        with out.open("x") as stream:
            json.dump(dict(columns=["position","scheduled","minimum","maximum","dedicated"],
                           groups=results),stream,indent=2)
            stream.write("\n")
        for name,rows in results.items():
            print(name, len(rows), "named field matches | decoded maximum counts",
                  dict(sorted(Counter(row[3] for row in rows).items())))
        print("Style 2, action 6, F1AP ID 0. Request and ACK identifiers matched.")
        print("Offline decoding only. Original proposals, authority and radio effects require separate evidence.")
