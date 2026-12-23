"""Checks for the local byte handoff. No service or radio access."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_byte_handoff as h

w, m = h.writer, h.m


class ByteHandoff(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "case"
        self.actors = h.d4.actors()
        self.public = self.actors[1]
        self.pair = h.vectors()[20]
        self.events = h.issue(self.actors, 20)
        h.initialize(self.folder, self.public)

    def db(self):
        return closing(m.pilot.open_db(self.folder / "state.db"))

    def reserve(self):
        with self.db() as db:
            self.assertEqual(h.reserve(db, self.public, self.events, 20, self.pair), "RESERVED")

    def record(self, db, pair, tick=1001):
        return w.record(db, self.public, self.events[:-1], self.events[-1], *pair, lambda: tick)

    def test_reference_grid(self):
        doc = json.loads(h.REPORT.read_bytes())
        rows = doc["rows"]
        self.assertEqual(len(rows), 51)
        self.assertEqual(Counter(r[2] for r in rows), doc["outcomes"])
        self.assertEqual(doc["outcomes"]["RECORDED"], 5)
        self.assertEqual(doc["concurrent_pair"]["reopened_receipts"], 1)
        self.assertEqual(doc["e2ap_requests"], 0)
        for q in (20, 35, 50, 75, 100):
            cases = {name: (reason, total, seen) for value, name, reason, total, seen in rows if value == q}
            for other, pair in h.vectors().items():
                stamps = w.fingerprints(*pair)
                if q == other:
                    self.assertEqual(cases["clean"], ("RECORDED", 1, stamps))
                    self.assertEqual(cases["replay"], ("ALREADY_RECORDED", 1, stamps))
                    self.assertEqual(cases["other_run_same_bytes"], ("CANDIDATE", 0, stamps))
                else:
                    self.assertEqual(cases[f"message_{other}"], ("MESSAGE", 0, stamps))

    def test_exact_frame_boundaries(self):
        raw = w.frame(self.events, *self.pair)
        chain, cap, head, body = w.parse(raw)
        self.assertEqual((*chain, cap, head, body), (*self.events, *self.pair))
        for bad in (b"", raw[:-1], raw+b"x", bytes(w.LIMIT+1), w.LENGTHS.pack(1, 1, 0)+b"xx"):
            with self.assertRaises(ValueError):
                w.parse(bad)

    def test_wrong_input_never_reserves(self):
        before = h.snapshot(self.folder)
        with self.db() as db:
            for offered in (20.0, 101):
                with self.assertRaisesRegex(m.Denied, "INPUT_MISMATCH"):
                    h.reserve(db, self.public, self.events, offered, self.pair)
            with self.assertRaisesRegex(m.Denied, "MESSAGE"):
                h.reserve(db, self.public, self.events, 20, h.vectors()[35])
        self.assertEqual(h.snapshot(self.folder), before)

    def test_reserved_bytes_roll_back_with_state_update(self):
        before = h.snapshot(self.folder)
        with self.db() as db:
            db.execute("""CREATE TRIGGER stop_update BEFORE UPDATE ON targets
                        BEGIN SELECT RAISE(ABORT, 'stop update'); END""")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "stop update"):
                h.reserve(db, self.public, self.events, 20, self.pair)
        self.assertEqual(h.snapshot(self.folder), before)

    def test_same_length_byte_edit_and_changed_split(self):
        self.reserve()
        before = h.snapshot(self.folder)
        head, body = self.pair
        with self.db() as db:
            altered = bytes([body[0]^1]) + body[1:]
            self.assertEqual(self.record(db, (head, altered)), "MESSAGE")
            self.assertEqual(self.record(db, (head + body[:1], body[1:])), "HEADER")
        self.assertEqual(h.snapshot(self.folder), before)

    def test_time_boundary_after_lock(self):
        self.reserve()
        with self.db() as db:
            def clock():
                self.assertTrue(db.in_transaction)
                return 1050
            self.assertEqual(w.record(db, self.public, self.events[:-1], self.events[-1],
                                      *self.pair, clock), "CAP_TIME")
        self.assertEqual(h.snapshot(self.folder)[-1], [])

    def test_unknown_owner(self):
        self.reserve()
        with self.db() as db:
            db.execute("DELETE FROM owner")
            self.assertEqual(self.record(db, self.pair), "OWNER")
        self.assertEqual(h.snapshot(self.folder)[-1], [])

    def test_receipt_rollback(self):
        self.reserve()
        before = h.snapshot(self.folder)
        with self.db() as db:
            db.execute("""CREATE TRIGGER stop_insert AFTER INSERT ON byte_receipt
                        BEGIN SELECT RAISE(ABORT, 'stop receipt'); END""")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "stop receipt"):
                self.record(db, self.pair)
        self.assertEqual(h.snapshot(self.folder), before)

    def test_fresh_worker_and_replay(self):
        self.reserve()
        raw = w.frame(self.events, *self.pair)
        for expected in ("RECORDED", "ALREADY_RECORDED"):
            self.assertEqual(h.invoke(self.folder, raw, 1049)["result"], expected)
            self.assertEqual(h.snapshot(self.folder)[-1], [h.expected_receipt(self.events, self.pair)])


if __name__ == "__main__":
    unittest.main()
