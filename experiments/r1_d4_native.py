"""Pinned synthetic E2SM-RC codec comparison. No E2AP or radio transport."""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d4_decode as previous

c = previous.first
require = c.require
REF = HERE.parent / "evidence/r1_d4_native_20261220.json"
OCUDU = "050a2bb72e1d794cd60570d809987c1fcda3e54b"
DECODE = "787dd281207c6350f3e2bc5035e8cde3aadfa34763a1410b532481534c870311"


def laptop(folder=None):
    audit = json.loads((REF.parent / "r1_d4_decode_laptop_20261220.json").read_bytes())
    entries = audit["reconstructed_entries"]
    names = ("environment.txt", "tests.txt", "decode.json", "summary.txt")
    manifest = "".join(f"{entries[name]}  {name}\n" for name in names).encode()
    require(entries["decode.json"] == DECODE, "decode digest")
    require(sha256(manifest).hexdigest() == audit["reported_manifest_sha256"], "manifest")
    if folder is not None:
        require((folder / "decode.sha256").read_bytes() == manifest, "private manifest")
        for name in names:
            c.pre.pinned(folder / name, entries[name])
        print("Prior laptop manifest and four files matched.")


def fresh_encoder(lib, tmp):
    # No pycrate decode precedes this call. Supply the original helper dictionary.
    method, encoder, _ = c.setup(lib, tmp)
    tree = method(SimpleNamespace(e2sm_rc_compiler=encoder), "synthetic", 0, 0, 20, 0)
    require(c.pre.ratios(tree) == [0, 20, 0], "fresh dictionary")
    obj = previous.compile_second(tmp).E2SM_RC_ControlMessage
    try:
        result = obj.to_aper(tree)
    except IndexError:
        return "INDEX_ERROR"
    return "EQUAL" if result == encoder.pack_ric_control_msg(tree) else "DIFFERENT"


def native_ratios(tree):
    values = {}

    def visit(node):
        if isinstance(node, list):
            for value in node:
                visit(value)
        if isinstance(node, dict):
            key = node.get("ranParameter-ID")
            if key in (11, 12, 13):
                body = node["ranParameter-valueType"]["ranP-Choice-ElementFalse"]
                value = body["ranParameter-value"]["valueInt"]
                require(key not in values and type(value) is int, "ambiguous ratio")
                values[key] = value
            for value in node.values():
                visit(value)
    visit(tree)
    require(set(values) == {11, 12, 13}, "missing ratios")
    return [values[k] for k in (11, 12, 13)]


def read_back(codec, payload, expected):
    try:
        value = codec.decode(c.MESSAGE, payload, check_constraints=True)
    except ValueError as exc:
        if str(exc) != "negative shift count":
            raise
        return "VALUE_ERROR_NEGATIVE_SHIFT"
    return "MATCH" if value == expected else "DIFFERENT"


def run(lib, binary):
    from pycrate_core.charpy import Charpy
    src = json.loads(c.pre.pinned(c.REFERENCE, previous.PIN))
    c.verify(src)
    ref = json.loads(c.pre.pinned(previous.REF, DECODE))
    for key, pinned in ref["packages"].items():
        require(version(key) == pinned, key)
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        original = c.setup(lib, tmp)
        other = previous.compile_second(tmp)
        inputs = []
        for q, low, high, dedicated, size, digest in src["sweep"]:
            header, msg, ratios = c.exercise(*original, [0, q, 0])
            previous.join(header, src["header_bytes"], src["header_sha256"])
            previous.join(msg, size, digest)
            require([low, high, dedicated] == ratios, "input ratios")
            inputs.append((q, header, msg, ratios))
        wire = b"".join(h + m for _, h, m, _ in inputs)
        output = json.loads(subprocess.run([binary], input=wire, stdout=subprocess.PIPE,
                                           check=True, timeout=60).stdout)
        rows = []
        for (q, h, m, ratios), (head, body) in zip(inputs, output, strict=True):
            fmt = head["value"]["ric-controlHeader-formats"]["controlHeader-Format1"]
            require(fmt == {"ric-Style-Type": 2, "ric-ControlAction-ID": 6,
                            "ueID": {"gNB-DU-UEID": {"gNB-CU-UE-F1AP-ID": 0}}}, "header")
            require(bytes.fromhex(head["encoded"]) == h, "header bytes")
            require(native_ratios(body["value"]) == ratios, "native ratio mismatch")
            returned = bytes.fromhex(body["encoded"])
            expected = original[2].decode(c.MESSAGE, m, check_constraints=True)
            previous.compare_value(other.E2SM_RC_ControlMessage, Charpy(returned), expected)
            status = read_back(original[2], returned, expected)
            rows.append([q, ratios[1], len(returned), m == returned, status, sha256(returned).hexdigest()])
    return dict(scope="Standalone C++ codec from OCUDU source. Same synthetic input grid.",
                ocudu_commit=OCUDU, packages=ref["packages"], input_report_sha256=previous.PIN,
                source_manifest_sha256=sha256((HERE / "r1_d4_native_sources.sha256").read_bytes()).hexdigest(),
                native_ratios_matched=len(rows), header_bytes_matched=len(rows),
                identical_message_bytes=sum(row[3] for row in rows),
                native_message_lengths=dict(sorted(Counter(str(row[2]) for row in rows).items())),
                pycrate_return_matches=len(rows), asn1tools_return=dict(Counter(row[4] for row in rows)),
                columns=["proposal","decoded_max","native_bytes","byte_equal","asn1tools_return","native_sha256"],
                sweep=rows, e2ap_requests=0, radio_effect="UNMEASURED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lib", type=Path)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--prior", type=Path)
    args = parser.parse_args()
    laptop(args.prior)
    report = run(args.lib, args.binary.resolve())
    # A separate interpreter ensures the probe starts with fresh library state.
    probe = """import sys,tempfile
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from r1_d4_native import fresh_encoder
with tempfile.TemporaryDirectory() as temp:
    print(fresh_encoder(Path(sys.argv[2]), Path(temp)))
"""
    result = subprocess.check_output([sys.executable, "-IB", "-c", probe, str(HERE), str(args.lib)],
                                     text=True, timeout=60).strip()
    report["fresh_pycrate_20"] = result
    with args.output.open("x") as f:
        print(json.dumps(report, indent=2), file=f)
    for field in ("native_ratios_matched","header_bytes_matched","identical_message_bytes",
                  "native_message_lengths","pycrate_return_matches","asn1tools_return","fresh_pycrate_20"):
        print(field, report[field])
    require(args.output.read_bytes() == REF.read_bytes(), "native reference differs, retain for review")
    print("Report matched. Offline only. No DU execution or radio observation.")
