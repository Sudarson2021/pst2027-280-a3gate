"""No external dependencies for archived D4 checks."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_integer as d


class IntegerReference(unittest.TestCase):
    def test_signed_boundaries(self):
        expected = {-129: "02ff7f", -128: "0180", -1: "01ff", 0: "0100",
                    100: "0164", 127: "017f", 128: "020080", 255: "0200ff", 256: "020100"}
        for value, encoded in expected.items():
            self.assertEqual(d.integer(value).hex(), encoded)

    def test_short_form_scope(self):
        self.assertEqual(d.integer((1 << 1015)-1)[0], 127)
        for value in (True, 0.0, 1 << 1015):
            with self.assertRaises(ValueError):
                d.integer(value)

    def test_archive(self):
        reference = json.loads(d.REF.read_bytes())
        actual = d.replay()
        self.assertEqual(actual, reference["archive"])
        self.assertEqual(actual["distinct"]["zero_values"], 203)
        self.assertEqual(actual["proposals"]["zero_values"], 208)
        standalone = reference["standalone"]
        self.assertEqual(standalone["matching_encodings"],
                         [[v, d.integer(v).hex()] for v in (*range(101), *d.CONTROLS)])
        self.assertEqual(standalone["matches_per_encoder"], 108)

    def test_manifest(self):
        meta = d.load("lengths_laptop_20261221")
        meta["reconstructed_entries"]["tests.txt"] = "0"*64
        with self.assertRaisesRegex(ValueError, "manifest digest"):
            d.manifest(meta)

    def grid(self):
        return [d.load(name)["sweep"] for name in
                ("codec_20261220", "native_20261220", "lengths_20261221")]

    def test_changed_duplicate(self):
        a, b, t = self.grid()
        a[0][5] = "0"*64
        with self.assertRaisesRegex(ValueError, "split duplicate"):
            d.compare(a, b, t)

    def test_unexpected_native_group(self):
        a, b, t = self.grid()
        b[3][5] = b[2][5]
        with self.assertRaisesRegex(ValueError, "native digest group"):
            d.compare(a, b, t)

    def test_changed_width(self):
        a, b, t = self.grid()
        t[2][3][0] = 1
        with self.assertRaisesRegex(ValueError, "length accounting"):
            d.compare(a, b, t)

    def test_misplaced_width_same_total(self):
        a, b, t = self.grid()
        t[2][3] = [1, 0, 0]
        # Moving the octet preserves the aggregate count while changing both strata.
        result = d.compare(a, b, t)["proposals"]
        self.assertEqual(result["ocudu_width_matches"], 101)
        self.assertEqual(result["ocudu_positive_width_matches"], 100)
        self.assertEqual(result["ocudu_empty_zero_fields"], 207)

    def test_missing_pair(self):
        a, b, t = self.grid()
        with self.assertRaises(ValueError):
            d.compare(a, b, t[:-1])


if __name__ == "__main__":
    unittest.main()
