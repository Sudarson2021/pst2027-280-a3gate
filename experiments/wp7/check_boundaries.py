#!/usr/bin/env python3
"""Finite test of ten boundary comparisons in a pinned synthetic fixture only."""
import ast
import csv
import hashlib
import json
from contextlib import closing
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import FunctionType, SimpleNamespace

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
DATA = EXP.parent / "evidence"
SUBJECT = EXP / "wp3_monitor.py"
PLAN = HERE / "boundary_cases.csv"
ARCHIVE = DATA / "wp3_monitor_20261218.json"
PAIRS = DATA / "wp3_paired_20261218.json"
PINS = {
    SUBJECT: "c76e5b03ee6d356d4053b37dbbd052ed93deff0080b94f6a35695591a40d7b3b",
    PLAN: "beb29c5617313d5abd1f061f5d1a7e62fcbe4b4e7ee0426b3645fcecb58e39c4",
    EXP / "wp3_paired.py": "649566332e6369cba5317a59510f7bcb32075bdc3b2962c7d41418ca31b8332e",
    ARCHIVE: "df3c5d5838a8c423ca43937e7375e2e05291e756f851915a5c4619f50e5b0526",
    PAIRS: "d9d797e66cab914d0dd2a4511d40d7e312f6598862f2bdda6f8d696e5725c770",
}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


for path, expected in PINS.items():
    check(digest(path) == expected, f"Input changed: {path.name}")
sys.path.insert(0, str(EXP))
import wp3_paired as paired

original = paired.m
LABELS = ("min_length", "max_length", "min_integer", "max_integer", "min_age",
          "max_age", "issue_time", "expiry", "max_lifetime", "lease_end")


def subject(index):
    # Recompile only the three pinned functions into a disposable namespace.
    # The trusted test bodies and the code on disk are never changed.
    module = ast.parse(SUBJECT.read_bytes())
    module.body = [f for f in module.body if isinstance(f, ast.FunctionDef)
                   and f.name in ("verify", "validate", "reserve")]
    comparisons = sorted((x for x in ast.walk(module) if isinstance(x, ast.Compare)),
                         key=lambda x: (x.lineno, x.col_offset))
    sites = [(node, i) for node in comparisons for i, op in enumerate(node.ops)
             if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE))]
    check([node.lineno for node, i in sites] == [84, 84, 86, 86, 107, 107, 129, 129, 129, 142],
          "Unexpected comparison inventory")
    if index is not None:
        node, pos = sites[index]
        node.ops[pos] = {ast.Lt: ast.LtE, ast.LtE: ast.Lt}[type(node.ops[pos])]()
    namespace = dict(vars(original))
    exec(compile(module, "<pinned-offline-test>", "exec"), namespace)
    for name in ("issue", "exercise"):
        fn = getattr(original, name)
        namespace[name] = FunctionType(fn.__code__, namespace, name, fn.__defaults__)
    return SimpleNamespace(**namespace)


def probe(m, x, keys, public, folder, number):
    field, value = x["field"], int(x["input"])
    now = m.NOW
    try:
        if field in ("run_length", "rate"):
            observation = m.sign(keys, "observation", "sensor", target="cell-A",
                                 run="r" * value if field == "run_length" else "run-A",
                                 sample_ms=970, rate=value if field == "rate" else 35)
            m.verify(public, observation, "observation")
            return "VALID"
        if field == "age":
            m.validate(public, m.chain_for(keys, sample=now-value), now)
            return "VALID"
    except m.Denied as err:
        return str(err)
    chain = m.chain_for(keys)
    token = m.issue(public, keys, chain, now, "N1")
    lease = 1200
    if field == "since_issue":
        now += value
    elif field == "since_expiry":
        now = token.data["expires"] + value
    elif field == "lifetime":
        body = dict(token.data, expires=now+value)
        token = m.sign(keys, "capability", "gate", **body)
    elif field == "since_lease":
        lease = now-value
    else:
        raise ValueError(field)
    path = folder / f"probe-{number}.db"
    m.pilot.initialize(path)
    with closing(m.pilot.open_db(path)) as db:
        db.execute("ALTER TABLE targets ADD COLUMN policy TEXT DEFAULT 'human-policy-v1'")
        db.execute("ALTER TABLE targets ADD COLUMN valid_until INTEGER DEFAULT 1200")
        db.execute("UPDATE targets SET valid_until=? WHERE name='cell-A'", (lease,))
        before = paired.snapshot(db)
        try:
            actual = m.reserve(db, public, chain, token, lambda: now)
        except m.Denied as err:
            actual = str(err)
        expected = before
        if actual == "RESERVED":
            a, b = before[0]
            expected = ([(a[0], "PENDING", *a[2:]), b], [("N1", m.root(*chain[:3]), "cell-A")])
        check(not db.in_transaction and paired.snapshot(db) == expected, "Probe state error")
        return actual


def assess(m, folder):
    reference = json.loads(ARCHIVE.read_text())["checks"]
    observed = m.exercise(folder)
    check(len(reference) == len(observed) == 38, "Incomplete monitor suite")
    for ref, row in zip(reference, observed, strict=True):
        check(row["case"] == ref["case"] and row["expected"] == ref["observed"],
              "Monitor reference mismatch")
        yield ("integrated", row["case"], ref["observed"], row["observed"], row["state_ok"])
    keys = {n: m.pilot.binding.Ed25519PrivateKey.generate()
            for n in ("sensor", "planner", "critic", "human", "gate")}
    public = {n: k.public_key() for n, k in keys.items()}
    # Bind a private copy of the paired harness to this case's subject.
    run_full = FunctionType(paired.monitor.__code__, dict(vars(paired), m=m))
    for n, ref in enumerate(json.loads(PAIRS.read_text())["pairs"]):
        x = paired.fixture(ref["fixture"], keys)
        reason = run_full(folder / f"pair-{n}.db", x, public, {"gate": keys["gate"]}, False)
        yield ("paired", ref["fixture"], ref["reasons"]["Full"], reason, True)
    with PLAN.open(newline="") as f:
        for n, x in enumerate(csv.DictReader(f)):
            actual = probe(m, x, keys, public, folder, n)
            yield ("boundary", x["field"] + "=" + x["input"], x["expected"], actual, True)


def allowed(reason):
    return reason in ("VALID", "RESERVED", "reserve/RESERVED")


def compare(rows):
    changes = []
    for suite, name, expect, actual, state_ok in rows:
        if state_ok and actual == expect:
            continue
        if not state_ok:
            kind = "state"
        elif allowed(expect) != allowed(actual):
            kind = "unexpected_allow" if allowed(actual) else "unexpected_block"
        else:
            kind = "diagnostic_only"
        changes.append(dict(suite=suite, case=name, expected=expect, actual=actual, kind=kind))
    return changes


def execute(m):
    with TemporaryDirectory(prefix="wp7-offline-") as folder:
        rows = list(assess(m, Path(folder)))
    for suite, size in (("integrated", 38), ("paired", 32), ("boundary", 26)):
        cases = [r[1] for r in rows if r[0] == suite]
        check(len(cases) == len(set(cases)) == size, "Case inventory changed")
    return rows


def main():
    control = execute(original)
    check(not compare(control), "Original monitor differs from expected decisions or state")
    check(execute(subject(None)) == control, "Recompilation changed control results")
    mutants = []
    for i, label in enumerate(LABELS):
        rows = execute(subject(i))
        check([r[:3] for r in rows] == [r[:3] for r in control], "Case order changed")
        changes = compare(rows)
        detected = sorted({x["suite"] for x in changes if x["kind"] != "diagnostic_only"})
        mutants.append(dict(site=f"M{i+1:02}", boundary=label, detected_by=detected,
                            differences=changes))
    scores = {}
    for group, members in (("integrated", {"integrated"}), ("paired", {"paired"}),
                           ("existing_union", {"integrated", "paired"}),
                           ("boundary", {"boundary"}),
                           ("augmented_union", {"integrated", "paired", "boundary"})):
        missed = [r["site"] for r in mutants if not members.intersection(r["detected_by"])]
        scores[group] = dict(detected=len(mutants)-len(missed), survivors=missed)
    check(all(digest(p) == v for p, v in PINS.items()), "Input changed during test")
    print(json.dumps(dict(scope="Pinned WP3 synthetic ordering comparisons only",
                          script_sha256=digest(Path(__file__)),
                          sources={p.name: v for p, v in PINS.items()},
                          cases_per_subject=dict(integrated=38, paired=32, boundary=26),
                          original_and_recompiled_controls_match=True, eligible=len(mutants),
                          scores=scores, sites=mutants), indent=2))


if __name__ == "__main__":
    main()
