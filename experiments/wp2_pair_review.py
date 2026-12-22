"""Check the paired WP2 counts. Optionally verify the exact laptop export."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_paired_effects as pairs

E = pairs.wp.EVIDENCE
PIN = "7d4f070b2661b63671b9fc406dcb6a783301bc0a18a4b49d0fa5b8c15f4d5e1d"
NAMES = ("environment.txt", "tests.txt", "paired.csv", "summary.txt", "check.txt")
check = pairs.check


def read(name):
    return json.loads((E / name).read_bytes())


def public(doc):
    ref = read("wp2_replication_20261218.json")
    record = read("r1_control_fields_20261221.json")
    groups = pairs.receipt(record, E/"control_fields_reconstructed")
    check(doc["reported_paired_manifest_sha256"] == PIN and
          doc["field_manifest_sha256"] == record["reported_manifest_sha256"], "Archive links")
    check(groups["run1"] == groups["run2"] and len(groups["run1"]) == 50, "Matched schedule")
    counts = Counter(row[3] for row in groups["run1"])
    totals = ref["combined"]["verdicts"]
    check(doc["commands"] == totals == {"VERIFIED":99,"UNKNOWN":1,"DIVERGED":0}, "Verdicts")
    a = ref["audit"]
    check(a["run1"]["verdict"] == "UNKNOWN" and a["run2"]["verdict"] == "VERIFIED"
          and doc["exception"] == dict(position=a["attempt"],run=1,reason=a["run1"]["reason"]),
          "Exception link")
    check(doc["columns"] == ["decoded_max_pct","reference_prbs","pairs","both_verified",
                             "identical_peak_pairs","both_exact_reference"], "Column order")
    first = read("wp2_holdout_20261217.json")["holdout"]
    second = ref["holdout"]
    check(first["exception"]["attempt"] == a["attempt"] == 34 and
          first["exception"]["maximum_pct"] == a["maximum_pct"] == 100,
          "Restoration position or target")
    for run, holdout in enumerate((first, second), 1):
        expected = []
        for q, count in sorted(counts.items()):
            missing = int(run == 1 and q == a["maximum_pct"])
            expected.append(dict(target=q, scheduled=count, verified=count-missing, unknown=missing))
        check(holdout["by_target_pct"] == expected and holdout["matched_acks"] == 50,
              "Per-run target totals")
    # Exact peaks are reported by the operator. The public metadata alone cannot prove them.
    rows = [[q,pairs.w.REFERENCE[q],n,n-int(q==a["maximum_pct"]),n,n]
            for q,n in sorted(counts.items())]
    check(doc["rows"] == rows, "Pair counts")
    check(sum(r[2] for r in rows)==doc["paired_positions"]==50 and
          sum(r[3] for r in rows)==doc["both_verified"]==49 and
          doc["bins_per_command"]==2 and sum(r[5] for r in rows)*4==doc["exact_peak_bins"]==200,
          "Denominators")
    return ref,groups


def receipt(doc, folder):
    """Check the supplied manifest and four reconstructed text files."""
    raw = archive(folder)
    check(sha256(raw).hexdigest() == doc["csv_sha256"], "Report entry paired.csv")
    env = (folder/"environment.txt").read_text().splitlines()
    check(env == [doc["commit"], doc["utc"], "Python " + doc["python"]], "Reported environment")
    tests = (folder/"tests.txt").read_text().splitlines()
    check(sum(t.endswith(" ... ok") for t in tests) == doc["tests_passed"] and tests[-1] == "OK",
          "Test results")
    summary = (folder/"summary.txt").read_text().splitlines()
    output = (folder/"check.txt").read_text().splitlines()
    check(summary[:2] + summary[-6:] == output, "Summary versus table check")
    for line, (q, _, n, both, same, exact) in zip(output[2:-1], doc["rows"], strict=True):
        counters = dict(pairs=n, both_verified=both, identical_peak_pairs=same, both_exact_reference=exact)
        check(line == f"{q} {counters}", "Published counts versus laptop output")
    return raw


def archive(folder):
    manifest = (folder/"paired.sha256").read_bytes()
    check(sha256(manifest).hexdigest()==PIN, "Wrong laptop manifest")
    files = {}
    for name in NAMES:
        path = folder/name
        check(path.is_file() and not path.is_symlink() and path.stat().st_size < 100000, name)
        files[name] = path.read_bytes()
    expected = "".join(f"{sha256(files[n]).hexdigest()}  {n}\n" for n in NAMES).encode()
    check(manifest==expected, "Changed laptop files")
    return files["paired.csv"]


def parse(raw):
    rows = csv.reader(io.StringIO(raw.decode("ascii")))
    check(next(rows,None)==pairs.HEADER, "Unexpected header")
    data = [list(map(int,r)) for r in rows]
    check(len(data)==50 and all(len(r)==18 and all(0<=x<=10000 for x in r) for r in data),
          "Unexpected table dimensions or values")
    out = io.StringIO()
    csv.writer(out,lineterminator="\n").writerows([pairs.HEADER,*data])
    check(out.getvalue().encode()==raw,"Noncanonical CSV")
    return data


def rates(row):
    # Two consecutive 100 ms bins. Each 1,200-byte datagram contributes 48 kbit/s.
    return [(row[j]+row[j+4])*48 for j in (5,13)]


def compare(data,ref,groups,doc):
    stats = pairs.evaluate(data,groups,ref)
    for q,prbs,n,both,same,exact in doc["rows"]:
        check(stats[q]==dict(pairs=n,both_verified=both,identical_peak_pairs=same,
                             both_exact_reference=exact), "Paired effects differ")
    for j in (1,2):
        slots = [r[2+8*(j-1):10+8*(j-1):4] for r in data if r[1]==100]
        check(slots==ref["restores"][f"run{j}_new_dl_slots"], "Restoration slots")
    audit = ref["exploratory_sensitivity"]["paired_audit"]
    for run, offset in ((1, 2), (2, 10)):
        for index, observation in enumerate(audit[f"run{run}"][:2]):
            start, end, slots, peak, source, ue = observation
            col = offset + 4 * index
            check([start, end] == [50+100*index, 150+100*index] and
                  data[audit["attempt"]-1][col:col+4] == [slots, peak, pairs.packets(source), pairs.packets(ue)],
                  "Attempt 9 mismatch")
    result = []
    for row in data:
        a,b = rates(row)
        ok = all(pairs.verdict(row[1],row[i:i+8])[0]=="VERIFIED" for i in (2,10))
        result.append((row[0],row[1],a,b,abs(a-b),ok))
    return result


def describe(rows):
    summaries = {}
    for label, subset in (("all", rows), ("both_verified", [r for r in rows if r[5]])):
        gaps = [r[4] for r in subset]
        largest = max(gaps)
        summaries[label] = dict(
            pairs=len(subset),
            different_counts=sum(gap > 0 for gap in gaps),
            median_absolute_gap_kbps=median(gaps),
            maximum_absolute_gap_kbps=largest,
            maxima=[[i, a, b] for i, _, a, b, d, _ in subset if d == largest],
        )
    return summaries


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archive", type=Path, help="Also check the original laptop directory")
    args = ap.parse_args()
    doc = read("wp2_paired_20261222.json")
    ref, groups = public(doc)
    raw = receipt(doc, E/"wp2_paired_20261222")
    if args.archive:
        check(archive(args.archive) == raw, "Laptop table differs")
        print("Laptop manifest, all five files and original CSV matched.")
    result = compare(parse(raw), ref, groups, doc)
    summary = describe(result)
    check(summary == doc["delivery_kbps"], "UE payload comparison")
    print("WP2 post-ACK replay | 50 pairs | 49 both VERIFIED | 200 exact peaks")
    for label, item in summary.items():
        print(label, item["pairs"], "pairs | different UE counts", item["different_counts"],
              "| median absolute difference Mbit/s", f"{item['median_absolute_gap_kbps']/1000:.3f}",
              "| largest", f"{item['maximum_absolute_gap_kbps']/1000:.3f}")
        for pos, a, b in item["maxima"]:
            print(f"  position {pos} | UE Mbit/s {a/1000:.3f} and {b/1000:.3f}")
    print("Derived counts only. No capture replay or new trials.")


if __name__ == "__main__":
    main()
