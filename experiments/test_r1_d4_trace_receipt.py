from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_trace_receipt as receipt


class TraceReceipt(unittest.TestCase):
    def setUp(self):
        self.meta = json.loads(receipt.META.read_bytes())
        self.raw = receipt.TRACE.read_bytes()
        self.report = json.loads(self.raw)

    def test_transcript(self):
        files = receipt.reconstruct(self.meta, self.raw)
        self.assertEqual(files["trace.json"], self.raw)
        receipt.compare(self.meta, self.report)

    def test_archive_record_links(self):
        # Check the operator report against public data. Private files are checked on the laptop.
        record = json.loads((receipt.E / "r1_d4_trace_archive_20261222.json").read_bytes())
        files = receipt.reconstruct(self.meta, self.raw)
        listing = files.pop("trace.sha256")
        self.assertEqual(record["receipt"], receipt.META.name)
        self.assertEqual(record["receipt_sha256"], sha256(receipt.META.read_bytes()).hexdigest())
        self.assertEqual(record["encoder_commit"], self.meta["commit"])
        self.assertEqual(record["original_manifest_sha256"], sha256(listing).hexdigest())
        self.assertIs(record["original_manifest_matched"], True)
        self.assertEqual(record["original_files_matched"], list(files))
        self.assertEqual(record["existing_synthetic_cases"], len(self.report["rows"]))
        outcomes = self.report["outcomes"]
        self.assertEqual(record["substitutions_with_matching_approval_content"],
                         outcomes["INPUT_MISMATCH"] + outcomes["OUTPUT_MISMATCH"])
        self.assertEqual((record["new_cases"], record["new_radio_trials"]), (0, 0))
        self.assertIs(record["encoder_executed_in_this_check"], False)
        self.assertEqual((record["live_d4"], record["G2"]), ("OPEN", "OPEN"))

    def test_reordered_tests(self):
        self.meta["test_names"].reverse()
        with self.assertRaisesRegex(ValueError, "digests"):
            receipt.reconstruct(self.meta, self.raw)

    def test_changed_bytes(self):
        with self.assertRaisesRegex(ValueError, "digests"):
            receipt.reconstruct(self.meta, self.raw + b"\n")

    def test_different_approval_same_counts(self):
        self.report["rows"][-1]["approval_id"] = self.report["rows"][0]["approval_id"]
        with self.assertRaisesRegex(ValueError, "approval"):
            receipt.compare(self.meta, self.report)

    def test_no_live_claim(self):
        self.meta["live_d4"] = "CLOSED"
        with self.assertRaisesRegex(ValueError, "Scope"):
            receipt.compare(self.meta, self.report)


if __name__ == "__main__":
    unittest.main()
