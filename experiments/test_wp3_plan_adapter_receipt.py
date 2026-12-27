"""Validate the reported laptop adapter run without requiring private files."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_plan_adapter as adapter

attr = adapter.attr
LAPTOP = adapter.REPORT.with_name("wp3_plan_adapter_laptop_20261227.json")
PIN = "8b0d1f62c87a7a46d666ed86d67fefbdc06ca97200162b175e0f0e293101e5e1"


def receipt(meta):
    files, listing = attr.reconstruct(meta, adapter.REPORT, PIN)
    prior = attr.laptop_receipt(json.loads(attr.LAPTOP.read_bytes()))
    report = json.loads(files["results.json"])
    adapter.check(meta["environment"][:2] == [meta["commit"], meta["utc"]] and
                  meta["public_manifest_sha256"] ==
                  "1911fd703352cbb68c7db8b6c10cf440e9cc41873d8c405dcb79b3d83bab47cc" and
                  meta["result_table"] == adapter.REPORT.name and
                  meta["tests_passed"] == sum(t.endswith(" ... ok") for t in meta["tests"]) == 7 and
                  meta["prior_attribution_manifest_sha256"] == attr.ATTRIBUTION_PIN and
                  meta["prior_files_matched"] == len(prior)-1 == 4, "Laptop provenance")
    rows = report["rows"]
    adapter.check(rows == [[case, *outcome, 100] for case, outcome in adapter.EXPECTED.items()] and
                  meta["summary"][2:-1] == [" ".join(report["columns"])] +
                  [" ".join(map(str,row)) for row in rows] and
                  meta["synthetic_trials"] == report["synthetic_trials"] ==
                  sum(row[-1] for row in rows) == 500, "Adapter outcomes")
    for doc in (meta, report):
        adapter.check(doc["e2_requests"] == doc["new_radio_trials"] == 0 and
                      doc["deployment"] == "UNVERIFIED" and doc["live_D4"] == doc["G2"] == "OPEN",
                      "Adapter scope")
    return {**files, "adapter.sha256": listing}


class AdapterReceipt(unittest.TestCase):
    def setUp(self):
        self.meta = json.loads(LAPTOP.read_bytes())

    def test_four_artifacts_and_manifest(self):
        files = receipt(self.meta)
        self.assertEqual(len(files), 5)
        self.assertEqual(files["results.json"], adapter.REPORT.read_bytes())

    def test_transcript_change(self):
        for field in ("environment", "tests", "summary"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "Laptop manifest"):
                receipt({**self.meta, field: self.meta[field][:-1]})

    def test_inconsistent_claims(self):
        for field, value in (("deployment", "VERIFIED"), ("live_D4", "CLOSED"), ("G2", "CLOSED"),
                             ("synthetic_trials", 1000), ("new_radio_trials", 500),
                             ("e2_requests", 1), ("prior_files_matched", 3), ("tests_passed", 8),
                             ("prior_attribution_manifest_sha256", "0"*64)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                receipt({**self.meta, field: value})

    def test_same_size_file_change(self):
        files = receipt(self.meta)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in files.items():
                (root/name).write_bytes(data)
            attr.original(root, files)
            (root/"summary.txt").write_bytes(files["summary.txt"].replace(b"PENDING", b"UNKNOWN"))
            with self.assertRaisesRegex(ValueError, "summary.txt"):
                attr.original(root, files)


if __name__ == "__main__":
    unittest.main()
