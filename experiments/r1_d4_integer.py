"""Offline D4 reference for a short, unconstrained aligned-PER INTEGER.

Compare archived content widths, with an optional fresh primitive encoding
check. No E2 messages are generated here. Python 3.12 standard library by default.
"""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "evidence"
REF = E / "r1_d4_integer_20261221.json"
CONTROLS = (-129, -128, -1, 127, 128, 255, 256)
NAMES = ("environment.txt", "tests.txt", "lengths.json", "summary.txt")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def integer(value):
    # X.691 (2021) 11.4, 11.8, 11.9.3.6 and 13.2.4/6. A signed
    # representation needs a leading bit, including for zero. Short form only.
    check(type(value) is int, "integer required")
    for width in range(1, 128):
        limit = 1 << (8 * width - 1)
        if -limit <= value < limit:
            return bytes([width]) + value.to_bytes(width, "big", signed=True)
    raise ValueError("outside short length scope")


def manifest(meta, prior=None):
    entries = meta["reconstructed_entries"]
    check(set(entries) == set(NAMES), "manifest names")
    raw = "".join(f"{entries[name]}  {name}\n" for name in NAMES).encode()
    check(digest(raw) == meta["reported_manifest_sha256"], "manifest digest")
    if prior is not None:
        check((prior / "lengths.sha256").read_bytes() == raw, "original manifest")
        for name in NAMES:
            check(digest((prior / name).read_bytes()) == entries[name], name)
    return entries["lengths.json"]


def load(name, pin=None):
    data = (E / ("r1_d4_" + name + ".json")).read_bytes()
    if pin:
        check(digest(data) == pin, name)
    return json.loads(data)


def count(rows):
    rows = list(rows)
    fields = [field for row in rows for field in row]
    return dict(messages=len(rows), fields=len(fields),
                zero_values=sum(v == 0 for v, _, _ in fields),
                asn1tools_width_matches=sum(a == integer(v)[0] for v, a, _ in fields),
                ocudu_width_matches=sum(b == integer(v)[0] for v, _, b in fields),
                ocudu_empty_zero_fields=sum(v == 0 and b == 0 for v, _, b in fields),
                ocudu_positive_width_matches=sum(v > 0 and b == integer(v)[0]
                                                 for v, _, b in fields))


def compare(source, native, trace):
    # Keep both proposal rows even when clamping yields an existing message.
    # Deduplicate each encoding by its own full-message digest and verify a
    # one-to-one correspondence between the two digest partitions.
    all_rows, distinct, reverse, effective = [], {}, {}, {}
    for q, left, right, row in zip(range(-1, 102), source, native, trace, strict=True):
        val = min(100, max(q, 0))
        check(left[:4] == [q, 0, val, 0] and right[:2] == row[:2] == [q, val], "pair")
        a, b = row[2:4]
        check(len(a) == len(b) == 3 and all(type(x) is int and x >= 0 for x in a + b),
              "width")
        check(row[4:] == [left[4], right[2]] and sum(a)-sum(b) == left[4]-right[2],
              "length accounting")
        fields = tuple(zip(left[1:4], a, b, strict=True))
        h, k = left[5], right[5]
        check(effective.setdefault(val, (h, k)) == (h, k), "split duplicate")
        check(reverse.setdefault(k, h) == h, "native digest group")
        check(distinct.setdefault(h, (k, fields)) == (k, fields), "input digest group")
        all_rows.append(fields)
    check(len(distinct) == len(reverse) == 101, "distinct count")
    return dict(proposals=count(all_rows), distinct=count(pair[1] for pair in distinct.values()))


def replay(prior=None):
    meta = load("lengths_laptop_20261221")
    trace = load("lengths_20261221", manifest(meta, prior))
    source = load("codec_20261220", trace["asn1tools_report_sha256"])
    native = load("native_20261220", trace["native_report_sha256"])
    check(meta["native_manifest_sha256"] ==
          load("native_laptop_20261221")["reported_manifest_sha256"], "prior build")
    for key in ("packages", "pairs", "zero_fields", "positive_fields",
                "total_length_difference", "outside_segments_matched"):
        check(trace[key] == meta[key], key)
    check(trace["parameter_ids"] == [11, 12, 13], "parameter order")
    result = compare(source["sweep"], native["sweep"], trace["sweep"])
    return dict(scope="Archived ratio widths versus a signed minimum-width reference",
                reference="ITU-T X.691 (02/2021) 11.4, 11.8, 11.9.3.6, 13.2.4 and 13.2.6(b)",
                lengths_sha256=meta["reconstructed_entries"]["lengths.json"],
                **result)


def primitives():
    # This independent exercise never touches the E2SM-RC schema or helper.
    import asn1tools
    from pycrate_asn1rt.asnobj_basic import INT
    packages = load("lengths_20261221")["packages"]
    for name, expected in packages.items():
        check(version(name) == expected, name)
    codec = asn1tools.compile_string("D4 DEFINITIONS ::= BEGIN Field ::= INTEGER END", "per")
    rows = []
    for v in (*range(101), *CONTROLS):
        obj = INT(name="Field")
        obj.set_val(v)
        left, right = codec.encode("Field", v), obj.to_aper()
        expected = integer(v)
        check(expected == left == right, f"primitive encoding for {v}")
        rows.append([v, expected.hex()])
    return dict(scope="Standalone INTEGER encodings on the development host",
                packages=packages, effective_values=101, additional_signed_controls=len(CONTROLS),
                matches_per_encoder=len(rows), columns=["integer", "length_and_content_hex"],
                matching_encodings=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", type=Path, help="Original laptop length audit directory")
    parser.add_argument("--codecs", action="store_true", help="Re-encode standalone INTEGER values")
    args = parser.parse_args()
    result = replay(args.prior)
    ref = json.loads(REF.read_bytes())
    check(result == ref["archive"], "archive reference")
    if args.prior:
        print("Laptop manifest and all four files matched.")
    print("Group | messages | fields | asn1tools matches | OCUDU matches | empty zero fields")
    for key in ("proposals", "distinct"):
        r = result[key]
        print(key, r["messages"], r["fields"], r["asn1tools_width_matches"],
              r["ocudu_width_matches"], r["ocudu_empty_zero_fields"], sep=" | ")
    if args.codecs:
        actual = primitives()
        check(actual == ref["standalone"], "primitive reference")
        print("Both primitive encoders matched 101 effective values and seven sign controls.")
    else:
        print("Used archived widths. Optional primitive encoders skipped.")
    print("PASS. Narrow integer comparison only. Live D4 remains open.")
