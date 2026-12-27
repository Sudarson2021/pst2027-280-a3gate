"""Regression tests for the archived recovery receipt and storage control."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_receipt_storage as s

r = s.recovery


class Storage(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.meta = json.loads(s.META.read_bytes())
        self.reference = s.prior()
        self.doc = json.loads(s.REPORT.read_bytes())
        self.rows = [[q, mode, cut, reply, outcome]
                     for q, cut, a, b, x, y in self.doc["pairs"]
                     for mode, reply, outcome in zip(s.MODES, [a,b], [x,y], strict=True)]

    def test_reconstructed_archive(self):
        files = s.reconstruct(self.meta)
        for name, data in files.items():
            (self.folder/name).write_bytes(data)
        self.assertEqual(s.prior(self.folder), self.reference)
        for name, data in files.items():
            (self.folder/name).write_bytes(data[:-1])
            with self.assertRaises(ValueError):
                s.prior(self.folder)
            (self.folder/name).write_bytes(data)

    def test_relabelled_evidence(self):
        self.meta["live_writer"] = "VERIFIED"
        with self.assertRaisesRegex(ValueError, "metadata"):
            s.reconstruct(self.meta)

    def test_replaced_test_log(self):
        self.meta["tests"][0] += " changed"
        with self.assertRaisesRegex(ValueError, "manifest"):
            s.reconstruct(self.meta)

    def test_paired_reference(self):
        self.assertEqual(s.compare(self.rows, self.reference), self.doc)
        different = [(q, cut) for q, cut, a, b, x, y in self.doc["pairs"] if x != y]
        self.assertEqual(different, [(q, "after_commit") for q in (20,35,50,75,100)])

    def test_cut_swap_same_total(self):
        self.rows[3][-1], self.rows[5][-1] = self.rows[5][-1], self.rows[3][-1]
        with self.assertRaises(ValueError):
            s.compare(self.rows, self.reference)

    def test_missing_or_reordered(self):
        for rows in (self.rows[:-1], self.rows[2:] + self.rows[:2]):
            with self.assertRaises(ValueError):
                s.compare(rows, self.reference)

    def test_reply_type(self):
        self.rows[1][3] = 0
        with self.assertRaises(ValueError):
            s.compare(self.rows, self.reference)

    def test_second_commit_refuses_missing_first(self):
        with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
            db.execute("CREATE TABLE byte_receipt(nonce TEXT)")
            db.execute("CREATE TABLE local_proof(nonce TEXT,signature TEXT)")
            with self.assertRaisesRegex(ValueError, "Missing first"):
                r.store_separately(db, ("n", "fixture"))
            self.assertFalse(db.in_transaction)
            db.execute("BEGIN")
            db.execute("INSERT INTO byte_receipt VALUES ('n')")
            with self.assertRaisesRegex(ValueError, "completed first"):
                r.store_separately(db, ("n", "fixture"))
            db.rollback()

    def test_second_write_fails_after_first_commit(self):
        path = self.folder/"failure.db"
        with closing(r.m.pilot.open_db(path)) as db:
            db.execute("CREATE TABLE byte_receipt(nonce TEXT)")
            db.execute("CREATE TABLE local_proof(nonce TEXT,signature TEXT)")
            db.execute("INSERT INTO byte_receipt VALUES ('n')")
            db.execute("""CREATE TRIGGER stop AFTER INSERT ON local_proof BEGIN
                        SELECT RAISE(ABORT, 'fixture'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                r.store_separately(db, ("n", "fixture"))
            self.assertFalse(db.in_transaction)
        with closing(r.m.pilot.open_db(path)) as db:
            self.assertEqual(db.execute("SELECT * FROM byte_receipt").fetchall(), [("n",)])
            self.assertEqual(db.execute("SELECT * FROM local_proof").fetchall(), [])

    def test_worker_paths(self):
        pair = r.h.vectors()[20]
        for i, (cut, want) in enumerate(s.PLAN.items()):
            observed = r.trial(self.folder/str(i), 20, pair, r.SPLIT, cut)
            self.assertEqual(observed[3:], [want[0], want[2]])


if __name__ == "__main__":
    unittest.main()
