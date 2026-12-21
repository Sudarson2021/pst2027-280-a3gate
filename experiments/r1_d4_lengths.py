"""Compare quota INTEGER lengths in two existing synthetic message series."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d4_native as native

c, previous, require = native.c, native.previous, native.require
ROOT = HERE.parent / "evidence"
REPORT = ROOT / "r1_d4_lengths_20261221.json"
LAPTOP = ROOT / "r1_d4_native_laptop_20261221.json"


def archive():
    laptop = json.loads(LAPTOP.read_bytes())
    ref = json.loads(c.pre.pinned(native.REF, laptop["reference_sha256"]))
    for key in ("packages", "native_ratios_matched", "header_bytes_matched",
                "identical_message_bytes", "native_message_lengths",
                "pycrate_return_matches", "asn1tools_return", "fresh_pycrate_20"):
        require(laptop[key] == ref[key], key)
    return ref


def spans(node, bit=0):
    # Walk pycrate 0.8.1's structured aligned-PER trace. Only the short
    # determinant form and an optional one-octet integer occur on this grid.
    children = getattr(node, "_content", ())
    if node._name == "valueInt":
        names = [p._name for p in children]
        require(names in (["P", "C_form", "C"], ["P", "C_form", "C", "V"]), "trace")
        pad, form, count = children[:3]
        bit += pad.get_bl()
        width = count.get_val()
        require(bit % 8 == 0 and form.get_val() == 0 and form.get_bl() == 1
                and count.get_bl() == 7 and width == len(children) - 3, "determinant")
        if width:
            require(children[-1].get_bl() == 8, "content")
        yield bit // 8, width
        return
    for child in children:
        yield from spans(child, bit)
        bit += child.get_bl()


def split(data, fields, ratios):
    """Keep the four intervening byte segments distinct, including padding."""
    require(len(fields) == len(ratios) == 3, "field count")
    end, parts, widths = 0, [], []
    for (start, size), value in zip(fields, ratios):
        require(end <= start and start + 1 + size <= len(data), "field offset")
        require(size in (0, 1) and data[start] == size, "length byte")
        parts.append(data[end:start])
        end = start + 1 + size
        require(int.from_bytes(data[start + 1:end], "big", signed=True) == value,
                "content value")
        widths.append(size)
    parts.append(data[end:])
    return widths, parts


def trace(obj, data, expected, ratios):
    from pycrate_core.charpy import Charpy
    cursor = Charpy(data)
    obj.from_aper_ws(cursor)
    require(cursor.len_bit() == 0 and obj._struct.get_bl() == len(data) * 8, "consumption")
    require(obj.get_val() == expected and c.pre.ratios(obj.get_val()) == ratios, "structure")
    return split(data, list(spans(obj._struct)), ratios)


def compare(left, right, ratios, delta):
    a, left_parts = left
    b, right_parts = right
    require(left_parts == right_parts, "outside integer fields")
    require(a == [1, 1, 1] and b == [int(r != 0) for r in ratios], "field widths")
    require(sum(a) - sum(b) == delta, "unexplained length")


def run(lib, binary):
    ref = archive()
    for key, pin in ref["packages"].items():
        require(version(key) == pin, key)
    src = json.loads(c.pre.pinned(c.REFERENCE, previous.PIN))
    c.verify(src)
    rows = []
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        codec = c.setup(lib, tmp)
        obj = previous.compile_second(tmp).E2SM_RC_ControlMessage
        inputs = []
        for q, low, high, dedicated, size, digest in src["sweep"]:
            header, msg, ratios = c.exercise(*codec, [0, q, 0])
            previous.join(header, src["header_bytes"], src["header_sha256"])
            previous.join(msg, size, digest)
            require(ratios == [low, high, dedicated], "original")
            inputs.append((q, header, msg, ratios))
        wire = b"".join(h + m for _, h, m, _ in inputs)
        output = json.loads(subprocess.run([binary.resolve()], input=wire, check=True,
                                            stdout=subprocess.PIPE, timeout=60).stdout)
        for (q, h, m, ratios), (head, body), row in zip(inputs, output, ref["sweep"], strict=True):
            require(row[:2] == [q, ratios[1]] and bytes.fromhex(head["encoded"]) == h, "join")
            require(native.native_ratios(body["value"]) == ratios, "native")
            returned = bytes.fromhex(body["encoded"])
            previous.join(returned, row[2], row[5])
            tree = codec[2].decode(c.MESSAGE, m, check_constraints=True)
            left = trace(obj, m, tree, ratios)
            right = trace(obj, returned, tree, ratios)
            compare(left, right, ratios, len(m) - len(returned))
            rows.append([q, ratios[1], left[0], right[0], len(m), len(returned)])
    return dict(scope="Offline synthetic APER traces on the original proposal grid",
                packages=ref["packages"], ocudu_commit=ref["ocudu_commit"],
                asn1tools_report_sha256=previous.PIN,
                native_report_sha256=json.loads(LAPTOP.read_bytes())["reference_sha256"],
                parameter_ids=[11, 12, 13], pairs=len(rows),
                zero_fields=sum(3 - sum(r[3]) for r in rows),
                positive_fields=sum(sum(r[3]) for r in rows),
                total_length_difference=sum(r[4] - r[5] for r in rows),
                outside_segments_matched=len(rows),
                columns=["proposal", "effective_maximum", "asn1tools_content_octets",
                         "ocudu_content_octets", "asn1tools_message_octets", "ocudu_message_octets"],
                sweep=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("lib", "binary", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    report = run(args.lib, args.binary)
    with args.output.open("x") as stream:
        for k, v in report.items():
            if k != "sweep":
                print(k, v)
        meta = {k: v for k, v in report.items() if k != "sweep"}
        text = json.dumps(meta, indent=2)[:-2] + ",\n"
        stream.write(text + '  "sweep": [\n' + ",\n".join("    " + json.dumps(row)
                     for row in report["sweep"]) + "\n  ]\n}\n")
    require(report == json.loads(REPORT.read_bytes()), "reference audit")
    print("Reference matched. Same synthetic inputs. Live D4 remains open.")
