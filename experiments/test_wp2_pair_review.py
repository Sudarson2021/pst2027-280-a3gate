"""Exercise the public summary and the archive checker with synthetic files."""
import csv
import shutil
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_r1_paired_effects as fixture
import wp2_pair_review as review


class Review(unittest.TestCase):
    def setUp(self):
        self.doc = review.read("wp2_paired_20261222.json")
        self.ref, self.groups = review.public(self.doc)
        data = fixture.Paired()
        data.setUp()
        self.rows = data.rows
        restores = self.ref["restores"]
        for run, offset in [(1, 2), (2, 10)]:
            for pos, slots in zip(restores["attempts"], restores[f"run{run}_new_dl_slots"], strict=True):
                self.rows[pos-1][offset], self.rows[pos-1][offset+4] = slots
        self.rows[8] = [9,20,96,10,364,62,91,10,365,63,96,10,365,63,90,10,360,60]
        stream = StringIO()
        csv.writer(stream, lineterminator="\n").writerows([review.pairs.HEADER, *self.rows])
        self.raw = stream.getvalue().encode()

    def compare(self):
        return review.compare(self.rows, self.ref, self.groups, self.doc)

    def test_exception_and_rates(self):
        rows = self.compare()
        self.assertEqual(rows[33], (34, 100, 14256, 26784, 12528, False))
        self.assertEqual(sum(r[-1] for r in rows), 49)
        self.assertEqual(review.parse(self.raw), self.rows)

    def test_independent_observation(self):
        self.rows[8][-1] += 1
        with self.assertRaisesRegex(ValueError, "Attempt 9 mismatch"):
            self.compare()

    def test_report_receipt(self):
        review.receipt(self.doc, review.E/"wp2_paired_20261222")
        self.doc["csv_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "Report entry"):
            review.receipt(self.doc, review.E/"wp2_paired_20261222")

    def test_counts_reassigned(self):
        self.doc["rows"][0][3], self.doc["rows"][4][3] = 9, 10
        with self.assertRaisesRegex(ValueError, "Pair counts"):
            review.public(self.doc)

    def test_previous_link(self):
        self.doc["field_manifest_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "Archive links"):
            review.public(self.doc)

    def test_identical_but_off_reference(self):
        self.rows[0][3] += 1
        self.rows[0][11] += 1
        with self.assertRaisesRegex(ValueError, "Paired effects"):
            self.compare()

    def test_restore_coverage_change(self):
        self.rows[-1][2] += 1
        with self.assertRaisesRegex(ValueError, "Restoration slots"):
            self.compare()

    def test_malformed_export(self):
        for raw in (self.raw.replace(b"1,20,", b"01,20,", 1),
                    self.raw.replace(b"1,20,", b"1,20.0,", 1),
                    self.raw.rsplit(b"\n", 2)[0]+b"\n", self.raw+b"extra\n"):
            with self.assertRaises(ValueError):
                review.parse(raw)

    def test_archive_and_rate_summary(self):
        folder = review.E/"wp2_paired_20261222"
        raw = review.receipt(self.doc, folder)
        rows = review.compare(review.parse(raw), self.ref, self.groups, self.doc)
        self.assertEqual(review.describe(rows), self.doc["delivery_kbps"])
        self.assertEqual(rows[-1], (50, 100, 16464, 25680, 9216, True))
        with TemporaryDirectory() as tmp:
            copy = Path(tmp)/"copy"
            shutil.copytree(folder, copy)
            (copy/"paired.csv").write_bytes(raw+b"\n")
            with self.assertRaisesRegex(ValueError, "Changed laptop files"):
                review.archive(copy)
            (copy/"paired.sha256").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Wrong laptop manifest"):
                review.archive(copy)

    def test_tied_gaps(self):
        rows = [(1,20,96,144,48,True), (2,20,144,96,48,True)]
        self.assertEqual(review.describe(rows)["all"]["maxima"], [[1,96,144],[2,144,96]])


if __name__ == "__main__":
    unittest.main()
