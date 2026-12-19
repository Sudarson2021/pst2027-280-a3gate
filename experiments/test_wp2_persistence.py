from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wp2_persistence import screen, command_status, MS


class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.bins = [(50, 11, 30, 1)] * 40

    def rows(self, gap=None):
        return list(screen(20, 10, self.bins, gap))

    def test_window_edges_and_inclusive_limits(self):
        rows = self.rows(4250*MS)
        self.assertEqual([x[0] for x in rows], list(range(250, 4051, 100)))
        self.assertEqual(command_status([x[1] for x in rows]), "ALL_MATCH")

    def test_adjacent_overshoot_across_pair_boundary(self):
        self.bins[1:3] = [(50, 12, 30, 1)]*2
        rows = self.rows()
        self.assertEqual([x[0] for x in rows if x[1]=="CANDIDATE"], [350])
        self.assertEqual(command_status([x[1] for x in rows]), "CANDIDATE")

    def test_isolated_overshoot(self):
        self.bins[2] = (60, 12, 35, 1)
        self.assertEqual(command_status([x[1] for x in self.rows()]), "UNKNOWN")

    def test_coverage_demand_delivery(self):
        for item, why in [(None, "incomplete_traffic_interval"), ((49,12,35,1),"sparse_slots"),
                          ((50,12,29.999,1),"low_source_demand"), ((50,12,35,0),"missing_ue_delivery")]:
            self.bins[:2] = [item, (50,12,35,1)]
            self.assertEqual(self.rows()[0][1:3], ("UNKNOWN",why))

    def test_restoration_outside_band(self):
        rows = list(screen(100, 48, [(80, 50, 35, 20)]*40))
        self.assertEqual(command_status([x[1] for x in rows]), "UNKNOWN")

    def test_one_nanosecond_overlap(self):
        rows = self.rows(4250*MS-1)
        self.assertEqual(rows[-1][1:3], ("UNKNOWN","next_request"))
        self.assertEqual(rows[-2][1], "MATCH")

    def test_incomplete_series(self):
        with self.assertRaises(ValueError):
            list(screen(20, 10, self.bins[:-1]))


if __name__ == "__main__":
    unittest.main()
