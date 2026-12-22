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
