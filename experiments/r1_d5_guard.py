"""Compare two observation starts on archived WP2 data. No radio or live writer."""
import argparse
from bisect import bisect_left
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_writer_values as writer

wp = writer.wp
pairs, check = wp.pairs, wp.check
w = pairs.w
PIN = "ed041e04f7e8287955d95672c4d977625915238e7a10bcbaecd60054e8dba4c0"
FILES = ("environment.txt", "tests.txt", "writer.json", "summary.txt")
HEADER = ["run", "attempt", "prior_pct", "maximum_pct"] + [
    f"ms{start}_{field}" for start in range(0, 250, 50)
    for field in ("slots", "peak_prbs", "source_packets", "ue_packets")]


def receipt(doc, groups, folder=None):
    report = doc["report"]
    hashes = doc["reconstructed_entries"]
    listing = "".join(f"{hashes[k]}  {k}\n" for k in FILES).encode()
    check(sha256(listing).hexdigest() == doc["reported_manifest_sha256"] == PIN, "Writer manifest")
    check(doc["january_manifest_sha256"] == writer.PIN and doc["fields_manifest_sha256"] == pairs.PIN,
          "Previous receipts")
    env = f"{doc['commit']}\n{doc['utc']}\nPython {doc['python']}\n"
    raw = (json.dumps(report, indent=2)+"\n").encode()
    check(sha256(raw).hexdigest() == hashes["writer.json"] and
          sha256(env.encode()).hexdigest() == hashes["environment.txt"], "Writer reconstruction")
    check(report["status"] == "CONSISTENT" and doc["new_radio_trials"] == 0 and doc["G2"] == "OPEN",
          "Scope")
    focus = writer.receipt()
    check(set(report["groups"]) == set(groups) == set(focus), "Writer groups")
    for key, rows in groups.items():
        g = report["groups"][key]
        check(focus[key] == [r[0] for r in rows if r[3] == 100] and
              g["records"] == g["value_matches"] == len(rows) and
              g["scheduled_100"] == g["logged_100_at_these"] == len(focus[key]) and
              g["logged_101_at_these"] == 0 and g["value_exceptions"] == g["timing_exceptions"] == [],
              "Writer comparisons")
    if folder is not None:
        check(writer.verified(folder/"writer.sha256", PIN) == listing, "Writer listing")
        for name in FILES:
            writer.verified(folder/name, hashes[name])


def slices(slots, src, ue, ack):
    """Five disjoint half-open bins. A packet exactly at the ACK enters bin zero."""
    check(all(t and t[0] <= ack and t[-1] >= ack+5*w.GUARD for t in (src, ue)), "Traffic span")
    values = []
    for j in range(5):
        a = ack + j*w.GUARD
        b = a + w.GUARD
        lo, hi = bisect_left(slots, (a,)), bisect_left(slots, (b,))
        values.extend([hi-lo, max((width for _, width in slots[lo:hi]), default=0)])
        values.extend(bisect_left(t, b)-bisect_left(t, a) for t in (src, ue))
    return values


def combine(values, offset):
    check(len(values) == 20 and offset in (0, 1) and
          all(type(x) is int and x >= 0 for x in values), "Invalid slices")
    for n, peak in zip(values[::4], values[1::4]):
        check(peak <= 52 and (n == 0) == (peak == 0), "Invalid peak")
    out = []
    for i in (4*offset, 4*offset+8):
        n, p, s, u, m, q, t, v = values[i:i+8]
        out.extend([n+m, max(p,q), s+t, u+v])
    return out


def extract(cap, run, records):
    slots = w.load_slots(cap/"du.log")
    src, sf = w.traffic(cap/"source.tsv")
    ue, uf = w.traffic(cap/"ue.tsv")
    check(sf == uf, "Flow mismatch")
    data = []
    for row in records:
        ack = int(row["ack_ns"])
        check(row["transport"] == "ACK" and int(row["observation_end_ns"]) == ack+250*w.MS,
              "ACK or endpoint")
        head = [run, int(row["attempt_id"]), int(row["prior_pct"]), int(row["maximum_pct"])]
        v = slices(slots, src, ue, ack)
        for offset in (0, 1):
            start = ack + offset*w.GUARD
            bins = w.windows(slots, start)
            direct = [x for (n,p),s,u in zip(bins, w.rates(src,start), w.rates(ue,start), strict=True)
                      for x in (n,p,pairs.packets(s),pairs.packets(u))]
            check(combine(v, offset) == direct, "Direct bin disagreement")
        data.append(head + v)
    return data


def analyse(data, paired):
    check(len(data) == 100 and len(paired) == 50, "Incomplete schedule")
    results = {}
    for run in (1, 2):
        counts = [Counter(), Counter()]
        changes, flags, high = [], [], []
        col = 2 + (run-1)*8
        for i, row in enumerate(data[(run-1)*50:run*50], 1):
            prior, q = w.BASIS[i-1:i+1]
            check(row[:4] == [run,i,prior,q] and paired[i-1][:2] == [i,q], "Run or target order")
            early, frozen = [combine(row[4:], j) for j in (0, 1)]
            check(frozen == paired[i-1][col:col+8], "Frozen counts changed")
            outcomes = [pairs.verdict(q, bins) for bins in (early, frozen)]
            for c, (status, reason) in zip(counts, outcomes):
                c[reason if status == "UNKNOWN" else
                  ("CANDIDATE" if status == "DIVERGED" else status)] += 1
            if outcomes[0] != outcomes[1]:
                changes.append([i, outcomes[0][1], outcomes[1][1]])
            if outcomes[0][0] == "DIVERGED":
                flags.append(i)
            if prior > q and row[5] > w.REFERENCE[q]+w.DELTA:
                high.append(i)
        results[f"run{run}"] = dict(at_ack=dict(counts[0]), frozen=dict(counts[1]),
            changes=changes, candidates_at_ack=flags, decreases=sum(a>b for a,b in zip(w.BASIS,w.BASIS[1:])),
            decreases_above_band_in_first_50ms=high)
    return results


def table(path):
    with path.open(newline="") as f:
        reader = csv.reader(f)
        check(next(reader,None) == HEADER, "CSV columns")
        return [list(map(int,row)) for row in reader]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lab", nargs=2, type=Path, metavar=("BASE", "NEW_CSV"))
    mode.add_argument("--table", type=Path)
    args = parser.parse_args()
    doc = wp.read("wp2_paired_20261222.json")
    ref, groups = wp.public(doc)
    paired = wp.parse(wp.receipt(doc, wp.E/"wp2_paired_20261222"))
    wp.compare(paired, ref, groups, doc)
    receipt(wp.read("r1_writer_values_20261222.json"), groups,
            args.lab[0]/"r1-writer-values-5etxo9" if args.lab else None)
    print("Writer receipt reconstructed. 102 matches including 21 logged restorations at 100%.")
    if args.lab:
        base, dest = args.lab
        print("Original writer manifest and four files matched.")
        data = []
        for run, (name, record, _) in enumerate(writer.RUNS, 1):
            root = base/name
            key = f"run{run}"
            replay = pairs.replay(root, wp.read(record), ref, key, groups[key])
            col = 2 + (run-1)*8
            check(replay == [r[col:col+8] for r in paired], "Archive versus published counts")
            cap = root/"capture"
            data.extend(extract(cap,run,pairs.wp.rows(cap/"results.csv")))
    elif args.table:
        data = table(args.table)
    else:
        print("Public checks only. Earlier bins require the derived table or original laptop.")
        return
    results = analyse(data, paired)
    if args.lab:
        with dest.open("x", newline="") as f:
            csv.writer(f,lineterminator="\n").writerows([HEADER,*data])
        check(table(dest) == data, "CSV round trip")
    print("100 commands | changes [attempt, reason at ACK, reason after 50 ms]")
    for name, group in results.items():
        print(name, json.dumps(group,sort_keys=True))
    print("Exploratory timing comparison. First 50 ms peaks alone cannot establish delay or divergence.")
    print("Frozen WP2 unchanged. No new trial. G2 OPEN.")


if __name__ == "__main__":
    main()
