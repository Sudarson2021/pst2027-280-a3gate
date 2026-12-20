"""Compare independent aligned-PER decodes of pinned, synthetic E2SM-RC values."""
import argparse
from copy import deepcopy
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d4_codec as first

REF = HERE.parent / "evidence/r1_d4_decode_20261220.json"
PIN = "f6361d5ad1a959c9782d086834897a22065224fef9fdaf0479f7d8e582e268b7"
require = first.require


def check_laptop(folder=None):
    audit = json.loads((REF.parent / "r1_d4_codec_laptop_20261220.json").read_bytes())
    entries = audit["reconstructed_entries"]
    names = ("environment.txt", "tests.txt", "codec.json", "summary.txt")
    manifest = "".join(f"{entries[name]}  {name}\n" for name in names).encode()
    require(entries["codec.json"] == PIN, "laptop codec hash")
    require(sha256(manifest).hexdigest() == audit["reported_manifest_sha256"], "manifest")
    if folder is not None:
        require((folder / "codec.sha256").read_bytes() == manifest, "private manifest")
        for name in names:
            first.pre.pinned(folder / name, entries[name])
        print("Original laptop manifest and four files matched.")


def compile_second(temp):
    from pycrate_asn1c.asnproc import compile_text
    from pycrate_asn1c.generator import PycrateGenerator
    # setup() has already copied the pinned schemas. The second implementation
    # compiles the original text independently and has no asn1tools object.
    texts = [first.pre.pinned(temp / Path(path).name, pin).decode()
             for path, pin in first.PINS.items() if path.endswith(".asn")]
    compile_text(texts)
    generated = temp / "rc.py"
    PycrateGenerator(str(generated))
    return runpy.run_path(str(generated))["E2SM_RC_IEs"]


def compare_value(obj, cursor, expected):
    obj.from_aper(cursor)
    require(cursor.len_bit() == 0, "trailing bits")
    value = deepcopy(obj.get_val())
    require(value == expected, "decoded structure mismatch")
    return value


def join(data, size, digest):
    require(len(data) == size and sha256(data).hexdigest() == digest, "encoded input")


def reverse_probe(obj, cursor, data, expected):
    # Separate, exploratory direction. Run last so it cannot affect decoding.
    value = compare_value(obj, cursor(data), expected)
    try:
        encoded = obj.to_aper(value)
    except IndexError:
        return "INDEX_ERROR"
    return "EQUAL" if encoded == data else "DIFFERENT"


def run(lib):
    from pycrate_core.charpy import Charpy
    require(version("pycrate") == "0.8.1", "pycrate version")
    ref = json.loads(first.pre.pinned(first.REFERENCE, PIN))
    first.verify(ref)
    for package, pinned in ref["packages"].items():
        require(version(package) == pinned, package)
    with TemporaryDirectory() as tmp:
        original = first.setup(lib, Path(tmp))
        second = compile_second(Path(tmp))
        rows, encoded = [], []
        for q, low, high, dedicated, size, digest in ref["sweep"]:
            header, message, ratios = first.exercise(*original, [0, q, 0])
            join(header, ref["header_bytes"], ref["header_sha256"])
            join(message, size, digest)
            compare_value(second.E2SM_RC_ControlHeader, Charpy(header), first.EXPECTED)
            expected = original[2].decode(first.MESSAGE, message, check_constraints=True)
            observed = compare_value(second.E2SM_RC_ControlMessage, Charpy(message), expected)
            require(first.pre.ratios(observed) == ratios == [low, high, dedicated], "ratios")
            rows.append([q, *ratios])
            encoded.append((q, message))
            if q == 20:
                sample = message, expected
        equal = first.groups(encoded)
        require(equal == ref["equal_message_groups"], "equal groups")
        reverse = reverse_probe(second.E2SM_RC_ControlMessage, Charpy, *sample)
    return dict(scope="Synthetic, asn1tools to pycrate, same pinned E2SM-RC v5.00 schemas",
                reference_sha256=PIN, upstream_commit=first.COMMIT,
                packages={**ref["packages"], "pycrate": version("pycrate")},
                header_matches=len(rows), distinct_headers=1, message_matches=len(rows),
                distinct_messages=len(set(v for _, v in encoded)),
                equal_message_groups=equal, trailing_bits=0,
                columns=["proposed_max", "decoded_min", "decoded_max", "decoded_dedicated"],
                sweep=rows, separate_reencode_probe=dict(proposed_max=20, result=reverse),
                live_trials=0, radio_effect="UNMEASURED")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lib", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--prior", type=Path)
    args = cli.parse_args()
    check_laptop(args.prior)
    report = run(args.lib)
    with args.output.open("x") as f:
        print(json.dumps(report, indent=2), file=f)
    print("Header matches", report["header_matches"], "| distinct headers", report["distinct_headers"])
    print("Message matches", report["message_matches"], "| distinct messages", report["distinct_messages"])
    print("Remaining bits", report["trailing_bits"], "| equal groups", report["equal_message_groups"])
    print("Separate pycrate re-encoding probe", report["separate_reencode_probe"])
    require(args.output.read_bytes() == REF.read_bytes(), "reference differs, retain for review")
    print("Decode report matched. No bidirectional or live radio claim.")
