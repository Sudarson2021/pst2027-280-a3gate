"""Regression tests for the fixed pilot, separate from the admission rules."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wp3_paired as p


class PairedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = p.run()
        cls.keys = {name: p.m.pilot.binding.Ed25519PrivateKey.generate()
                    for name in ("sensor", "planner", "critic", "human", "gate")}

    def test_pairs_differ_only_in_approval_or_nonce(self):
        for field in ("run", "quota", "target", "sample"):
            old = p.fixture(field + "_old", self.keys)
            new = p.fixture(field + "_renewed", self.keys)
            self.assertNotEqual(old.chain[3], new.chain[3])
            self.assertEqual(replace(old, chain=(*old.chain[:3], new.chain[3])), new)
        used = p.fixture("other_cell_used_nonce", self.keys)
        self.assertEqual(replace(used, nonce="N2"), p.fixture("other_cell_fresh", self.keys))

    def test_admissions_by_case(self):
        rows = self.report["pairs"]
        self.assertEqual(len(rows), 32)
        block = {r["fixture"] for r in rows if r["expected"] == "BLOCK"}
        graph = {"age_101", "future_sample", "ages_during_release", "self_approval",
                 "critic_wrong_role", "unsupported_claim", "open_objection", "broken_parent"}
        state = {"pending", "unknown", "diverged", "lease_boundary"}
        b0 = {"boolean_quota"}
        b1 = b0 | {"quota_101"}
        b2 = b1 | {"bad_approval"}
        b3 = b2 | {"policy_changed", "version_changed", "lease_boundary", "request_repeat"}
        rejected = dict(B0=b0, B1=b1, B2=b2, B3=b3, B4=b3, minus_graph=block-graph,
                        minus_readback=block-state, Full=block)
        for r in rows:
            self.assertEqual(set(r["reasons"]), set(rejected))
            for arm, reason in r["reasons"].items():
                self.assertEqual(reason in ("ALLOW", "reserve/RESERVED"),
                                 r["fixture"] not in rejected[arm], (arm, r["fixture"]))

    def test_scorer_with_reversed_labels(self):
        inverted = [dict(r, expected="BLOCK" if r["expected"] == "ALLOW" else "ALLOW")
                    for r in self.report["pairs"]]
        errors = p.score(inverted)["Full"]
        self.assertEqual(len(errors["admitted_block_cases"]), 8)
        self.assertEqual(len(errors["rejected_allow_cases"]), 24)

    def test_archived_report(self):
        archive = HERE.parent / "evidence" / "wp3_paired_20261218.json"
        self.assertEqual(self.report, json.loads(archive.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
