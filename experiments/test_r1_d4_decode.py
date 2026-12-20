"""Unit checks for the offline cross-decoder report. No optional packages needed."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_decode as d


class CrossDecoder(unittest.TestCase):
    def test_reference(self):
        d.check_laptop()
        original = json.loads(d.first.pre.pinned(d.first.REFERENCE, d.PIN))
        r = json.loads(d.REF.read_bytes())
        self.assertEqual(r["sweep"], [row[:4] for row in original["sweep"]])
        self.assertEqual(r["equal_message_groups"], original["equal_message_groups"])
        self.assertEqual((r["message_matches"], r["distinct_messages"]), (103, 101))
        self.assertEqual((r["header_matches"], r["distinct_headers"]), (103, 1))
        self.assertEqual(r["separate_reencode_probe"], {"proposed_max": 20, "result": "INDEX_ERROR"})
        self.assertEqual((r["trailing_bits"], r["live_trials"]), (0, 0))

    def test_manifest_change(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / "codec.sha256").write_text("bad")
            with self.assertRaisesRegex(ValueError, "private manifest"):
                d.check_laptop(Path(tmp))

    def test_input_digest(self):
        with self.assertRaisesRegex(ValueError, "encoded input"):
            d.join(b"abc", 3, d.sha256(b"abd").hexdigest())

    def test_input_length(self):
        with self.assertRaisesRegex(ValueError, "encoded input"):
            d.join(b"abc", 2, d.sha256(b"abc").hexdigest())

    def test_partial_consumption(self):
        buf = Mock()
        buf.len_bit.return_value = 1
        with self.assertRaisesRegex(ValueError, "trailing bits"):
            d.compare_value(Mock(), buf, {})

    def test_structure_disagreement(self):
        buf, obj = Mock(), Mock()
        buf.len_bit.return_value = 0
        obj.get_val.return_value = {"style": 3, "max": 20}
        with self.assertRaisesRegex(ValueError, "structure mismatch"):
            d.compare_value(obj, buf, {"style": 2, "max": 20})

    def test_reencode_outcomes(self):
        obj, cursor = Mock(), Mock()
        cursor.return_value.len_bit.return_value = 0
        obj.get_val.return_value = {"max": 20}
        for encoded, result in [(b"a", "EQUAL"), (b"b", "DIFFERENT"), (IndexError(), "INDEX_ERROR")]:
            obj.to_aper.side_effect = [encoded]
            self.assertEqual(d.reverse_probe(obj, cursor, b"a", {"max": 20}), result)

    def test_decode_failure_propagates(self):
        obj = Mock()
        obj.from_aper.side_effect = IndexError()
        with self.assertRaises(IndexError):
            d.reverse_probe(obj, Mock(), b"a", {})


if __name__ == "__main__":
    unittest.main()
