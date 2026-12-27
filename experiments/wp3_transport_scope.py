"""Compare archive labels with transport fields in already paired historical records."""
import argparse
from itertools import groupby
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_writer_authority as prior

fields = prior.fields
frames = fields.frames
check, digest = prior.check, prior.digest
META = prior.E / "wp3_writer_authority_laptop_20261223.json"
PIN = "64a235de4be083e17b85f1f403b9e21e7701a7db26406982fd76d75daaf3395a"


def reconstruct(doc):
    def lines(name):
        return ("\n".join(doc[name])+"\n").encode()

    def encoded(name):
        return (json.dumps(doc[name], indent=2)+"\n").encode()

    files = {"environment.txt":lines("environment"), "tests.txt":lines("tests"),
             "archives.json":encoded("archives"), "summary.txt":lines("summary"),
             "roles.json":encoded("service_sample")}
    hashes = {n:digest(b) for n,b in files.items()}
    listing = "".join(f"{h}  {n}\n" for n,h in hashes.items()).encode()
    check(hashes == doc["reconstructed_entries"] and
          digest(listing) == doc["reported_manifest_sha256"] == PIN, "Writer manifest")
    check([doc["commit"],doc["utc"]] == doc["environment"][:2]
          and doc["original_handoff_files_matched"] == 5 and doc["tests_passed"] == 12
          and doc["synthetic_negative_controls"] == 3, "Receipt metadata")
    return {**files,"authority.sha256":listing}


def receipt(folder=None):
    doc = json.loads(META.read_bytes())
    files = reconstruct(doc)
    refs = prior.handoff()
    projected = prior.assessment(refs)
    check(projected == json.loads(prior.REPORT.read_bytes()), "Projection")
    projected["source"] = "Laptop replay of three archived captures with paired request and ACK checks."
    check(doc["archives"] == projected, "Laptop grouping")
    roles = doc["service_sample"]
    check(roles["daemon_view_euid_overlap"] == "YES" and
          all(roles[k]=="UNVERIFIED" for k in ("writer_identity","restricted_adapter",
              "exclusive_writer","credential_isolation")), "Service sample scope")
    if folder is not None:
        for name, data in files.items():
            check(prior.verified(folder/name,digest(data)) == data, "Original file")
    return prior.public_rows(refs)


def transport(blob, link):
    # Validate link type, IPv4 protocol, fragment flags, lengths and a single complete DATA.
    fields.payload(blob, link)
    start = {1:14, 113:16, 276:20}[link]
    offset = start + 4*(blob[start] & 15)
    src, dst = blob[start+12:start+16], blob[start+16:start+20]
    sport, dport, tag = struct.unpack_from("!HHI", blob, offset)
    check(sport and dport and tag, "Incomplete transport fields")
    return (src,sport),(dst,dport),tag


def context(request, ack, link):
    a,b,fwd = transport(request, link)
    c,d,rev = transport(ack, link)
    check(a==d and b==c and a!=b, "Response endpoints do not reverse")
    return a,b,fwd,rev


def partition(keys):
    # First occurrence labels preserve equality only. Never release the source tuples.
    labels = {}
    return [labels.setdefault(key,len(labels)+1) for key in keys]


def results(rows, contexts):
    check(len(rows)==len(contexts)==102, "Expected all 102 controls")
    ids = [r[2:5] for r in rows]
    full = [r[2:] for r in rows]
    out = {"ids_only":prior.counts(ids), "ids_and_bytes":prior.counts(full)}
    for name,keys in (("endpoints", [c[:2] for c in contexts]),
                      ("request_direction", [c[:3] for c in contexts]),
                      ("ack_direction", [(c[0],c[1],c[3]) for c in contexts]),
                      ("both_directions", contexts)):
        labels = partition(keys)
        out[name] = dict(context_count=len(set(labels)),
                         spans=[[label,len(list(seq))] for label,seq in groupby(labels)],
                         with_ids=prior.counts(zip(labels,ids,strict=True)),
                         with_ids_and_bytes=prior.counts(zip(labels,full,strict=True)))
    return dict(scope="Retrospective grouping of paired frames. No new dispatch or live identity claim.",
                order=["run1 (50)","run2 (50)","pilot (2)"], prior_manifest_sha256=PIN,
                grouping=out, writer_authority="UNVERIFIED", G2="OPEN")


def replay(base, rows):
    contexts, positions = [], []
    def visit(group,path,pairs,data):
        with path.open("rb") as stream:
            header = stream.read(24)
        order = frames.FORMATS[header[:4]][0]
        link = struct.unpack_from(order+"I",header,20)[0] & 0xffff
        for i,((req,ack),_,q) in enumerate(pairs,1):
            positions.append([group,i,q])
            contexts.append(context(data[req],data[ack],link))

    # The existing reader checks the frozen frame numbers, timestamps, IDs, and
    # function and instance on both directions, plus ordered request digest hits.
    expected = fields.prior(frames.read("control_frames_20261221"))
    check(frames.audit(base,visit)==expected, "Historical frame or byte check")
    check(positions==[[g,i,q] for g,items in expected.items() for i,q,_ in items], "Order")
    return results(rows,contexts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--authority",type=Path)
    p.add_argument("--archives",type=Path)
    p.add_argument("--output",type=Path)
    args = p.parse_args()
    if bool(args.archives) != bool(args.output):
        p.error("Use --archives and --output together")
    rows = receipt(args.authority)
    print("Writer manifest reconstructed. All five grouping results match the laptop review.")
    if args.authority:
        print("Original authority manifest and five files matched.")
    if args.archives:
        data = replay(args.archives,rows)
        with args.output.open("x") as stream:
            print(json.dumps(data,indent=2),file=stream)
        print("102 paired controls in order run1, run2, pilot. Context spans [label, count].")
        for key,row in data["grouping"].items():
            if "with_ids" in row:
                print(key, "contexts",row["context_count"],"spans",json.dumps(row["spans"]))
                for which in ("with_ids","with_ids_and_bytes"):
                    print(" ",which,json.dumps(row[which]))
            else:
                print(key,json.dumps(row))
        print("Frame grouping only. Writer authority UNVERIFIED. Live D4 and G2 OPEN.")
    else:
        print("Public receipt only. No transport fields read.")
