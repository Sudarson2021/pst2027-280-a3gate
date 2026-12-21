"""Check archived results without requiring a compiler or codec package."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_native as d


def field(key, val):
    return {"ranParameter-ID": key, "ranParameter-valueType": {"ranP-Choice-ElementFalse":
            {"ranParameter-value": {"valueInt": val}}}}


class Native(unittest.TestCase):
    def test_prior(self):
        d.laptop()
        src = json.loads(d.c.pre.pinned(d.previous.REF, d.DECODE))
        record = json.loads((d.REF.parent / "r1_d4_decode_laptop_20261220.json").read_bytes())
        for k in ("message_matches", "trailing_bits", "separate_reencode_probe"):
            self.assertEqual(src[k], record[k])

    def test_wrong_prior(self):
        with TemporaryDirectory() as folder:
            (Path(folder) / "decode.sha256").write_text("wrong")
            with self.assertRaisesRegex(ValueError, "private manifest"):
                d.laptop(Path(folder))

    def test_archive(self):
        r = json.loads(d.REF.read_bytes())
        src = json.loads(d.c.pre.pinned(d.c.REFERENCE, d.previous.PIN))
        rows = r["sweep"]
        self.assertEqual([[a[0], a[2]] for a in src["sweep"]], [row[:2] for row in rows])
        self.assertEqual([row[0] for row in rows if row[2] == 76], [-1, 0])
        self.assertEqual(Counter(str(row[2]) for row in rows), r["native_message_lengths"])
        self.assertEqual(Counter(row[4] for row in rows), r["asn1tools_return"])
        self.assertEqual(sum(row[3] for row in rows), r["identical_message_bytes"])
        self.assertEqual(d.c.groups((row[0],row[5]) for row in rows), src["equal_message_groups"])
        self.assertEqual([row[3] for row in rows], [a[5] == b[5] for a,b in zip(src["sweep"],rows)])
        self.assertEqual(r["ocudu_commit"], d.OCUDU)
        self.assertEqual(r["source_manifest_sha256"],
                         d.sha256((d.HERE / "r1_d4_native_sources.sha256").read_bytes()).hexdigest())

    def test_order(self):
        self.assertEqual(d.native_ratios([field(12,20),field(13,0),field(11,0)]), [0,20,0])

    def test_ambiguous(self):
        for values in ([field(11,0)], [field(12,20),field(12,20)], [field(11,False)]):
            with self.assertRaises(ValueError):
                d.native_ratios(values)

    def test_reverse(self):
        decoder = Mock()
        decoder.decode.side_effect = [1, 2, ValueError("negative shift count"), ValueError("other")]
        for result in ("MATCH","DIFFERENT","VALUE_ERROR_NEGATIVE_SHIFT"):
            self.assertEqual(d.read_back(decoder,b"",1), result)
        with self.assertRaisesRegex(ValueError, "other"):
            d.read_back(decoder,b"",1)


if __name__ == "__main__":
    unittest.main()
