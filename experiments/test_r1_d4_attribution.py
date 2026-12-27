"""Regression checks for the order receipt and two-run attribution counts."""
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_attribution as a


class Attribution(unittest.TestCase):
    def setUp(self):
        self.data, self.groups = a.inputs()

    def test_reference(self):
        report = a.audit(self.data)
        self.assertEqual(report, json.loads(a.REPORT.read_bytes()))
        self.assertEqual(report["exceptions"], [[1, 34, 100, "UNKNOWN"]])
        # With one exception, each other command in its group changes
        # the verdict in both directions.
        for row, size in zip(report["rows"], (20, 10, 2, 1), strict=True):
            self.assertEqual(row[1:], [100//size, 100 if size>1 else 0,
                                       100*(size-1), 2*(size-1)])

    def test_same_position_different_run(self):
        first = self.data[33]
        self.assertEqual(first[:2], [34, 100])
        first[2:10] = first[10:18]
        result = a.audit(self.data)
        self.assertEqual(result["rows"][2], ["position_quota", 50, 100, 100, 0])
        self.assertEqual(result["exceptions"], [])

    def test_reordered_same_quota(self):
        self.data[0], self.data[4] = self.data[4], self.data[0]
        with self.assertRaisesRegex(ValueError, "Order"):
            a.audit(self.data)

    def test_missing_or_repeated(self):
        for rows in (self.data[:-1], self.data + [self.data[-1]]):
            with self.assertRaises(ValueError):
                a.audit(rows)

    def test_manifest_and_scope(self):
        for key, bad in (("environment", []), ("summary", []), ("tests", []),
                         ("G2", "CLOSED"), ("new_radio_trials", 1)):
            meta = json.loads(a.META.read_bytes())
            meta[key] = bad
            with self.assertRaises(ValueError):
                a.receipt(meta)

    def test_archive_file_mismatch(self):
        files = a.receipt(json.loads(a.META.read_bytes()))
        with TemporaryDirectory() as work:
            root = Path(work)
            for name, raw in files.items():
                (root/name).write_bytes(raw)
            a.original(root, files)
            (root/"summary.txt").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                a.original(root, files)

    def test_attribution_originals(self):
        files = a.laptop_receipt(json.loads(a.LAPTOP.read_bytes()))
        with TemporaryDirectory() as work:
            root = Path(work)
            for name, raw in files.items():
                (root/name).write_bytes(raw)
            a.original(root, files)
            (root/"results.json").write_bytes(b" " * len(files["results.json"]))
            with self.assertRaises(ValueError):
                a.original(root, files)

    def test_attribution_digest(self):
        for field in ("summary", "tests", "environment"):
            meta = json.loads(a.LAPTOP.read_bytes())
            meta[field].append("extra line")
            with self.assertRaisesRegex(ValueError, "Laptop manifest"):
                a.laptop_receipt(meta)

    def test_attribution_scope(self):
        for field, value in (("wp2_runs", 3), ("scored_bins", 199), ("G2", "CLOSED"),
                             ("verdicts", {"VERIFIED": 100}), ("e2_requests", 1),
                             ("deployed_approval_link", "ESTABLISHED")):
            meta = json.loads(a.LAPTOP.read_bytes())
            meta[field] = value
            with self.assertRaisesRegex(ValueError, "Attribution scope"):
                a.laptop_receipt(meta)

    def test_both_archives_and_wrong_run(self):
        # Exercise the full results.csv comparison with synthetic frozen files.
        from test_r1_writer_values import seal
        with TemporaryDirectory() as work:
            base = Path(work)
            docs, runs, prior = {}, [], {}
            writer, collector = b"fixture writer", b"fixture collector"
            for run in (1, 2):
                key = f"run{run}"
                root = base/key
                cap = root/"capture"
                cap.mkdir(parents=True)
                (root/"writer.py").write_bytes(writer)
                (root/"collect.sh").write_bytes(collector)
                group = self.groups[key]
                (root/"schedule.csv").write_text("attempt_id,maximum_pct\n" +
                    "".join(f"{i},{q}\n" for i,q,*_ in group))
                lines = "".join(f"2026-12-01T00:00:{i:02d}+00:00 attempt={i} maximum_pct={q}\n"
                                for i,q,*_ in group)
                (cap/"xapp.log").write_text(lines)
                logged = a.logs.parse(lines.encode())
                bounds = [(t+1000,t+2000) for t,q in logged]
                prior[key] = a.logs.compare(group,[i for i,q,*_ in group if q==100],logged,bounds)
                with (cap/"results.csv").open("w") as stream:
                    out = csv.writer(stream)
                    out.writerow("attempt_id maximum_pct transport request_ns ack_ns slot_counts peaks offered_mbps ue_mbps verdict reason".split())
                    for row, times in zip(self.data,bounds,strict=True):
                        off = 2+8*(run-1)
                        v = row[off:off+8]
                        out.writerow([*row[:2],"ACK",*times,v[::4],v[1::4],
                                      *[[round(x*.096,3) for x in v[k::4]] for k in (2,3)],
                                      *a.wp.pairs.verdict(row[1],v)])
                seal(cap,"capture.sha256",["xapp.log"])
                freeze = seal(root,"freeze.sha256",["writer.py","collect.sh","schedule.csv"])
                review = seal(root,"review.sha256",["freeze.sha256","capture/capture.sha256","capture/results.csv"])
                docs[key] = dict(manifest_sha256=dict(freeze=freeze,review=review))
                runs.append((key,key,a.sha256(collector).hexdigest()))
            docs["r1_writer_values_20261222.json"] = dict(report=dict(groups=prior))
            with patch.object(a.wp,"read",docs.__getitem__), patch.object(a.logs,"RUNS",runs), \
                    patch.object(a.logs,"WRITER",a.sha256(writer).hexdigest()):
                a.archive(base,self.data,self.groups)
                self.data[33][10:18] = self.data[33][2:10]
                with self.assertRaisesRegex(ValueError,"Archive bin"):
                    a.archive(base,self.data,self.groups)


if __name__ == "__main__":
    unittest.main()
