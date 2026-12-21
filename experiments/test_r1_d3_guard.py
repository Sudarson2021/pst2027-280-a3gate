"""Public arithmetic and synthetic coverage controls only."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_guard as g

B = g.BIN


class Guard(unittest.TestCase):
    def test_archive(self):
        g.verify_message()
        r = g.public_report()
        self.assertEqual(r, json.loads(g.REF.read_bytes()))
        self.assertEqual(r["empty_tail_bins"], 35)
        self.assertEqual(r["original_decision"], "INCONCLUSIVE")

    def test_wrong_pilot(self):
        t = g.read("d3_timing_20261219")
        t["pilot_manifest_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "pilot link"):
            g.bounds(g.read("d3_pilot_20261219"), t)

    def test_left_edge_included(self):
        self.assertEqual(g.empty_tail(0, 2*B), 1)
        self.assertEqual(g.empty_tail(-1, 2*B), 2)
        self.assertEqual(g.counts([0, B-1, B, 2*B], 2*B), [2, 1])

    def test_threshold_in_both_bins(self):
        for first, second, result in ((312, 314, False), (314, 312, False), (313, 313, True)):
            self.assertEqual(g.demand([0]*first + [B]*second, 2*B)[1], result)

    def test_cutoff_excludes_later_delivery(self):
        self.assertEqual(g.demand([0]*313 + [B]*312 + [2*B]*500, 2*B), ([313, 312], False))

    def test_ue_and_peaks_cannot_substitute(self):
        slots = [(i*g.MS, 10) for i in range(300)]
        r = g.sweep(slots, [0], [B, 2*B], B//2, 3*B)
        self.assertEqual(r["windows"], 1)
        self.assertEqual(r["empty_but_ue_and_low_peaks"], 1)
        self.assertEqual(r["guard_pass"], 0)

    def test_guard_can_pass_then_lose_demand(self):
        slots = [(i*g.MS, 10) for i in range(300)]
        tx = [B//2]*313 + [B+B//2]*313
        result = g.sweep(slots, tx, [B, 2*B], B//2, 3*B)
        self.assertEqual(result["guard_pass_then_unknown"], 1)

    def test_uninterrupted_positive_control(self):
        slots = [(i*g.MS, 10) for i in range(600)]
        tx = list(range(0, 6*B+1, 250000))
        r = g.sweep(slots, tx, tx, B//2, 6*B)
        self.assertEqual((r["windows"], r["guard_pass_then_low"]), (4, 4))

    def test_final_endpoint_requires_source_span(self):
        slots = [(i*g.MS, 10) for i in range(300)]
        tx = [0]*313 + [B]*313
        self.assertEqual(g.assess(slots, tx, tx, 2*B)["band"], "UNKNOWN")
        self.assertEqual(g.assess(slots, tx+[2*B], tx, 2*B)["band"], "LOW_BAND")


if __name__ == "__main__":
    unittest.main()
