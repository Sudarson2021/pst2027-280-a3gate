"""Offline approval and adapter boundary checks using the published codec table."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_trace as trace


class Trace(unittest.TestCase):
    def setUp(self):
        self.doc = trace.archived()
        self.header = self.doc["header_sha256"]

    def attempt(self, signed, proposed, offered=None, output=None):
        pack = Mock(return_value=output)
        with TemporaryDirectory() as folder:
            result = trace.trial(Path(folder)/"trial.sqlite", trace.actors(), signed,
                                 proposed, offered, pack, self.header)
        return result, pack

    def test_full_trace(self):
        result = trace.run()
        self.assertEqual(result, json.loads(trace.REPORT.read_bytes()))
        self.assertEqual(result["outcomes"], dict(RESERVED=5, POLICY=9, SCHEMA=1,
                         APPROVAL_BINDING=25, INPUT_MISMATCH=1, OUTPUT_MISMATCH=5))
        self.assertEqual(sum(row["pack_stage_calls"] for row in result["rows"]), 10)
        self.assertEqual([r["proposed_max"] for r in result["rows"] if r["reservations"]],
                         [20, 35, 50, 75, 100])
        self.assertEqual(result["e2ap_requests"], 0)

    def test_issuance_stops_before_codec(self):
        for signed, proposed, reason in ((101, 100, "APPROVAL_BINDING"), (100, 101, "POLICY"),
                                         (101, 101, "POLICY"), (-1, -1, "SCHEMA")):
            row, pack = self.attempt(signed, proposed)
            pack.assert_not_called()
            self.assertEqual(row["result"], reason)
            self.assertIsNone(row["capability_id"])
            self.assertEqual(row["reservations"], 0)

    def test_equal_message_requires_input_check(self):
        self.assertEqual(trace.lookup(self.doc, 100), trace.lookup(self.doc, 101))
        row, pack = self.attempt(100, 100, 101)
        pack.assert_not_called()
        self.assertIsNotNone(row["capability_id"])
        self.assertEqual(row["result"], "INPUT_MISMATCH")
        self.assertIsNone(row["output"])
        self.assertEqual(row["reopened_state"], "VERIFIED")

    def test_no_float_coercion(self):
        row, pack = self.attempt(20, 20, 20.0)
        pack.assert_not_called()
        self.assertEqual(row["result"], "INPUT_MISMATCH")

    def test_wrong_allowed_output(self):
        row, pack = self.attempt(100, 100, output=trace.lookup(self.doc, 20))
        pack.assert_called_once_with(100)
        self.assertEqual(row["result"], "OUTPUT_MISMATCH")
        self.assertEqual(row["reopened_state"], "VERIFIED")
        self.assertEqual(row["reservations"], 0)

    def test_header_message_length_and_ratios(self):
        output = trace.lookup(self.doc, 75)
        for key, value in (("header_sha256", "0"*64), ("message_sha256", "0"*64),
                           ("message_bytes", 78), ("ratios", [1,75,0]),
                           ("ratios", [0,75,1]), ("ratios", [0,75.0,0])):
            with self.subTest(key=key, value=value):
                self.assertFalse(trace.matches({**output, key:value}, 75, self.header))

    def test_output_selection_preserves_approval(self):
        good, _ = self.attempt(35, 35, output=trace.lookup(self.doc, 35))
        bad, _ = self.attempt(35, 35, output=trace.lookup(self.doc, 50))
        for key in ("candidate_id", "approval_id", "capability_id"):
            self.assertEqual(good[key], bad[key])
        self.assertEqual((good["result"], bad["result"]), ("RESERVED", "OUTPUT_MISMATCH"))
        self.assertEqual((good["reopened_state"], good["reservations"]), ("PENDING", 1))


if __name__ == "__main__":
    unittest.main()
