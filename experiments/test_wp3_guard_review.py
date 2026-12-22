"""Receipt, pair identity and figure consistency for the fixed 22 December replay."""
import json
from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_guard_review as review


class GuardReview(unittest.TestCase):
    def setUp(self):
        self.info = json.loads(review.RECEIPT.read_bytes())
        self.report = review.receipt(self.info)
        self.data = review.slices()

    def test_figure_and_bins(self):
        slots = review.compare(self.info, self.report, self.data)
        self.assertEqual(review.slot_counts(slots, 0), [85, 32])
        self.assertEqual(review.slot_counts(slots, 1), [65, 61])
        svg = review.figure(slots)
        self.assertEqual(svg, review.FIGURE.read_bytes())
        labels = [t.text for t in ElementTree.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")]
        for label in ("85", "32", "65", "61", "BLOCKED", "RESERVED"):
            self.assertIn(label, labels)

    def test_manifest(self):
        self.info["reconstructed_entries"]["tests.txt"] = "0"*64
        with self.assertRaisesRegex(ValueError, "Laptop manifest"):
            review.receipt(self.info)

    def test_schedule(self):
        rows = self.report["rows"]
        rows[0], rows[49] = rows[49], rows[0]
        with self.assertRaisesRegex(ValueError, "Schedule"):
            review.compare(self.info, self.report, self.data)

    def test_reassigned_block(self):
        rows = self.report["rows"]
        rows[64][7], rows[65][7] = rows[65][7], rows[64][7]
        with self.assertRaisesRegex(ValueError, "Decision"):
            review.compare(self.info, self.report, self.data)

    def test_shifted_boundary(self):
        self.data[65][4+4*3] = 31  # 19 + 31 reaches exactly 50
        with self.assertRaisesRegex(ValueError, "Coverage"):
            review.compare(self.info, self.report, self.data)

    def test_original_entry_mismatch(self):
        listing = "".join(f"{self.info['reconstructed_entries'][n]}  {n}\n" for n in review.FILES)
        with TemporaryDirectory() as folder:
            archive = Path(folder)
            (archive / "decisions.sha256").write_bytes(listing.encode())
            (archive / "environment.txt").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "environment.txt"):
                review.receipt(self.info, archive)


if __name__ == "__main__":
    unittest.main()
