"""Public evidence linkage and optional read-only replay of three historical archives."""
import argparse
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_control_fields as fields
from wp3_deployment_review import verified

E, check, digest = fields.E, fields.check, fields.digest
PIN = "df3b3c5efee8deada9361095b1d7582ba9a9c03f14d769ed3a68dc6dda104bfc"
FIELD_PIN = "5aed50a9da8ef4fa95256dc205f244bd8fe07f23439c5a91d7c038eb8be24f7b"
META = E / "wp3_byte_handoff_laptop_20261223.json"
REPORT = E / "wp3_writer_authority_20261223.json"


def reconstruct(meta, data):
    c = meta["codec"]
    env = (f"{meta['commit']}\n{meta['utc']}\nPython {meta['python']} SQLite {meta['sqlite']}\n"
           f"cryptography {meta['cryptography']}\n")
    env += "".join(f"{k} {c[k]}\n" for k in ("asn1tools", "bitstruct", "pyparsing"))
    names = meta["test_names"]
    check(len(set(names)) == len(names) == meta["tests_passed"] == 9, "Test count")
    tests = "".join(f"{n} (__main__.ByteHandoff.{n}) ... ok\n" for n in names)
    tests += f"\n{'-'*70}\nRan 9 tests in {meta['test_seconds']:.3f}s\n\nOK\n"
    files = {"environment.txt": env.encode(), "tests.txt": tests.encode(),
             "handoff.json": data, "encoder.json": data,
             "summary.txt": ("\n".join(meta["summary_lines"])+"\n").encode()}
    hashes = {k: digest(v) for k,v in files.items()}
    listing = "".join(f"{h}  {k}\n" for k,h in hashes.items()).encode()
    check(hashes == meta["reconstructed_entries"] and
          digest(listing) == meta["reported_manifest_sha256"] == PIN, "Handoff manifest")
    return {**files, "handoff.sha256": listing}


def handoff(folder=None):
    meta = json.loads(META.read_bytes())
    check(meta["reference"] == "wp3_byte_handoff_20261222.json", "Handoff reference")
    data = (E / meta["reference"]).read_bytes()
    files = reconstruct(meta, data)
    if folder is not None:
        for name, content in files.items():
            check(verified(folder/name, digest(content)) == content, "Original handoff file")
    doc = json.loads(data)
    check(meta["sequential_attempts"] == doc["sequential_attempts"] == len(doc["rows"]) == 51
          and meta["added_receipts"] == doc["outcomes"]["RECORDED"] == 5
          and meta["unchanged"] == 46
          and meta["separate_two_worker_receipts"] == doc["concurrent_pair"]["reopened_receipts"] == 1
          and meta["new_radio_trials"] == doc["e2ap_requests"] == 0
          and meta["G2"] == meta["live_d4"] == "OPEN", "Scope")
    refs = {r["quota"]:(r["header_sha256"],r["message_sha256"]) for r in doc["reopened_clean_receipts"]}
    check(len(doc["reopened_clean_receipts"]) == len(set(refs.values())) == 5
          and set(refs) == {20,35,50,75,100}, "Clean receipts")
    return refs


def public_rows(refs):
    # The earlier decoder required these identifiers on both request and ACK.
    # The public CSV-equivalent stores ratios, so mark this as a reconstruction.
    verified(HERE/"r1_control_fields.py", "36cc583255b4dd4a781f011298ec259a895709ee35bfdc4b055478e37b554dee")
    doc = fields.frames.read("control_fields_20261221")
    folder = E/"control_fields_reconstructed"
    listing = verified(folder/"fields.sha256", FIELD_PIN)
    hashes = doc["reconstructed_entries"]
    check("".join(f"{v}  {n}\n" for n,v in hashes.items()).encode() == listing
          and doc["reported_manifest_sha256"] == FIELD_PIN, "Named fields")
    values = json.loads(verified(folder/"fields.json", hashes["fields.json"]))
    header, grid = fields.frames.references()
    check(all(h == header and grid[b] == q for q,(h,b) in refs.items()), "Reference digests")
    groups = fields.prior(fields.frames.read("control_frames_20261221"))
    check(set(values["groups"]) == set(groups), "Archive groups")
    rows = []
    for group, schedule in groups.items():
        check(values["groups"][group] == [[i,q,0,q,0] for i,q,_ in schedule], "Field order")
        for i,q,_ in schedule:
            rows.append((group, i, 1 if group == "pilot" else i, 0, 3, *refs[q]))
    return rows


def counts(keys):
    sizes = Counter(keys)
    histogram = Counter(sizes.values())
    return dict(distinct=len(sizes), singleton_requests=histogram[1],
                requests_in_repeated_groups=sum(sizes.values())-histogram[1],
                groups_by_size={str(k):v for k,v in sorted(histogram.items())})


def compare(rows, expected):
    check(rows == expected, "Per-position identity or byte mismatch")
    return grouping(rows)


def grouping(rows):
    check(len(rows) == 102, "Expected all three groups")
    # Omit row position from every key so it cannot force uniqueness.
    return dict(requests=len(rows),
                bytes_only=counts(r[5:] for r in rows),
                request_ids=counts(r[2:5] for r in rows),
                request_ids_and_bytes=counts(r[2:] for r in rows),
                archive_and_request_ids=counts((r[0],*r[2:5]) for r in rows),
                archive_request_ids_and_bytes=counts((r[0],*r[2:]) for r in rows))


def extract(data, request):
    from pycrate_asn1dir.E2AP import E2AP_PDU_Descriptions
    from pycrate_core.charpy import Charpy
    obj = E2AP_PDU_Descriptions.E2AP_PDU
    cursor = Charpy(data)
    obj.from_aper(cursor)
    check(cursor.len_bit() == 0, "Trailing E2AP data")
    value = obj.get_val()
    ies = {item["id"]:item["value"][1] for item in value[1]["value"][1]["protocolIEs"]}
    ids = (ies[29]["ricRequestorID"], ies[29]["ricInstanceID"], ies[5])
    # Reuse the original checks for repeated IEs, types, function and instance.
    return ids, fields.ies(value, request, ids[0])


def replay(base, refs):
    """Recheck actual archived IEs with the same request/ACK predicates, without dispatch."""
    check(version("pycrate") == "0.8.1", "Expected pycrate 0.8.1")
    rows = []
    def visit(group, path, pairs, data):
        with path.open("rb") as stream:
            header = stream.read(24)
        order = fields.frames.FORMATS[header[:4]][0]
        link = struct.unpack_from(order+"I", header, 20)[0] & 0xffff
        for i, ((req,ack),_,q) in enumerate(pairs, 1):
            ids, (h,b) = extract(fields.payload(data[req],link), True)
            response, _ = extract(fields.payload(data[ack],link), False)
            check(ids == response, "Request and ACK differ")
            pair = (digest(h),digest(b))
            check((len(h),len(b)) == (8,79) and pair == refs[q], "Received IE mismatch")
            rows.append((group,i,*ids,*pair))
    check(fields.frames.audit(base, visit) == fields.prior(fields.frames.read("control_frames_20261221")),
          "Frame audit")
    return rows


def assessment(refs):
    rows = public_rows(refs)
    deployment = json.loads((E/"wp3_deployment_20261218.json").read_bytes())
    check(deployment["wp2_runs"] == [dict(run=i,status="VERIFIED_SUBSET",writer="WP2_DIRECT")
                                    for i in (1,2)], "WP2 writer")
    check(all(deployment[k]=="UNVERIFIED" for k in
              ("restricted_adapter","exclusive_writer","credential_isolation")), "Deployment scope")
    return dict(source="Reconstructed from the earlier named-field checks and schedules. No capture access.",
                handoff_manifest_sha256=PIN, fields_manifest_sha256=FIELD_PIN,
                request_ids=["ricRequestorID","ricInstanceID","RANfunctionID"],
                bytes_compared=["RICcontrolHeader SHA-256","RICcontrolMessage SHA-256"],
                archive_labels=["run1","run2","pilot"], grouping=grouping(rows),
                wp2_writer="WP2_DIRECT", historical_approval_link="UNESTABLISHED",
                restricted_adapter="UNVERIFIED", exclusive_writer="UNVERIFIED",
                credential_isolation="UNVERIFIED", new_trials=0, G2="OPEN")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--handoff",type=Path)
    p.add_argument("--archives",type=Path)
    p.add_argument("--output",type=Path)
    args = p.parse_args()
    refs = handoff(args.handoff)
    print("Laptop handoff manifest reconstructed. Both reports match the public reference.")
    if args.handoff:
        print("Original handoff manifest and five files matched.")
    report = assessment(refs)
    check(report == json.loads(REPORT.read_bytes()), "Public projection")
    if args.archives:
        result = compare(replay(args.archives,refs),public_rows(refs))
        check(result == report["grouping"], "Archive comparison")
        report["source"] = "Laptop replay of three archived captures with paired request and ACK checks."
        print("All 102 request/ACK pairs checked against the projected IDs and byte digests.")
    else:
        print("Public reconstruction only. No packet captures accessed.")
    for key,row in report["grouping"].items():
        if key != "requests":
            print(key, "distinct", row["distinct"], "requests sharing a key", row["requests_in_repeated_groups"])
    print("Historical approval link UNESTABLISHED. Exclusive writer UNVERIFIED. G2 OPEN.")
    if args.output:
        with args.output.open("x") as out:
            print(json.dumps(report,indent=2),file=out)
