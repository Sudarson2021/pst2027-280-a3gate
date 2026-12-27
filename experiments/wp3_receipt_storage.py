"""Hold signing time fixed and compare one SQLite commit with two. Local fixtures only."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_receipt_recovery as recovery

check, E = recovery.check, recovery.h.d4.E
META = E / "wp3_receipt_recovery_laptop_20261227.json"
PIN = "d613ccd2b8baa1e17d1a23b58f8120f91f900cf76d92493e483a64015fd340a8"
REPORT = E / "wp3_receipt_storage_20261227.json"
MODES = ("same_transaction", recovery.SPLIT)
# Each entry gives the expected reply flag and the two reopened database outcomes.
PLAN = {
    "before_commit": (False, "NO_RECORD", "NO_RECORD"),
    "after_commit": (False, "RECORD_AND_PROOF", "RECORD_ONLY"),
    "before_reply": (False, "RECORD_AND_PROOF", "RECORD_AND_PROOF"),
    "normal": (True, "RECORD_AND_PROOF", "RECORD_AND_PROOF"),
}
QUOTAS = (20, 35, 50, 75, 100)


def digest(data):
    return sha256(data).hexdigest()


def reconstruct(doc):
    def lines(name):
        return ("\n".join(doc[name]) + "\n").encode()

    files = {"environment.txt": lines("environment"), "tests.txt": lines("tests"),
             "results.json": recovery.REPORT.read_bytes(), "summary.txt": lines("summary")}
    hashes = {name: digest(data) for name, data in files.items()}
    listing = "".join(f"{v}  {k}\n" for k, v in hashes.items()).encode()
    check(doc["reconstructed_entries"] == hashes and
          doc["reported_manifest_sha256"] == digest(listing) == PIN, "Recovery manifest")
    check(doc["environment"][:2] == [doc["commit"], doc["utc"]] and
          doc["public_manifest_sha256"] ==
          "dba85e00ae2a2a0817355dcfd0d23c0621c7ab6e0e663546f1bc1e2c39a7732b" and
          doc["result_table"] == recovery.REPORT.name and
          doc["prior_signed_link_manifest_sha256"] == recovery.PIN and
          (doc["prior_files_matched"], doc["prior_proofs_verified"], doc["tests_passed"]) ==
          (7, 5, 11) and doc["cases"] == 40 and doc["live_writer"] == "UNVERIFIED" and
          doc["e2_requests"] == 0 and doc["G2"] == "OPEN", "Recovery metadata")
    return {**files, "recovery.sha256": listing}


def prior(folder=None):
    files = reconstruct(json.loads(META.read_bytes()))
    if folder is not None:
        for name, data in files.items():
            check(recovery.verified(folder/name, digest(data)) == data, "Original file")
    return [row for row in json.loads(files["results.json"])["rows"] if row[1] == MODES[0]]


def compare(rows, reference):
    grid = list(product(QUOTAS, PLAN))
    check(len(rows) == 2*len(grid) and len(reference) == len(grid), "Grid size")
    pairs = []
    for i, (q, cut) in enumerate(grid):
        left, right = rows[2*i:2*i+2]
        check(left == reference[i], "Shared method differs from archived case")
        reply, together, separate = PLAN[cut]
        for row, mode, outcome in zip((left, right), MODES, (together, separate), strict=True):
            check(type(row[0]) is int and row[:3] == [q, mode, cut]
                  and row[3] is reply and row[4:] == [outcome], "Case or outcome")
        pairs.append([q, cut, left[3], right[3], left[4], right[4]])
    return dict(scope="Synthetic worker exits. Both workers sign PREPARED before the first commit.",
                columns=["quota", "cut", "one_reply", "two_reply", "one_database", "two_database"],
                pairs=pairs, target_after="PENDING", e2_requests=0, live_writer="UNVERIFIED", G2="OPEN")


def run(reference):
    vectors = recovery.h.vectors()
    with TemporaryDirectory() as tmp:
        rows = [recovery.trial(Path(tmp)/str(i), q, vectors[q], mode, cut)
                for i, (q, cut, mode) in enumerate(product(QUOTAS, PLAN, MODES))]
    return compare(rows, reference)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Original 40-case laptop directory")
    parser.add_argument("--output", type=Path, help="New output file")
    args = parser.parse_args()
    reference = prior(args.archive)
    print("Reconstructed laptop recovery manifest matched.")
    if args.archive:
        print("Original recovery manifest and four files matched.")
    result = run(reference)
    raw = (json.dumps(result, indent=2)+"\n").encode()
    check(raw == REPORT.read_bytes(), "Storage comparison reference")
    if args.output:
        with args.output.open("xb") as f:
            f.write(raw)
    print("Exit point | pairs | stored proofs with one commit | with two commits")
    for cut in PLAN:
        group = [p for p in result["pairs"] if p[1] == cut]
        print(cut, len(group), *(sum(p[k] == "RECORD_AND_PROOF" for p in group) for k in (4, 5)))
    print("20 matched conditions. 40 local cases. Target PENDING. No E2 requests. G2 OPEN.")
