import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_r1_d3_timing as a

MS = a.MS


class Timing(unittest.TestCase):
    def test_half_open(self):
        self.assertEqual(a.counts([0, 1, 100*MS-1, 100*MS, 200*MS-1, 200*MS], 200*MS), [3, 2])

    def test_early_tail(self):
        r = a.diagnose([1, 800*MS-1], [800*MS, 950*MS], 0, 1000*MS, 1)
        self.assertEqual(r["finding"], "LAST_CAPTURED_SOURCE_BEFORE_WINDOW")
        self.assertEqual(r["ue_counts"], [1, 1])
        self.assertEqual(r["source_counts"], [0, 0])

    def test_gap(self):
        r = a.diagnose([1, 1000*MS], [1], 0, 1000*MS, 1)
        self.assertEqual(r["finding"], "SOURCE_GAP_WITH_LATER_PACKET")

    def test_partial_bin(self):
        r = a.diagnose([1, 800*MS], [1], 0, 1000*MS, 1)
        self.assertEqual(r["finding"], "SOURCE_PACKET_IN_WINDOW")
        self.assertEqual(r["source_counts"], [1, 0])

    def test_missing_or_unsorted(self):
        for stream in ([], [2, 1]):
            with self.assertRaises(ValueError):
                a.counts(stream, 1000*MS)

    def test_mismatched_markers(self):
        ref = json.loads(a.REFERENCE.read_text())["timeline_ns"]
        rows = [f"{stamp} {i} {name}" for i, (name, stamp) in enumerate(ref.items())]
        e = {k+"_span": [ref["send_"+k], ref["finished_"+k]] for k in ("cap", "restore")}
        e["stop_ns"] = ref["gnb_SIGINT_request"]
        a.timeline(rows, ref, e)
        for wrong in (rows[:-1], rows[::-1], [rows[0], rows[1].replace(" 1 ", " 0 ")]+rows[2:]):
            with self.assertRaises(ValueError):
                a.timeline(wrong, ref, e)
        with self.assertRaises(ValueError):
            a.timeline(rows, ref, dict(e, stop_ns=e["stop_ns"]+1))

    def test_transcript(self):
        p = json.loads(a.REFERENCE.read_text())
        t = p["timeline_ns"]
        self.assertEqual(t["gnb_SIGINT_request"]-t["baseline"], 34_238_138_763)
        for key in ("cap", "restore"):
            event = p["observations"][key]
            self.assertEqual((event["ack_ns"]-event["request_ns"])/MS, event["request_to_ack_ms"])
        for w in p["windows"].values():
            self.assertEqual(a.m.classify(w["bins"]), w["band"])
            for row in w["bins"]:
                for rate in row[2:]:
                    self.assertAlmostEqual(rate/0.096, round(rate/0.096))


if __name__ == "__main__":
    unittest.main()
