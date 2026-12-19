"""Check raw development samples and exercise the local timing harness."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp8_local_timing as bench


def verify(folder, report, csv_name):
    with (folder / csv_name).open(newline="") as f:
        rows = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(f)]
    check = bench.check
    check(len(rows) == report["environment"]["measured"] == 1000, "Sample count")
    check(report["environment"]["warmup"] == 50 and report["reopened_rows"] == 1050, "Warmup")
    check(Counter(r["quota_pct"] for r in rows) == {q: 200 for q in bench.QUOTAS}, "Quota mix")
    for i, row in enumerate(rows, 1):
        check((row["trial"], row["quota_pct"]) == (i, bench.QUOTAS[(i-1) % 5]), "Order")
        check(row["total_ns"] == sum(row[k] for k in bench.FIELDS[:3]), "Stage split")
    for field in bench.FIELDS:
        seq = sorted(row[field] for row in rows)
        check(seq[0] >= 0 and report["nearest_rank_ns"][field] == dict(
            p50=seq[499], p95=seq[949], p99=seq[989], max=seq[999]), field)
    check(report["batch_elapsed_ns"] >= sum(row["total_ns"] for row in rows), "Batch clock")
    for ms in (25, 50):
        check(sum(row["total_ns"] >= ms*1_000_000 for row in rows) ==
              report["totals_ge_ms"][str(ms)], "Threshold count")


class TimingTests(unittest.TestCase):
    def test_ranks(self):
        self.assertEqual(bench.stats(range(100, 0, -1)), dict(p50=50, p95=95, p99=99, max=100))
        self.assertEqual(bench.stats([3, 1, 2]), dict(p50=2, p95=3, p99=3, max=3))
        for bad in ([], [-1, 0]):
            with self.assertRaises(ValueError):
                bench.stats(bad)

    def test_ledger_and_warmup(self):
        with TemporaryDirectory() as tmp:
            samples, elapsed = bench.measure(Path(tmp)/"test.db", 5, 5)
            self.assertEqual([r[:2] for r in samples], list(enumerate(bench.QUOTAS, 1)))
            self.assertGreaterEqual(elapsed, sum(r[-1] for r in samples))

    def test_nonempty_output(self):
        with TemporaryDirectory() as tmp:
            marker = Path(tmp)/"samples.csv"
            marker.write_text("prior run")
            with self.assertRaises(ValueError):
                bench.main(Path(tmp))
            self.assertEqual(marker.read_text(), "prior run")

    def test_archived_report(self):
        folder = bench.HERE.parent / "evidence/wp8"
        report = json.loads((folder/"local_development_20261219.json").read_text())
        bench.pinned(folder/report["samples"], report["samples_sha256"])
        bench.pinned(bench.HERE/"wp8_local_timing.py", report["environment"]["script_sha256"])
        verify(folder, report, report["samples"])

    def test_audit_digest(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp)/"audit.sha256").write_text("edited")
            with self.assertRaisesRegex(ValueError, "audit.sha256"):
                bench.audit(Path(tmp))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        folder = Path(sys.argv[2])
        verify(folder, json.loads((folder/"timing.json").read_text()), "samples.csv")
        print("Checked 1,000 samples, stage sums, quota mix, all ranks and threshold counts.")
    else:
        unittest.main()
