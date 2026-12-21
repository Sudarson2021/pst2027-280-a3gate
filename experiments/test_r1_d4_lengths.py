"""Tests of recorded quota lengths and the offline byte comparison."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_lengths as audit


class Lengths(unittest.TestCase):
    def test_archived_grid(self):
        reference = audit.archive()
        data = json.loads(audit.REPORT.read_bytes())
        self.assertEqual(data["pairs"], 103)
        self.assertEqual(data["outside_segments_matched"], 103)
        self.assertEqual(data["parameter_ids"], [11, 12, 13])
        self.assertEqual(data["asn1tools_report_sha256"], audit.previous.PIN)
        self.assertEqual(data["native_report_sha256"],
                         json.loads(audit.LAPTOP.read_bytes())["reference_sha256"])
        for q, row, native in zip(range(-1, 102), data["sweep"], reference["sweep"], strict=True):
            effective = min(100, max(q, 0))
            pos = int(effective > 0)
            self.assertEqual(row, [q, effective, [1, 1, 1], [0, pos, 0], 79, 76 + pos])
            self.assertEqual(native[:3], [q, effective, row[5]])
        self.assertEqual(data["total_length_difference"], sum(r[4]-r[5] for r in data["sweep"]))
        self.assertEqual([data[k] for k in ("zero_fields", "positive_fields",
                                          "total_length_difference")], [208, 101, 208])

    def test_keep_zero_and_positive_distinct(self):
        ratios = [0, 20, 0]
        left = audit.split(bytes([1, 0, 1, 20, 1, 0]), [(0, 1), (2, 1), (4, 1)], ratios)
        right = audit.split(bytes([0, 1, 20, 0]), [(0, 0), (1, 1), (3, 0)], ratios)
        audit.compare(left, right, ratios, 2)

    def test_wrong_field(self):
        with self.assertRaisesRegex(ValueError, "content value"):
            audit.split(bytes([0, 1, 20, 0]), [(0, 0), (1, 1), (3, 0)], [0, 21, 0])

    def test_overlap(self):
        with self.assertRaisesRegex(ValueError, "field offset"):
            audit.split(bytes(3), [(0, 0), (0, 0), (2, 0)], [0, 0, 0])

    def test_determinant(self):
        with self.assertRaisesRegex(ValueError, "length byte"):
            audit.split(bytes(4), [(0, 0), (1, 1), (3, 0)], [0, 0, 0])

    def test_outside_segments(self):
        with self.assertRaisesRegex(ValueError, "outside integer fields"):
            audit.compare(([1]*3, [b"a", b"", b"", b""]), ([0]*3, [b"", b"a", b"", b""]),
                          [0]*3, 3)

    def test_unexplained_difference(self):
        with self.assertRaisesRegex(ValueError, "unexplained length"):
            audit.compare(([1]*3, []), ([0]*3, []), [0]*3, 2)


if __name__ == "__main__":
    unittest.main()
