"""Check the December transport receipt and count overlaps without packet data."""
import argparse
from itertools import combinations
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_transport_scope as scope

check, digest = scope.check, scope.digest
META = scope.prior.E / "wp3_transport_laptop_20261227.json"
PIN = "63372136b07276d035b06967ebdd0a3b79e7530e4b882810cc16897f95d6d00d"
CONTEXTS = ("endpoints", "request_direction", "ack_direction", "both_directions")


def reconstruct(doc):
    def lines(name):
        return ("\n".join(doc[name]) + "\n").encode()

    files = {"environment.txt": lines("environment"), "tests.txt": lines("tests"),
             "transport.json": (json.dumps(doc["report"], indent=2) + "\n").encode(),
             "summary.txt": lines("summary")}
    hashes = {name: digest(data) for name, data in files.items()}
    listing = "".join(f"{h}  {name}\n" for name, h in hashes.items()).encode()
    check(doc["reconstructed_entries"] == hashes and
          doc["reported_manifest_sha256"] == digest(listing) == PIN, "Transport manifest")
    check(doc["environment"][:2] == [doc["commit"], doc["utc"]] and
          doc["public_manifest_sha256"] ==
          "6d5c339554a25ec1e94676ea3afbc5be97cd73e95141969bbb23b32a5215835f" and
          doc["tests_passed"] == 10 and doc["prior_authority_files_matched"] == 5 and
          doc["new_trials"] == 0 and doc["live_d4"] == "OPEN", "Receipt metadata")
    return {**files, "transport.sha256": listing}


def expand(group, n):
    labels = []
    for label, length in group["spans"]:
        check(type(label) is int and type(length) is int and
              0 < length <= n - len(labels) and labels[-1:] != [label], "Invalid span")
        labels.extend([label] * length)
    check(len(labels) == n and labels == scope.partition(labels) and
          len(set(labels)) == group["context_count"], "Context order or count")
    return labels


def overlaps(rows, labels):
    # Use only identifiers, digests and anonymous equality labels as keys.
    items = list(zip(rows, labels, strict=True))
    total = same_ids = same_full = same_context = joint = 0
    differences = []
    for (a, x), (b, y) in combinations(items, 2):
        total += 1
        same_context += x == y
        if a[2:5] == b[2:5]:
            same_ids += 1
            joint += x == y
            if a[5:] == b[5:]:
                same_full += 1
            else:
                differences.append((a[:2], b[:2]))
    return (total, same_ids, same_full, same_context, joint), differences


def review(report, rows):
    check(report["prior_manifest_sha256"] == scope.PIN and
          report["writer_authority"] == "UNVERIFIED" and report["G2"] == "OPEN",
          "Scope or prior receipt")
    order = [(g, i+1) for g, n in (("run1", 50), ("run2", 50), ("pilot", 2))
             for i in range(n)]
    check([r[:2] for r in rows] == order, "Record order")
    groups = report["grouping"]
    ids, full = [r[2:5] for r in rows], [r[2:] for r in rows]
    counts = scope.prior.counts
    check(groups["ids_only"] == counts(ids) and groups["ids_and_bytes"] == counts(full),
          "ID or digest grouping")
    for key in CONTEXTS:
        group = groups[key]
        labels = expand(group, len(rows))
        check(labels == [1]*50 + [2]*50 + [3, 4], "Historical context spans")
        check(group["with_ids"] == counts(zip(labels, ids, strict=True)) and
              group["with_ids_and_bytes"] == counts(zip(labels, full, strict=True)),
              "Context grouping")
    totals, differences = overlaps(rows, expand(groups["endpoints"], len(rows)))
    check(totals == (5151, 55, 52, 2450, 0), "Pair counts")
    check(differences == [((g, 1), ("pilot", 2)) for g in ("run1", "run2", "pilot")],
          "Digest differences")
    return totals


def verify(folder=None):
    doc = json.loads(META.read_bytes())
    files = reconstruct(doc)
    if folder is not None:
        for name, data in files.items():
            check(scope.prior.verified(folder / name, digest(data)) == data, "Original file")
    return review(doc["report"], scope.receipt())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Original transport review directory")
    args = parser.parse_args()
    total, ids, full, endpoints, joint = verify(args.archive)
    print("Reconstructed transport manifest matched. All four context groupings reproduced.")
    if args.archive is not None:
        print("Original laptop manifest and four files matched.")
    print(f"102 controls | {total} unordered comparisons | same IDs {ids} | same IDs and digests {full}")
    print(f"Same endpoints {endpoints} | same endpoints and IDs {joint}")
    print("Offline receipt only. Writer authority UNVERIFIED. Live D4 and G2 OPEN.")
