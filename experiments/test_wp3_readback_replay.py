"""Offline unit checks. No archived measurements are needed."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_readback_replay as r


class ReplayChecks(unittest.TestCase):
    def check_pair(self, old, recent, no_update, update):
        keys = {role: r.m.pilot.binding.Ed25519PrivateKey.generate()
                for role in ("sensor", "planner", "critic", "human", "gate")}
        public = {role: key.public_key() for role, key in keys.items()}
        with TemporaryDirectory() as folder:
            out = r.decisions(Path(folder), "fixture", 35,
                              r.views(old, recent, 250*r.MS), keys, public)
        self.assertEqual(out, dict(masked="RESERVED", no_refresh=no_update, refresh=update))

    def test_qualified_update(self):
        self.check_pair("VERIFIED", "VERIFIED", "STATE_STALE", "RESERVED")

    def test_uncertainty_persists(self):
        self.check_pair("UNKNOWN", "VERIFIED", "STATE_BLOCKED", "STATE_BLOCKED")

    def test_uncertain_refresh(self):
        self.check_pair("VERIFIED", "UNKNOWN", "STATE_STALE", "STATE_BLOCKED")

    def test_candidate_requires_review(self):
        self.check_pair("VERIFIED", "DIVERGED", "STATE_STALE", "STATE_BLOCKED")

    def test_overlap(self):
        with self.assertRaises(ValueError):
            r.views("VERIFIED", "VERIFIED", 250*r.MS-1)

    def test_coverage_boundary(self):
        a = (50, 10, 30, 1)
        b = (49, 10, 30, 1)
        self.assertEqual(r.sweep.classify(20, 10, [a, a], 1)[0], "VERIFIED")
        self.assertEqual(r.sweep.classify(20, 10, [a, b], 1)[1], "sparse_slots")


if __name__ == "__main__":
    unittest.main()
