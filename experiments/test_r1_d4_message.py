"""Regression checks for the fixed, offline D4 message reference."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_message as d


class Message(unittest.TestCase):
    def grid(self):
        return [d.read(name)["sweep"] for name in
                ("codec_20261220", "native_20261220", "lengths_20261221")]

    def test_fixed_tree_including_octet_string_choices(self):
        # Original 20% case from the pre-existing asn1tools archive.
        self.assertEqual(d.reference(20), (79,
            "db6628501f405d71f6871c23fe7cccd288e3ec767f093c239bae5b35b145a137"))

    def test_scope(self):
        for value in (False, -1, 101, 50.0):
            with self.assertRaisesRegex(ValueError, "effective maximum"):
                d.reference(value)

    def test_reference(self):
        result = d.run()
        self.assertEqual(result, json.loads(d.REF.read_bytes()))
        for k, n in (("proposals", 103), ("distinct", 101)):
            self.assertEqual(result["counts"][k],
                             dict(messages=n, asn1tools_matches=n, ocudu_matches=0))
        self.assertEqual([r[0] for r in result["rows"]], list(range(101)))

    def test_reordered_cases(self):
        a, b, t = self.grid()
        b.reverse()
        with self.assertRaisesRegex(ValueError, "proposal"):
            d.compare(a, b, t)

    def test_inconsistent_duplicate(self):
        a, b, t = self.grid()
        b[0][5] = "0"*64
        with self.assertRaisesRegex(ValueError, "inconsistent duplicate"):
            d.compare(a, b, t)

    def test_digest_matters_at_fixed_length(self):
        a, b, t = self.grid()
        a[21][5] = "0"*64
        counts, rows = d.compare(a, b, t)
        self.assertFalse(rows[20][3])
        self.assertEqual(counts["distinct"]["asn1tools_matches"], 100)

    def test_matching_native_control(self):
        a, b, t = self.grid()
        b[21][2], b[21][5] = a[21][4:]
        t[21][5] = b[21][2]
        counts, rows = d.compare(a, b, t)
        self.assertTrue(rows[20][4])
        self.assertEqual(counts["distinct"]["ocudu_matches"], 1)

    def test_missing_row(self):
        a, b, t = self.grid()
        with self.assertRaises(ValueError):
            d.compare(a, b, t[:-1])

    def test_wrong_manifest(self):
        meta = d.read("integer_laptop_20261221")
        meta["reconstructed_entries"]["tests.txt"] = "0"*64
        with self.assertRaisesRegex(ValueError, "manifest"):
            d.laptop(meta)


if __name__ == "__main__":
    unittest.main()
