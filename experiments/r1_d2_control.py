"""Offline D2 negative control. A new request number is not a writer identity."""
from collections import Counter
from contextlib import redirect_stdout
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wp2_persistence as archive
import wp3_deployment_review as provenance
from wp2_sensitivity import classify, saved

check = saved.require
MS = 1_000_000
REF = {20: 10, 35: 18, 50: 26, 75: 39, 100: 48}


def read(path):
    return json.loads(path.read_text())


def check_delivery(folder):
    ref = read(saved.EVIDENCE/"r1_d3_delivery_20261219.json")
    manifest = provenance.verified(folder/"delivery.sha256", ref["delivery_manifest_sha256"])
    for name in ("commit.txt", "tests.txt", "delivery.json", "summary.txt"):
        data = provenance.verified(folder/name, provenance.entry(manifest, name))
        if name == "delivery.json":
            check(json.loads(data) == ref["report"], "D3 report transcription")
        elif name == "commit.txt":
            check(data.decode().strip() == ref["review_commit"], "D3 revision")
    print("D3 delivery manifest, listed files and report matched.")


def measure(w, series, left):
    slots, tx, rx = series
    check(all(s[0] <= left and s[-1] >= left+2*w.BIN for s in (tx, rx)), "Uncovered window")
    return [[n, p, x, y] for (n, p), x, y in zip(
        w.windows(slots, left), w.rates(tx, left), w.rates(rx, left), strict=True)]


def compare_pair(a, b, before, after):
    check(int(b["attempt_id"]) == int(a["attempt_id"])+1, "Non-adjacent attempts")
    check(int(a["observation_end_ns"]) <= int(b["request_ns"])-200*MS, "Overlap")
    prior, current = int(a["maximum_pct"]), int(b["maximum_pct"])
    check(prior != current and prior == int(b["prior_pct"]), "Broken target sequence")
    check(len(before) == len(after) == 2, "Expected two bins per window")
    check(a["transport"] == b["transport"] == "ACK", "Unmatched transaction")
    pre, reason = classify(prior, REF[prior], before, 1)
    new, why = classify(current, REF[current], after, 1)
    check((new, why) == (b["verdict"], b["reason"]), "Later result differs")
    # Report quality exclusions before comparing either reference on the same bins.
    if a["verdict"] != "VERIFIED":
        return "UNKNOWN", "initial_" + a["reason"]
    if pre != "VERIFIED":
        return "UNKNOWN", "before_" + reason
    if new != "VERIFIED":
        return "UNKNOWN", "after_" + why
    peaks = [v[1] for v in after]
    if prior < 100 and min(peaks) > REF[prior]+1:
        return "ABOVE_EARLIER_BAND", "later_band_matched"
    if max(peaks) < REF[prior]-1:
        return "BELOW_EARLIER_BAND", "later_band_matched"
    return "OTHER", "later_band_matched"


def replay(w, root, record, reference, key, tmp):
    cap = root/"capture"
    rows = saved.rows(cap/"results.csv")
    saved.compare(rows, record, reference, key)
    work = tmp/key
    work.mkdir()
    (tmp/"schedule.csv").write_bytes((root/"schedule.csv").read_bytes())
    for name in archive.INPUTS:
        (work/name).symlink_to(cap/name)
    with redirect_stdout(io.StringIO()):
        w.score(work)
    check(saved.rows(work/"results.csv") == rows, "Original WP2 rows differ")
    tx, f = w.traffic(cap/"source.tsv")
    rx, g = w.traffic(cap/"ue.tsv")
    check(f == g, "Flow mismatch")
    series = w.load_slots(cap/"du.log"), tx, rx
    result = []
    for a, b in zip(rows, rows[1:]):
        before = measure(w, series, int(b["request_ns"])-2*w.BIN)
        after = measure(w, series, int(b["ack_ns"])+w.GUARD)
        check([v[1] for v in before] == json.loads(b["prior_peaks"]), "Pre-request peaks")
        for i, col in enumerate(("slot_counts", "peaks", "offered_mbps", "ue_mbps")):
            check([v[i] for v in after] == json.loads(b[col]), "Post-ACK bins differ")
        result_type, reason = compare_pair(a, b, before, after)
        result.append(dict(run=key, first=int(a["attempt_id"]), second=int(b["attempt_id"]),
                           earlier_pct=int(a["maximum_pct"]), later_pct=int(b["maximum_pct"]),
                           first_request_frame=a["request_frame"], first_ack_frame=a["response_frame"],
                           second_request_frame=b["request_frame"], second_ack_frame=b["response_frame"],
                           earlier_verdict=a["verdict"], later_verdict=b["verdict"],
                           before=json.dumps(before), after=json.dumps(after),
                           comparison=result_type, reason=reason))
    check(len(result) == 49, "Missing scheduled pair")
    print(key, "WP2_DIRECT | 50 frozen rows matched | 49 pairs", dict(Counter(
        r["comparison"] for r in result)))
    print(key, "exclusions", [(r["first"], r["second"], r["reason"]) for r in result
                              if r["comparison"] == "UNKNOWN"])
    print(key, "first scheduled pair", result[0]["earlier_pct"], "->", result[0]["later_pct"],
          "before", result[0]["before"], "after", result[0]["after"])
    return result


def main(base, out):
    check_delivery(base/"r1-d3-delivery-D1h2Ou")
    records = []
    for sub, name, collector in provenance.RUNS:
        root = base/sub
        ref = read(saved.EVIDENCE/name)
        saved.check_manifests(root, ref)
        info = provenance.archive(root, ref["manifest_sha256"], collector)
        check(info["writer"] == "WP2_DIRECT", "Collector or writer differs")
        for filename, digest in archive.REVIEWERS.items():
            check(sha256((root/filename).read_bytes()).hexdigest() == digest, "Reader mismatch")
        records.append((root, ref))
    all_pairs = []
    with TemporaryDirectory(dir=out) as scratch:
        tmp = Path(scratch)
        for filename, digest in archive.REVIEWERS.items():
            data = (records[0][0]/filename).read_bytes()
            check(sha256(data).hexdigest() == digest, "Reader changed")
            (tmp/filename).write_bytes(data)
        sys.path.insert(0, str(tmp))
        import wp2 as w
        check(w.ROOT == tmp and w.REFERENCE == REF and w.BIN == 100*MS and
              w.GUARD == 50*MS, "Unexpected reviewer")
        for i, (root, ref) in enumerate(records, 1):
            all_pairs.extend(replay(w, root, ref, records[1][1], "run"+str(i), tmp))
    check(len(all_pairs) == 98, "Incomplete comparison")
    with (out/"pairs.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(all_pairs[0]))
        writer.writeheader()
        writer.writerows(all_pairs)
    summary = {}
    for direction in ("increase", "decrease", "all"):
        subset = [r for r in all_pairs if direction == "all" or
                  (r["later_pct"] > r["earlier_pct"]) == (direction == "increase")]
        counts = Counter(r["comparison"] for r in subset)
        summary[direction] = dict(planned=len(subset), qualified=len(subset)-counts["UNKNOWN"],
                                  above_earlier=counts["ABOVE_EARLIER_BAND"],
                                  below_earlier=counts["BELOW_EARLIER_BAND"], unknown=counts["UNKNOWN"],
                                  other=counts["OTHER"])
        print(direction, summary[direction])
    with (out/"control.json").open("x") as f:
        print(json.dumps(dict(source="WP2_DIRECT", second_writer_established=False,
                              new_trials=0, comparison=summary), indent=2), file=f)
    print("One scheduled writer per run. Changes after a later request do not show an external writer.")
    print("D2 OPEN. No new traffic, control, independent trial or divergence claim.")


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
