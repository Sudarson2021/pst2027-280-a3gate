"""Single-slot tests for the recording-only adapter."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_plan_adapter as a


class PlanAdapter(unittest.TestCase):
    def setUp(self):
        self.root = TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.actors = a.h.d4.actors()
        self.pair = a.h.vectors()[100]
        self.one, self.two = (a.h.issue(self.actors, 100, run=f"r{i}-p34", nonce=f"n{i}-34")
                              for i in (1,2))
        self.first, self.second = (a.m.root(*e[:3]) for e in (self.one,self.two))

    def compare(self, mode, events):
        return a.trial(Path(self.root.name)/mode, self.actors, self.first, self.second,
                       events, self.pair, mode)

    def test_approved_slot(self):
        self.assertEqual(self.compare("original", self.one),
                         ("RECORDED", "PENDING", "RECORD_AND_PROOF"))

    def test_same_quota_other_run(self):
        self.assertEqual(self.compare("other_run_baseline", self.two)[0], "RECORDED")
        self.assertEqual(self.compare("other_run", self.two),
                         ("PLAN_MISMATCH", "VERIFIED", "NO_RECORD"))

    def test_missing_plan(self):
        self.assertEqual(self.compare("missing_plan", self.one),
                         ("PLAN_MISSING", "VERIFIED", "NO_RECORD"))

    def test_changed_before_record(self):
        self.assertEqual(self.compare("changed_before_record", self.one),
                         ("PLAN_MISMATCH", "PENDING", "NO_RECORD"))

    def test_deleted_expectation_blocks_both_writes(self):
        with closing(sqlite3.connect(":memory:")) as db:
            for name in ("reservations", "byte_receipt"):
                db.execute(f"CREATE TABLE {name}(candidate TEXT)")
            a.install(db, self.first)
            db.execute("DELETE FROM expected")
            for name in ("reservations", "byte_receipt"):
                with self.assertRaisesRegex(sqlite3.IntegrityError, "PLAN_MISSING"):
                    db.execute(f"INSERT INTO {name} VALUES (?)", (self.first,))
                self.assertEqual(db.execute(f"SELECT * FROM {name}").fetchall(), [])

    def test_expected_candidate_must_be_unique(self):
        with self.assertRaisesRegex(ValueError, "Trial definition"):
            a.trial(Path(self.root.name)/"duplicate", self.actors, self.first, self.first,
                    self.one, self.pair, "original")

    def test_same_run_different_position(self):
        other_pos = a.h.issue(self.actors, 100, run="r1-p3", nonce="n1-3")
        self.assertEqual(self.compare("other_run", other_pos)[0], "PLAN_MISMATCH")


if __name__ == "__main__":
    unittest.main()
