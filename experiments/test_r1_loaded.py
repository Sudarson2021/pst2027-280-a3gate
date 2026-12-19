import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r1_loaded import review, score


class Loaded(unittest.TestCase):
    def test_inclusive_limits(self):
        self.assertEqual(score([(50, 47), (50, 49)], [30, 30], [1, 1])["outcome"], "BASELINE_MATCH")

    def test_one_poor_bin(self):
        for n, peak, tx, rx, issue in [(49, 48, 35, 20, "sparse_slots"),
                                       (90, 46, 35, 20, "outside_reference"),
                                       (90, 50, 35, 20, "outside_reference"),
                                       (90, 48, 29, 20, "low_demand"),
                                       (90, 48, 35, 0, "no_delivery")]:
            result = score([(90, 48), (n, peak)], [35, tx], [26, rx])
            self.assertEqual(result["outcome"], "INCONCLUSIVE")
            self.assertEqual(result["bins"][1]["issues"], [issue])

    def test_fixed_anchor(self):
        w = Mock()
        w.traffic.side_effect = [([100, 7_000_000_000], ("5209", "10000")),
                                 ([500, 6_000_000_000], ("5209", "10000"))]
        w.windows.return_value = [(90, 48), (85, 48)]
        w.rates.return_value = [35, 35]
        review(Path("."), w)
        self.assertEqual(w.windows.call_args.args[1], 4_000_000_100)
        self.assertEqual([c.args[1] for c in w.rates.call_args_list], [4_000_000_100]*2)

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            score([(90, 48)], [35, 35], [25, 25])

    def test_flow_and_coverage(self):
        w = Mock()
        for flow, end in [(("5209", "12346"), 6_000_000_000), (("5209", "12345"), 4_000_000_000)]:
            w.traffic.side_effect = [([1, 6_000_000_000], ("5209", "12345")), ([2, end], flow)]
            with self.assertRaises(ValueError):
                review(Path("."), w)


if __name__ == "__main__":
    unittest.main()
