"""Offline D4 comparison. Inspect a pinned Python message dictionary before packing."""
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
HELPER = Path("oran-sc-ric/xApps/python/lib/e2sm_rc_module.py")
SOURCE = "5f9ae0e6b8547ec7a85a79233e08e270bf9c0625931d3f6af6e6f033edd677ee"
DU = "lib/du/du_high/du_manager/procedures/du_ue_ric_configuration_procedure.cpp"
METHOD = "send_control_request_style_2_action_6"


def pinned(path, digest):
    raw = path.read_bytes()
    actual = sha256(raw).hexdigest()
    if actual != digest:
        raise ValueError(f"{path.name} differs from reference ({actual}). Review version before replay.")
    return raw


def isolate(raw):
    # No imports, class initialisation, serializers, payload builder or transport.
    if sha256(raw).hexdigest() != SOURCE:
        raise ValueError("Unrecognised helper")
    cls, = [n for n in ast.parse(raw).body if isinstance(n, ast.ClassDef) and n.name == "e2sm_rc_module"]
    fn, = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == METHOD]
    stop, = [i for i, stmt in enumerate(fn.body) if isinstance(stmt, ast.Assign)
             and ast.unparse(stmt.targets[0]) == "control_msg_dict"]
    fn.body = fn.body[:stop+1] + [ast.Return(value=ast.Name(id="control_msg_dict", ctx=ast.Load()))]
    # Silence the pinned helper's diagnostic while preserving its early return.
    guard, = [s for s in fn.body if isinstance(s, ast.If)]
    diagnostic, stop_early = guard.body
    if not (isinstance(diagnostic, ast.Expr) and isinstance(diagnostic.value, ast.Call)
            and ast.unparse(diagnostic.value.func) == "print" and isinstance(stop_early, ast.Return)):
        raise ValueError("Unexpected ratio guard")
    guard.body = [stop_early]
    calls = {ast.unparse(n.func) for n in ast.walk(fn) if isinstance(n, ast.Call)}
    if calls != {"min", "max", "plmn_string_to_bcd", "plmn_to_bytes", "sst.to_bytes", "sd.to_bytes",
                 "self.e2sm_rc_compiler.pack_ric_control_header_f1"}:
        raise ValueError("Unexpected calls in pre-packing fragment")
    scope = {"__builtins__": {"min":min, "max":max},
             "plmn_string_to_bcd":lambda _:b"", "plmn_to_bytes":lambda _:b""}
    fragment = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
    exec(compile(fragment, "<pinned pre-packing fragment>", "exec"), scope)
    return scope[METHOD]


def ratios(tree):
    found = {}

    def visit(node):
        if isinstance(node, dict):
            k = node.get("ranParameter-ID")
            if k in (11, 12, 13):
                kind, body = node["ranParameter-valueType"]
                label, value = body["ranParameter-value"]
                if k in found or kind != "ranP-Choice-ElementFalse" or label != "valueInt" or type(value) is not int:
                    raise ValueError("Ambiguous ratio")
                found[k] = value
            for v in node.values():
                visit(v)
        elif isinstance(node, (list,tuple)):
            for v in node:
                visit(v)
    visit(tree)
    if set(found) != {11,12,13}:
        raise ValueError("Missing ratio")
    return [found[k] for k in (11,12,13)]


def probe(fn, low, high, dedicated):
    calls = []
    stub = SimpleNamespace(e2sm_rc_compiler=SimpleNamespace(
        pack_ric_control_header_f1=lambda **kw:calls.append((kw["style_type"],kw["control_action_id"]))))
    tree = fn(stub, "synthetic", 0, low, high, dedicated)
    if tree is None and not calls:
        return None
    if calls != [(2,6)]:
        raise ValueError("Expected one Style 2 Action 6 header stub call")
    return ratios(tree)


def compare(fn, rows):
    # Select integer percentages without accepting booleans or integer-valued floats.
    grid = {}
    for row in rows:
        q = row["quota"]
        if type(q) is int and -1 <= q <= 101:
            if q in grid:
                raise ValueError("Duplicate integer")
            grid[q] = row["result"]
    if set(grid) != set(range(-1,102)):
        raise ValueError("Incomplete grid")
    counts, selected = Counter(), []
    for q, decision in sorted(grid.items()):
        expected = "SCHEMA" if q < 0 else ("RESERVED" if q in (20,35,50,75,100) else "POLICY")
        values = probe(fn, 0, q, 0)
        if decision != expected or values != [0, min(100, max(0,q)), 0]:
            raise ValueError(f"Unexpected comparison at {q}")
        counts[decision + ("_unchanged" if values[1] == q else "_changed")] += 1
        if q in (-1,0,19,20,35,50,75,99,100,101):
            selected.append([q, decision, values[1]])
    controls = []
    for args, wanted in [([20,19,0], None), ([20,20,0], [20,20,0])]:
        actual = probe(fn, *args)
        if actual != wanted:
            raise ValueError("Ratio ordering control failed")
        controls.append(dict(input=args, message_ratios=actual))
    return dict(integers=len(grid), comparison=dict(counts), selected=selected, ordering_controls=controls)


def run(platform, local):
    pins = json.loads((ROOT/"experiments/r1_d3_source.json").read_text())
    pinned(platform/"ocudu"/DU, pins[DU])
    fn = isolate(pinned(platform/HELPER, SOURCE))
    rows = json.loads(pinned(local, "6cba66ddb1137d5916d44a27a3607589dffe54e074b22359f5c0cc4326cd6f81"))["rows"]
    return dict(scope="Independent offline paths. Python dictionary before packing. DU source hash only.",
                helper_commit="621ade26251f69a4ad079ba98bb708d8e5aeeb98", helper_sha256=SOURCE,
                du_source_sha256=pins[DU], e2_requests=0, radio_effect="UNMEASURED",
                selected_columns=["input_max","local_monitor","dictionary_max"], **compare(fn, rows))


if __name__ == "__main__":
    platform, local, output = map(Path, sys.argv[1:])
    result = run(platform,local)
    with output.open("x") as f:
        print(json.dumps(result,indent=2), file=f)
    print("Pinned helper and DU source matched. Only the Python pre-packing fragment ran.")
    print("Maximum sweep", result["integers"], result["comparison"])
    print("Input | separate WP3 result | helper maximum before packing")
    for row in result["selected"]:
        print(*row)
    print("Ordering controls", result["ordering_controls"])
    print("No ASN.1 packing, E2 dispatch or live effect measurement. D4 OPEN.")
