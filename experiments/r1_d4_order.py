"""Offline D4 order comparison. No database, live writer or network calls."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d4_writer_review as writer
from wp3_storage_review import check, original

E = HERE.parent / "evidence"
LAPTOP = E / "r1_d4_writer_review_laptop_20261227.json"
REFERENCE = E / "r1_d4_order_20261227.json"
MANIFEST = "e733e011a4ab1f9fb548df6d96001ed818ef0820c880e33c1f1f5926a4531809"
m = writer.m


def receipt(meta):
    def lines(key):
        return ("\n".join(meta[key]) + "\n").encode()

    files = {"environment.txt": lines("environment"), "tests.txt": lines("tests"),
             "results.json": writer.REPORT.read_bytes(), "summary.txt": lines("summary")}
    entries = {name: sha256(data).hexdigest() for name, data in files.items()}
    listing = "".join(f"{h}  {name}\n" for name, h in entries.items()).encode()
    check(meta["reconstructed_entries"] == entries and
          sha256(listing).hexdigest() == meta["reported_manifest_sha256"] == MANIFEST,
          "Laptop manifest")
    check([meta["commit"], meta["utc"]] == meta["environment"][:2] and
          meta["public_manifest_sha256"] ==
          "5f53b77284bd3cfe2fcacf8fa36b05a2cd96c33eb3a0f87ed2591949c0c427bb" and
          meta["result_table"] == writer.REPORT.name and meta["tests_passed"] == 9 and
          meta["archived_writer_comparisons"] == 102 and meta["synthetic_cases"] == 300 and
          meta["writer_executed"] is False and meta["new_radio_trials"] == 0 and
          meta["deployed_approval_link"] == "UNESTABLISHED" and
          meta["live_D4"] == meta["G2"] == "OPEN", "Laptop scope")
    return {**files, "writer-review.sha256": listing}


def validate(public, chain, expected=None):
    """The optional expected root comes from a separate, trusted ordered plan."""
    try:
        candidate, _ = m.validate(public, chain, m.NOW)
    except m.Denied as exc:
        return str(exc)
    if expected is not None and candidate != expected:
        return "WRONG_POSITION"
    return "VALID"


def comparisons(caps, public, chains, plan):
    # Start every pair at the original order. Check both destinations independently.
    for i, j in combinations(range(50), 2):
        swapped = list(caps)
        swapped[i], swapped[j] = caps[j], caps[i]
        outcomes = []
        for dst, src in ((i, j), (j, i)):
            incoming = chains[src]
            detached = (*chains[dst][:3], incoming[3])
            outcomes.append([validate(public, detached), validate(public, incoming),
                             validate(public, incoming, plan[dst])])
        yield [i+1, j+1, swapped == caps, not writer.rejected(swapped), *outcomes]


def summarise(caps, rows):
    check(caps == writer.schedule(), "Expected published position order")
    counts = Counter()
    trace = sha256()
    for row, (i, j) in zip(rows, combinations(range(50), 2), strict=True):
        same = caps[i] == caps[j]
        # Every swap preserves length and multiplicities. Only the last value can fail.
        shape = same or j != 49
        expected = ["APPROVAL_BINDING", "VALID", "WRONG_POSITION"]
        check(type(row[0]) is type(row[1]) is int and type(row[2]) is type(row[3]) is bool
              and row == [i+1, j+1, same, shape, expected, expected], "Pair or decision mismatch")
        label = "equal" if same else "changed_final" if j == 49 else "changed_interior"
        counts[label, "pairs"] += 1
        counts[label, "shape"] += row[3]
        for k, name in enumerate(("approval_only", "intact", "plan")):
            counts[label, name] += row[4][k] == row[5][k] == "VALID"
        trace.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
    return [[label, *(counts[label, col] for col in
                      ("pairs", "shape", "approval_only", "intact", "plan"))]
            for label in ("equal", "changed_interior", "changed_final")], trace.hexdigest()


def experiment():
    caps = writer.schedule()
    check(caps == json.loads(writer.REPORT.read_bytes())["schedule"], "Prior schedule")
    keys, public = writer.actors()
    chains = tuple(m.chain_for(keys, run=f"position-{i}", quota=q)
                   for i, q in enumerate(caps, 1))
    # Freeze the plan before any exchange. Root IDs exclude signatures.
    plan = tuple(m.root(*chain[:3]) for chain in chains)
    check(len(set(plan)) == 50, "Repeated candidate")
    controls = sum(validate(public, chain, expected) == "VALID"
                   for chain, expected in zip(chains, plan, strict=True))
    check(controls == 50, "In-place control")
    groups, digest = summarise(caps, comparisons(caps, public, chains, plan))
    return dict(scope="Synthetic exchanges of two positions. Both destinations must pass.",
                prior_manifest_sha256=MANIFEST, in_place_controls_passed=controls,
                columns=["exchange", "pairs", "schedule_pass", "approval_only_pass",
                         "intact_chain_pass", "intact_with_plan_pass"], groups=groups,
                ordered_rows_sha256=digest, new_radio_trials=0, e2_requests=0,
                deployed_approval_link="UNESTABLISHED", live_D4="OPEN", G2="OPEN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Original D4 writer review directory")
    parser.add_argument("--output", type=Path, help="New JSON file")
    args = parser.parse_args()
    files = receipt(json.loads(LAPTOP.read_bytes()))
    print("Reconstructed D4 writer manifest matched.")
    if args.archive is not None:
        original(args.archive, files)
        print("Original writer manifest and all four files matched.")
    result = experiment()
    data = (json.dumps(result, indent=2) + "\n").encode()
    check(data == REFERENCE.read_bytes(), "Order reference")
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(data)
    print("In-place controls", result["in_place_controls_passed"], "of 50")
    print(*result["columns"])
    for row in result["groups"]:
        print(*row)
    print("Both destinations checked. Offline validation only. No dispatch. Live D4 and G2 OPEN.")
