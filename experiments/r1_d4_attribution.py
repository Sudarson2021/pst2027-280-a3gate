"""Compare possible links between WP2 commands and observations. Offline only."""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_order as order
from wp3_storage_review import check, original

logs = order.writer.logs
wp = logs.wp
META = order.E / "r1_d4_order_laptop_20261227.json"
REPORT = order.E / "r1_d4_attribution_20261227.json"
PIN = "b36c3278a8f3fac5be72fbc332ba41e174131e6f7e295a9631451e58efef007d"


LAPTOP = order.E / "r1_d4_attribution_laptop_20261227.json"
ATTRIBUTION_PIN = "ab8c2ba999a760816f1d37ba71a8853831a71afa0c6c0279aaadfff7cc445070"


def reconstruct(meta, table, pin):
    def lines(name):
        return ("\n".join(meta[name])+"\n").encode()

    files = {"environment.txt": lines("environment"), "tests.txt": lines("tests"),
             "results.json": table.read_bytes(), "summary.txt": lines("summary")}
    hashes = {k: sha256(v).hexdigest() for k, v in files.items()}
    listing = "".join(f"{h}  {k}\n" for k, h in hashes.items()).encode()
    check(hashes == meta["reconstructed_entries"] and
          sha256(listing).hexdigest() == meta["reported_manifest_sha256"] == pin, "Laptop manifest")
    return files, listing


def receipt(meta):
    files, listing = reconstruct(meta, order.REFERENCE, PIN)
    check([meta["commit"], meta["utc"]] == meta["environment"][:2] and
          meta["public_manifest_sha256"] ==
          "b6c3de2afaa1763dad3f393c12706a424673206ad2da2de45f6fcf3a6b045ba3" and
          meta["result_table"] == order.REFERENCE.name and meta["tests_passed"] == 9 and
          meta["synthetic_pairs"] == 1225 and meta["in_place_controls"] == 50 and
          meta["new_radio_trials"] == meta["e2_requests"] == 0 and
          meta["deployed_approval_link"] == "UNESTABLISHED" and
          meta["live_D4"] == meta["G2"] == "OPEN", "Order scope")
    return {**files, "order.sha256": listing}


def laptop_receipt(meta):
    files, listing = reconstruct(meta, REPORT, ATTRIBUTION_PIN)
    report = json.loads(files["results.json"])
    check([meta["commit"], meta["utc"]] == meta["environment"][:2] and
          meta["public_manifest_sha256"] ==
          "d890fc3ee7ba1579cdd9b01ec68b06ca9b34387693e5e0fbfa8c3e6dd71b848a" and
          meta["result_table"] == REPORT.name and meta["tests_passed"] == 7 and
          meta["wp2_runs"] == 2 and meta["scored_bins"] == 200 and
          meta["commands"] == report["commands"] == 100 and
          meta["verdicts"] == {"VERIFIED": 99, "UNKNOWN": 1, "DIVERGED": 0} and
          report["exceptions"] == [[1, 34, 100, "UNKNOWN"]] and
          report["order_manifest_sha256"] == PIN and
          meta["new_radio_trials"] == meta["e2_requests"] == 0 and
          meta["deployed_approval_link"] == "UNESTABLISHED" and
          meta["live_D4"] == meta["G2"] == "OPEN", "Attribution scope")
    return {**files, "attribution.sha256": listing}


def archive(base, data, groups):
    # Read only the two frozen WP2 holdouts. Verify the writer timeline and
    # compare both scored bins per command against the public paired export.
    prior = wp.read("r1_writer_values_20261222.json")["report"]["groups"]
    for run, (folder, name, collector) in enumerate(logs.RUNS, 1):
        key = f"run{run}"
        root, doc = base/folder, wp.read(name)
        group = groups[key]
        logged, bounds = logs.holdout(root, doc, collector, group)
        focus = [r[0] for r in group if r[3] == 100]
        check(logs.compare(group, focus, logged, bounds) == prior[key], "Writer mismatch")
        review = logs.verified(root/"review.sha256", doc["manifest_sha256"]["review"])
        raw = logs.verified(root/"capture/results.csv", logs.entry(review, "capture/results.csv"))
        offset = 2 + (run-1)*8
        for row, expected, pair in zip(csv.DictReader(StringIO(raw.decode())), group, data, strict=True):
            check(wp.pairs.compact(row, expected) == pair[offset:offset+8], "Archive bin mismatch")


def audit(data):
    caps = order.writer.schedule()
    records = []
    for i, (row, quota) in enumerate(zip(data, caps, strict=True), 1):
        check(len(row) == 18 and row[:2] == [i, quota], "Order or quota")
        for run, off in ((1, 2), (2, 10)):
            verdict, _ = wp.pairs.verdict(quota, row[off:off+8])
            records.append((run, i, quota, verdict))
    # Hold each command fixed and count all candidate observation rows for it.
    # A -> B and B -> A are different links. Exclude each correct self-link.
    results = []
    for label, fields in (("quota", (2,)), ("run_quota", (0, 2)),
                          ("position_quota", (1, 2)), ("run_position_quota", (0, 1, 2))):
        index = defaultdict(list)
        for record in records:
            index[tuple(record[k] for k in fields)].append(record)
        extras = changes = ambiguous = 0
        for group in index.values():
            n = len(group)
            ambiguous += n if n > 1 else 0
            extras += n*(n-1)
            changes += sum(a[3] != b[3] for a in group for b in group)
        results.append([label, len(index), ambiguous, extras, changes])
    return dict(scope="Two existing WP2 holdouts. Directed candidate links, excluding correct matches.",
                order_manifest_sha256=PIN, commands=len(records),
                columns=["key", "groups", "ambiguous_commands", "extra_links", "different_verdict_links"],
                rows=results, exceptions=[list(r) for r in records if r[3] != "VERIFIED"],
                new_radio_trials=0, deployed_approval_link="UNESTABLISHED", live_D4="OPEN", G2="OPEN")


def inputs():
    doc = wp.read("wp2_paired_20261222.json")
    ref, groups = wp.public(doc)
    data = wp.parse(wp.receipt(doc, wp.E/"wp2_paired_20261222"))
    wp.compare(data, ref, groups, doc)
    return data, groups


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attribution-archive", type=Path,
                        help="Also compare the original attribution files from 8ec07a9")
    parser.add_argument("--order-archive", type=Path)
    parser.add_argument("--wp2-base", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    files = receipt(json.loads(META.read_bytes()))
    print("Reconstructed order manifest matched.")
    if args.order_archive:
        original(args.order_archive, files)
        print("Original order manifest and four files matched.")
    data, groups = inputs()
    if args.wp2_base:
        archive(args.wp2_base, data, groups)
        print("Two WP2 archives matched the writer reports and all 200 scored bins.")
    report = audit(data)
    raw = (json.dumps(report, indent=2)+"\n").encode()
    check(raw == REPORT.read_bytes(), "Attribution reference")
    prior = laptop_receipt(json.loads(LAPTOP.read_bytes()))
    if args.attribution_archive:
        original(args.attribution_archive, prior)
        print("Original attribution manifest and four files matched.")
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(raw)
    print(*report["columns"])
    for row in report["rows"]:
        print(*row)
    print("Run 1 position 34 stays UNKNOWN. No dispatch. Live D4 and G2 OPEN.")
