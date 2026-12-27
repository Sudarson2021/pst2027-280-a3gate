"""Compare a direct writer's schedule check with offline WP3 issuance. No dispatch."""
import argparse
import ast
from collections import Counter
import inspect
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d4_prepack as helper
import r1_writer_values as logs
from r1_d4_trace import actors, m
from wp3_storage_review import check

REPORT = HERE.parent / "evidence/r1_d4_writer_review_20261227.json"
ALLOWED = (20, 35, 50, 75, 100)


def rejected(caps):
    # The optional source check compares this expression with the pinned writer.
    return len(caps) != 50 or caps[-1] != 100 or set(caps) != {20, 35, 50, 75, 100}


def guard(tree):
    test, = [s for s in tree.body if isinstance(s, ast.If)]
    model = ast.parse(inspect.getsource(rejected)).body[0].body[0].value
    check(ast.dump(test.test) == ast.dump(model) and len(test.body) == 1
          and isinstance(test.body[0], ast.Raise), "Schedule guard")
    return test.lineno


def source(writer, module):
    # Read pinned syntax only. Neither file is imported or executed.
    tree = ast.parse(logs.verified(writer, logs.WRITER))
    line = guard(tree)
    loop, = [n for n in ast.walk(tree) if isinstance(n, ast.For)
             and ast.unparse(n.iter) == "enumerate(caps, 1)"]
    check(loop.lineno > line and ast.unparse(loop.target) == "(attempt, maximum)"
          and "send(attempt, maximum)" in [ast.unparse(n) for n in loop.body], "Writer loop")
    send, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "send"]
    call, = [n for n in ast.walk(send) if isinstance(n, ast.Call)
             and ast.unparse(n.func) == "app.e2sm_rc.control_slice_level_prb_quota"]
    check([ast.unparse(x) for x in call.args[2:]] == ["0", "maximum", "0"], "Quota input")
    code = ast.parse(logs.verified(module, helper.SOURCE))
    cls, = [n for n in code.body if isinstance(n, ast.ClassDef) and n.name == "e2sm_rc_module"]
    fn, = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == helper.METHOD]
    check("control_slice_level_prb_quota = " + helper.METHOD in [ast.unparse(n) for n in cls.body]
          and fn.args.args[4].arg == "max_prb_ratio"
          and "max_prb_ratio = max(0, min(max_prb_ratio, 100))" in
          [ast.unparse(n) for n in fn.body], "Helper mapping")


def archive(lab):
    base = lab / "evidence"
    expected = logs.wp.read("r1_writer_values_20261222.json")["report"]
    check(logs.review(base) == expected and expected["status"] == "CONSISTENT", "Writer history")
    for folder, _, _ in logs.RUNS:
        source(base/folder/"writer.py", lab/"platform"/helper.HELPER)


def schedule():
    _, groups = logs.wp.public(logs.wp.read("wp2_paired_20261222.json"))
    caps = [r[3] for r in groups["run1"]]
    check(Counter(caps) == Counter({q: 10 for q in ALLOWED}) and not rejected(caps), "Schedule")
    return caps


def decision(keys, public, chain, nonce):
    try:
        token = m.issue(public, {"gate": keys["gate"]}, chain, m.NOW, nonce)
    except m.Denied as exc:
        return str(exc)
    check(token.data["candidate"] == m.root(*chain[:3])
          and token.data["approval"] == chain[3].key(), "Issued content")
    return "ISSUED"


def evaluate(caps):
    # Both holdouts used one schedule. Use one synthetic run label per position.
    keys, public = actors()
    for i, original in enumerate(caps):
        run = f"position-{i+1}"
        prior = m.chain_for(keys, run=run, quota=original)
        for q in ALLOWED + (101,):
            candidate = caps[:i] + [q] + caps[i+1:]
            fresh = m.chain_for(keys, run=run, quota=q)
            nonce = f"{run}-{q}"
            reuse = decision(keys, public, (*fresh[:3], prior[3]), nonce+"-original")
            renewed = decision(keys, public, fresh, nonce+"-current")
            yield [i+1, original, q, candidate == caps, not rejected(candidate), reuse, renewed]


def report(caps, rows):
    counts = Counter()
    for row, (pos, q) in zip(rows, ((i, q) for i in range(1, 51)
                                   for q in ALLOWED + (101,)), strict=True):
        original = caps[pos-1]
        same = original == q
        allowed = q in ALLOWED
        # Independent oracle for this grid only. Every quota occurs ten times.
        shape = allowed and (pos != 50 or same)
        reuse = "POLICY" if not allowed else "ISSUED" if same else "APPROVAL_BINDING"
        renewed = "ISSUED" if allowed else "POLICY"
        check(type(row[3]) is type(row[4]) is bool and
              row == [pos, original, q, same, shape, reuse, renewed], "Unexpected position or result")
        group = "unchanged" if same else "other_allowed" if allowed else "outside_101"
        counts[group, shape, reuse, renewed] += 1
    return dict(scope="One shared WP2 schedule. Synthetic per-position issuance only.",
                writer_sha256=logs.WRITER, helper_sha256=helper.SOURCE, schedule=caps,
                columns=["case", "writer_shape_pass", "original_approval", "matching_approval", "count"],
                groups=[[*key, value] for key, value in sorted(counts.items())],
                distinct_changed_schedules=250, unchanged_position_controls=50,
                new_radio_trials=0, deployed_approval_link="UNESTABLISHED", live_D4="OPEN", G2="OPEN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.lab:
        archive(args.lab)
        print("Two frozen writers and the helper matched. All 102 archived writer comparisons reproduced.")
    caps = schedule()
    result = report(caps, evaluate(caps))
    check(result == json.loads(REPORT.read_bytes()), "Public report")
    if args.output:
        with args.output.open("x") as stream:
            print(json.dumps(result, indent=2), file=stream)
    print(*result["columns"])
    for row in result["groups"]:
        print(*row)
    print("Offline checks only. No writer executed. Deployed approval link UNESTABLISHED. Live D4 and G2 OPEN.")
