"""Offline E2SM-RC round trip. Never constructs an E2AP request or opens a transport."""
import argparse
import copy
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d4_prepack as pre

COMMIT = "621ade26251f69a4ad079ba98bb708d8e5aeeb98"
PINS = {
    "e2sm_rc_module.py": pre.SOURCE,
    "utils.py": "49a05c2ef1ffa3d4c83c23c20ab3fbc4c229dc635d667af133c86a10edb829c8",
    "asn1/e2sm_rc_packer.py": "f4954f34f2490c29628d54777868a502b6e1d6cb340588554e8dd1f27cc41b49",
    "asn1/e2sm-v5.00.asn": "5a2e2dc0dd41eb311be762a688e5a743a0b92d4bd76c8ec79adc797084e334d0",
    "asn1/e2sm-rc-v5.00.asn": "2f35d136d6b01b3c26c372388552653b6b3a36c0fb9bb4d4dd171344d14c3abc",
}
HEADER = "E2SM-RC-ControlHeader"
MESSAGE = "E2SM-RC-ControlMessage"
EXPECTED = {"ric-controlHeader-formats": ("controlHeader-Format1", {
    "ueID": ("gNB-DU-UEID", {"gNB-CU-UE-F1AP-ID": 0}),
    "ric-Style-Type": 2, "ric-ControlAction-ID": 6})}
REFERENCE = HERE.parent / "evidence/r1_d4_codec_20261220.json"


def require(value, label):
    if not value:
        raise ValueError(label)


def setup(lib, temp):
    # Check every byte before evaluating upstream code. The packer reads only
    # the verified schema copies, never a file reopened in the input checkout.
    files = {k: pre.pinned(lib / k, v) for k, v in PINS.items()}
    for name, data in files.items():
        if name.endswith(".asn"):
            (temp / Path(name).name).write_bytes(data)
    method = pre.isolate(files["e2sm_rc_module.py"])
    util = {}
    exec(compile(files["utils.py"], "<pinned PLMN utilities>", "exec"), util)
    for name in ("plmn_to_bytes", "plmn_string_to_bcd"):
        method.__globals__[name] = util[name]
    pack = {"__file__": str(temp / "e2sm_rc_packer.py"), "__name__": "pinned_rc"}
    exec(compile(files["asn1/e2sm_rc_packer.py"], pack["__file__"], "exec"), pack)
    # Fresh compiler instance for decoding. This is still a same-library test.
    return method, pack["e2sm_rc_packer"](), pack["e2sm_rc_packer"]().asn1_compiler


def decoded(codec, kind, payload, expected):
    value = codec.decode(kind, payload, check_constraints=True)
    require(value == expected, kind + " decoded value")
    require(codec.encode(kind, value, check_constraints=True) == payload,
            kind + " re-encoding")
    return value


def exercise(method, encoder, decoder, proposal):
    headers = []

    def header(**args):
        encoded = encoder.pack_ric_control_header_f1(**args)
        headers.append(encoded)
        return encoded

    stub = SimpleNamespace(e2sm_rc_compiler=SimpleNamespace(pack_ric_control_header_f1=header))
    tree = method(stub, "synthetic", 0, *proposal)
    if tree is None:
        require(not headers, "early return after header")
        return None
    require(len(headers) == 1, "header count")
    decoded(decoder, HEADER, headers[0], EXPECTED)
    before = copy.deepcopy(tree)
    packed = encoder.pack_ric_control_msg(tree)
    after = decoded(decoder, MESSAGE, packed, before)
    require(pre.ratios(before) == pre.ratios(after), "ratio mismatch")
    return headers[0], packed, pre.ratios(after)


def groups(rows):
    by_message = {}
    for q, body in rows:
        by_message.setdefault(body, []).append(q)
    return [v for v in by_message.values() if len(v) > 1]


def verify(report):
    rows = report["sweep"]
    require([r[0] for r in rows] == list(range(-1, 102)), "grid")
    for q, low, maximum, dedicated, length, digest in rows:
        require(all(type(i) is int for i in (q, low, maximum, dedicated, length))
                and (low, maximum, dedicated) == (0, min(100, max(0, q)), 0), "ratios")
        require(length > 0 and len(digest) == 64 and len(bytes.fromhex(digest)) == 32, "digest")
    require(groups((r[0], r[-1]) for r in rows) == [[-1, 0], [100, 101]]
            == report["equal_message_groups"], "message groups")
    require(report["distinct_messages"] == len(set(r[-1] for r in rows)) == 101, "distinct")
    require(report["ordering_controls"] == [[[20, 19, 0], None], [[20, 20, 0], [20, 20, 0]]],
            "ordering")


def run(lib):
    deps = {name: version(name) for name in ("asn1tools", "bitstruct", "pyparsing")}
    with TemporaryDirectory() as tmp:
        objects = setup(lib, Path(tmp))
        messages, rows, headers = [], [], set()
        for q in range(-1, 102):
            result = exercise(*objects, [0, q, 0])
            require(result is not None, "missing sweep message")
            header, payload, ratios = result
            headers.add(header)
            messages.append((q, payload))
            rows.append([q, *ratios, len(payload), sha256(payload).hexdigest()])
        controls = []
        for proposal in ([20, 19, 0], [20, 20, 0]):
            result = exercise(*objects, proposal)
            controls.append([proposal, None if result is None else result[2]])
    require(len(headers) == 1, "varying header")
    header = headers.pop()
    report = dict(scope="Synthetic E2SM-RC only. Same-library aligned PER.",
                  upstream_commit=COMMIT, source_sha256=PINS, packages=deps,
                  e2ap_requests=0, radio_effect="UNMEASURED",
                  header_bytes=len(header), header_sha256=sha256(header).hexdigest(),
                  columns=["proposal_max", "decoded_min", "decoded_max", "decoded_dedicated",
                           "message_bytes", "message_sha256"],
                  sweep=rows, distinct_messages=len(set(v for _, v in messages)),
                  equal_message_groups=groups(messages), ordering_controls=controls)
    verify(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lib", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = run(args.lib)
    with args.output.open("x") as f:
        print(json.dumps(result, indent=2), file=f)
    print("Packages", result["packages"])
    print("103/103 synthetic maxima round-tripped. Distinct messages", result["distinct_messages"])
    print("Proposals with identical message bytes", result["equal_message_groups"])
    print("Ordering controls", result["ordering_controls"])
    print("No E2AP request, DU execution or radio observation. Live D4 OPEN.")
    require(args.output.read_bytes() == REFERENCE.read_bytes(), "reference report mismatch")
    print("Exact codec report match.")
