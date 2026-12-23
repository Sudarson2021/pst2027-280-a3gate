"""Digest comparison of the fixed synthetic Format 1 control message.

This small reference follows the root alternatives used by one v5.00 fixture.
No codec, upstream helper, header, E2AP, transport or private data is needed.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "evidence"
REF = E / "r1_d4_message_20261221.json"
FILES = ("environment.txt", "tests.txt", "summary.txt", "reference.sha256")
SCHEMA = "2f35d136d6b01b3c26c372388552653b6b3a36c0fb9bb4d4dd171344d14c3abc"


def check(condition, label):
    if not condition:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def read(name, pin=None):
    data = (E / f"r1_d4_{name}.json").read_bytes()
    if pin is not None:
        check(digest(data) == pin, name)
    return json.loads(data)


def laptop(meta, prior=None):
    entries = meta["reconstructed_entries"]
    check(set(entries) == set(FILES), "manifest names")
    manifest = "".join(f"{entries[k]}  {k}\n" for k in FILES).encode()
    check(digest(manifest) == meta["reported_manifest_sha256"], "manifest")
    if prior is not None:
        check((prior / "integer.sha256").read_bytes() == manifest, "private manifest")
        for k in FILES:
            check(digest((prior / k).read_bytes()) == entries[k], k)
    ref = read("integer_20261221", meta["reference_sha256"])
    line = f'{meta["reference_sha256"]}  {meta["reference"]}\n'
    check(digest(line.encode()) == entries["reference.sha256"], "reference entry")
    for group in ("proposals", "distinct"):
        check([ref["archive"][group][k] for k in meta["columns"]] == meta[group], group)
    for key in ("effective_values", "additional_signed_controls", "matches_per_encoder", "packages"):
        check(ref["standalone"][key] == meta[key], key)
    check(meta["prior_lengths_manifest_sha256"] ==
          read("lengths_laptop_20261221")["reported_manifest_sha256"], "prior link")
    return ref["archive"]["lengths_sha256"]


def fixed_bytes(maximum):
    # Reconstruct only the fixed artificial example. Widths and comparison
    # digests never enter the calculation. X.691 clauses 11, 13, 17, 19, 20, 23.
    check(type(maximum) is int and 0 <= maximum <= 100, "effective maximum")
    bits = []

    def put(value, width):
        check(0 <= value < (1 << width), "bit width")
        bits.extend(f"{value:0{width}b}")

    def align():
        bits.extend("0" * (-len(bits) % 8))

    def sequence_of(count, lower):
        # Root sizes 0..65535 for ranP-List and 1..65535 within the tree.
        align()
        put(count - lower, 16)

    def structure(items):
        put(0, 1)  # no extension
        put(1, 1)  # optional parameter sequence present
        sequence_of(len(items), 1)
        for item in items:
            parameter(*item)

    def parameter(identifier, choice, value):
        # Item extension and ID extension absent. The ID offset fits in
        # one octet. Its length lies in 1..4, represented by two bits.
        check(1 <= identifier <= 13, "fixture ID")
        put(0, 1)
        put(0, 1)
        put(0, 2)
        align()
        put(identifier - 1, 8)
        put(0, 1)  # ValueType root choice
        put({"int": 1, "octets": 1, "structure": 2, "list": 3}[choice], 2)
        put(0, 1)  # selected sequence has no extension
        if choice == "list":
            put(0, 1)  # LIST extension absent
            sequence_of(1, 1)
            structure(value)
        elif choice == "structure":
            structure(value)
        else:
            put(1, 1)  # ElementFalse optional value present
            put(0, 1)  # Value root choice
            # Root order is Boolean, Int, Real, BitS, OctS, PrintableString.
            put(1 if choice == "int" else 4, 3)
            align()
            # Short determinant and contents. All fixture integers fit
            # in one signed octet, including zero.
            data = value.to_bytes(1, "big", signed=True) if choice == "int" else value
            put(len(data), 8)
            for octet in data:
                put(octet, 8)

    # Fixed identifiers and OCTET STRING values from the synthetic helper
    # dictionary. No byte prefixes are copied from either encoded message.
    slice_id = [(9, "octets", bytes([1])), (10, "octets", bytes([0, 0, 1]))]
    member = [(7, "octets", bytes([0, 241, 16])), (8, "structure", slice_id)]
    policy = [(5, "list", [(6, "structure", member)])]
    group = [(3, "structure", policy), (11, "int", 0),
             (12, "int", maximum), (13, "int", 0)]
    put(0, 1)  # ControlMessage extension absent
    put(0, 1)  # only one root format
    put(0, 1)  # Format1 extension absent
    sequence_of(1, 0)
    parameter(1, "list", [(2, "structure", group)])
    align()
    length = len(bits) // 8
    return int("".join(bits), 2).to_bytes(length, "big")


def reference(maximum):
    data = fixed_bytes(maximum)
    return len(data), digest(data)


def compare(left, right, widths):
    # Compare each stream independently to the fixed reference. A different
    # archived digest is an observation. The caller separately pins both files.
    unique = {}
    rows = []
    for q, a, b, t in zip(range(-1, 102), left, right, widths, strict=True):
        effective = min(100, max(q, 0))
        check(a[:4] == [q, 0, effective, 0] and b[:2] == t[:2] == [q, effective],
              "proposal or effective quota")
        check(t[4:] == [a[4], b[2]], "archive length")
        length, sha = reference(effective)
        record = (length, sha, (a[4], a[5]) == (length, sha),
                  (b[2], b[5]) == (length, sha), a[5], b[5])
        check(unique.setdefault(effective, record) == record, "inconsistent duplicate")
        rows.append(record)
    distinct = list(unique.values())
    for column in (1, 4, 5):
        check(len({row[column] for row in distinct}) == 101, "unexpected equivalence")
    counts = {}
    for label, group in (("proposals", rows), ("distinct", distinct)):
        counts[label] = dict(messages=len(group), asn1tools_matches=sum(r[2] for r in group),
                             ocudu_matches=sum(r[3] for r in group))
    return counts, [[v, *r[:4]] for v, r in unique.items()]


def run(prior=None):
    lengths_pin = laptop(read("integer_laptop_20261221"), prior)
    trace = read("lengths_20261221", lengths_pin)
    first = read("codec_20261220", trace["asn1tools_report_sha256"])
    second = read("native_20261220", trace["native_report_sha256"])
    check(first["source_sha256"]["asn1/e2sm-rc-v5.00.asn"] == SCHEMA, "schema")
    counts, rows = compare(first["sweep"], second["sweep"], trace["sweep"])
    return dict(scope="Retrospective digest comparison for one synthetic E2SM-RC ControlMessage tree",
                exclusions=["ControlHeader", "E2AP", "DU execution", "radio effect"],
                schema_sha256=SCHEMA, lengths_sha256=lengths_pin,
                asn1tools_report_sha256=trace["asn1tools_report_sha256"],
                ocudu_report_sha256=trace["native_report_sha256"],
                counts=counts, columns=["effective_maximum", "reference_octets", "reference_sha256",
                                        "asn1tools_match", "ocudu_match"], rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", type=Path, help="Original laptop integer audit")
    parser.add_argument("--output", type=Path, help="New file for the reproduced report")
    args = parser.parse_args()
    result = run(args.prior)
    if args.output:
        with args.output.open("x") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    if args.prior:
        print("Laptop integer manifest and four files matched.")
    for name, counts in result["counts"].items():
        print(name, counts)
    check(result == json.loads(REF.read_bytes()), "whole-message report")
    print("PASS. Fixed synthetic message only. No certification or live D4 result.")
