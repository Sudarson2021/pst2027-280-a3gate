"""The two WP3 designs share the one-commit cases at each exit point."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_storage_review as review


class StorageReview(unittest.TestCase):
    def setUp(self):
        self.old, self.new = [json.loads((review.E / f"wp3_receipt_{k}_20261227.json").read_bytes())
                              for k in review.ARCHIVES]
        self.meta = json.loads((review.E / "wp3_receipt_storage_laptop_20261227.json").read_bytes())

    def test_combined_table(self):
        self.assertEqual(review.review(), [["before_commit", 0, 0, 0], ["after_commit", 0, 5, 0],
                                           ["before_reply", 0, 5, 5], ["normal", 0, 5, 5]])

    def test_archive_layout(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            files = review.reconstruct("storage", self.meta)
            for name, data in files.items():
                (folder/name).write_bytes(data)
            self.assertEqual(review.review(folder), review.review())
            for name, data in files.items():
                (folder/name).write_bytes(b"!" + data[1:])
                with self.assertRaises(ValueError):
                    review.review(folder)
                (folder/name).write_bytes(data)
            (folder/"results.json").unlink()
            with self.assertRaises(ValueError):
                review.review(folder)

    def test_shared_outcome_reassigned(self):
        self.new["pairs"][1][4] = "RECORD_ONLY"
        with self.assertRaisesRegex(ValueError, "Shared condition"):
            review.compare(self.old, self.new)

    def test_second_transaction_same_total_wrong_cut(self):
        a, b = self.new["pairs"][1:3]
        a[-1], b[-1] = b[-1], a[-1]
        with self.assertRaisesRegex(ValueError, "Outcome"):
            review.compare(self.old, self.new)

    def test_missing_pair(self):
        self.new["pairs"].pop()
        with self.assertRaises(ValueError):
            review.compare(self.old, self.new)

    def test_replies_are_separate(self):
        self.old["rows"][3][-2] = False
        with self.assertRaisesRegex(ValueError, "Outcome"):
            review.compare(self.old, self.new)

    def test_prior_manifest_change(self):
        self.meta["prior_recovery_manifest_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "Prior linkage"):
            review.reconstruct("storage", self.meta)

    def test_live_claim_rejected(self):
        self.new["target_after"] = "VERIFIED"
        with self.assertRaisesRegex(ValueError, "Result scope"):
            review.compare(self.old, self.new)


if __name__ == "__main__":
    unittest.main()
