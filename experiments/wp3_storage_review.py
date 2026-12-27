"""Read-only review of two published WP3 tables. No workers or databases."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "evidence"
ARCHIVES = {
    "recovery": "d613ccd2b8baa1e17d1a23b58f8120f91f900cf76d92493e483a64015fd340a8",
    "storage": "d6fff7ba4834604704a6eca1667ea96535fe6ac6dfa9dc04cb43b76ac8b1e8f6",
}
CUTS = ("before_commit", "after_commit", "before_reply", "normal")
MODES = ("post_commit", "same_transaction", "second_transaction")
QUOTAS = (20, 35, 50, 75, 100)


def check(value, reason):
    if not value:
        raise ValueError(reason)


def reconstruct(kind, meta):
    def lines(field):
        return ("\n".join(meta[field]) + "\n").encode()

    table = E / f"wp3_receipt_{kind}_20261227.json"
    files = {"environment.txt": lines("environment"), "tests.txt": lines("tests"),
             "results.json": table.read_bytes(), "summary.txt": lines("summary")}
    hashes = {name: sha256(data).hexdigest() for name, data in files.items()}
    listing = "".join(f"{v}  {k}\n" for k, v in hashes.items()).encode()
    check(meta["reconstructed_entries"] == hashes and
          meta["reported_manifest_sha256"] == sha256(listing).hexdigest() == ARCHIVES[kind],
          "Receipt manifest")
    check(meta["result_table"] == table.name and meta["cases"] == 40 and
          [meta["commit"], meta["utc"]] == meta["environment"][:2] and
          meta["tests_passed"] == sum(t.endswith(" ... ok") for t in meta["tests"]) and
          meta["live_writer"] == "UNVERIFIED" and meta["G2"] == "OPEN" and
          meta["e2_requests"] == 0, "Receipt scope")
    if kind == "storage":
        check(meta["prior_recovery_manifest_sha256"] == ARCHIVES["recovery"] and
              meta["public_manifest_sha256"] ==
              "d995b05cce66f0d086d0f7530e0efbd1382e6a11a1edd44eaecfad9e19e0c044" and
              meta["target_after"] == "PENDING" and meta["paired_conditions"] == 20 and
              meta["prior_files_matched"] == 4, "Prior linkage")
    return {**files, f"{kind}.sha256": listing}


def original(folder, files):
    for name, expected in files.items():
        path = folder / name
        check(not path.is_symlink() and path.is_file() and path.stat().st_size == len(expected)
              and path.read_bytes() == expected, f"Original mismatch at {name}")


def compare(recovery, storage):
    for table in (recovery, storage):
        check(table["live_writer"] == "UNVERIFIED" and table["target_after"] == "PENDING"
              and table["e2_requests"] == 0 and table["G2"] == "OPEN", "Result scope")
    check(recovery["columns"] == ["quota", "mode", "cut", "verified_reply", "reopened_database"]
          and storage["columns"] == ["quota", "cut", "one_reply", "two_reply",
                                     "one_database", "two_database"], "Column order")
    # Collapse only the shared design cells. No independence assumption across repeats.
    grid = {}
    for row, key in zip(recovery["rows"], product(QUOTAS, MODES[:2], CUTS), strict=True):
        q, mode, cut, reply, state = row
        check((q, mode, cut) == key and type(q) is int and type(reply) is bool, "Recovery row")
        grid[key] = (reply, state)
    for pair, key in zip(storage["pairs"], product(QUOTAS, CUTS), strict=True):
        q, cut, one, two, left, right = pair
        check((q, cut) == key and type(q) is int and type(one) is type(two) is bool,
              "Storage pair")
        check(grid[q, MODES[1], cut] == (one, left), "Shared condition disagrees")
        grid[q, MODES[2], cut] = (two, right)

    counts = Counter()
    for (q, mode, cut), (reply, state) in grid.items():
        record = cut != "before_commit"
        stored = record and (mode == "same_transaction" or
                             (mode == "second_transaction" and cut in ("before_reply", "normal")))
        expected = "RECORD_AND_PROOF" if stored else "RECORD_ONLY" if record else "NO_RECORD"
        check(reply == (cut == "normal") and state == expected, f"Outcome {q} {mode} {cut}")
        counts[cut, mode] += state == "RECORD_AND_PROOF"
    return [[cut, *(counts[cut, mode] for mode in MODES)] for cut in CUTS]


def review(archive=None):
    tables = []
    for kind in ARCHIVES:
        meta = E / f"wp3_receipt_{kind}_laptop_20261227.json"
        files = reconstruct(kind, json.loads(meta.read_bytes()))
        if archive is not None and kind == "storage":
            original(archive, files)
        tables.append(json.loads(files["results.json"]))
    return compare(*tables)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Original laptop storage directory")
    args = parser.parse_args()
    rows = review(args.archive)
    print("Both reconstructed manifests matched. All 20 shared conditions agreed.")
    if args.archive is not None:
        print("Original storage manifest and four files matched.")
    print("Stored signatures out of five | reply only | one commit | two commits")
    for row in rows:
        print(*row)
    print("Local evidence only. No new trials. Reserved target PENDING. G2 OPEN.")
