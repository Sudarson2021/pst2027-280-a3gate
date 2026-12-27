"""Checks for local receipt recovery using synthetic inputs only."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_receipt_recovery as r

h, sw = r.h, r.sw


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        path = self.root/"db"
        self.actors = h.d4.actors()
        self.pair = h.vectors()[20]
        self.events = h.prepare(path, self.actors, 20, self.pair)
        self.signer = sw.Ed25519PrivateKey.generate()
        self.raw = h.writer.frame(self.events, *self.pair)
        self.ticket = r.link.assign(self.actors[0]["gate"], sw.key_id(self.signer.public_key()), self.raw)
        self.path = path/"state.db"
        with self.db() as db:
            db.execute("CREATE TABLE local_proof(nonce TEXT PRIMARY KEY, signature TEXT NOT NULL)")

    def db(self):
        return closing(r.m.pilot.open_db(self.path))

    def record(self):
        def stage(db, nonce):
            r.stage(db, nonce, self.signer, self.ticket)
        with self.db() as db:
            return sw.record_assigned(db, self.actors[1], self.signer, self.ticket,
                                      self.raw, stage=stage)

    def lookup(self):
        with self.db() as db:
            return r.recover(db, self.actors[1], self.events, self.pair, self.ticket)

    def test_complete_grid(self):
        rows = json.loads(r.REPORT.read_bytes())["rows"]
        self.assertEqual(len(rows), 40)
        for mode in r.MODES:
            chosen = [x for x in rows if x[1] == mode]
            self.assertEqual([(q, cut) for q, _, cut, _, _ in chosen],
                             [(q, cut) for q in (20, 35, 50, 75, 100) for cut in r.CUTS])
            self.assertEqual(sum(x[3] for x in chosen), 5)
            self.assertEqual(sum(x[4]=="NO_RECORD" for x in chosen), 5)
            self.assertEqual(sum(x[4]=="RECORD_AND_PROOF" for x in chosen),
                             15 if mode == "same_transaction" else 0)

    def test_real_worker_exit(self):
        for mode, outcome in zip(r.MODES, ("RECORD_ONLY", "RECORD_AND_PROOF"), strict=True):
            row = r.trial(self.root/mode, 20, self.pair, mode, "after_commit")
            self.assertEqual(row[3:], [False, outcome])
        row = r.trial(self.root/"rollback", 20, self.pair, "same_transaction", "before_commit")
        self.assertEqual(row[3:], [False, "NO_RECORD"])

    def test_retained_and_repeated(self):
        self.assertEqual(self.record(), "RECORDED")
        original = self.lookup()
        self.assertEqual(original[0], "RECORD_AND_PROOF")
        self.assertEqual(self.record(), "ALREADY_RECORDED")
        self.assertEqual(self.lookup(), original)

    def test_insert_error_rolls_back_both(self):
        with self.db() as db:
            db.execute("""CREATE TRIGGER fail AFTER INSERT ON local_proof BEGIN
                       SELECT RAISE(ABORT, 'fixture'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.record()
        self.assertEqual(self.lookup(), ("NO_RECORD", None))

    def test_signature_missing(self):
        self.record()
        with self.db() as db:
            db.execute("DELETE FROM local_proof")
        self.assertEqual(self.lookup(), ("RECORD_ONLY", None))

    def test_orphan_rejected(self):
        self.record()
        with self.db() as db:
            db.execute("DELETE FROM byte_receipt")
        with self.assertRaisesRegex(ValueError, "Orphan"):
            self.lookup()

    def test_wrong_record(self):
        self.record()
        with self.db() as db:
            db.execute("UPDATE byte_receipt SET quota=35")
        with self.assertRaisesRegex(ValueError, "Wrong committed record"):
            self.lookup()

    def test_wrong_nonce(self):
        self.record()
        with self.db() as db:
            db.execute("UPDATE local_proof SET nonce='other'")
        with self.assertRaisesRegex(ValueError, "Proof ownership"):
            self.lookup()

    def test_post_commit_statement_cannot_replace_prepared(self):
        self.record()
        post = self.signer.sign(sw.signed_input("writer-receipt-v1", sw.statement(self.ticket)))
        with self.db() as db:
            db.execute("UPDATE local_proof SET signature=?", (post.hex(),))
        with self.assertRaisesRegex(ValueError, "Stored signature"):
            self.lookup()

    def test_assignment_changed(self):
        self.record()
        self.ticket = r.link.assign(self.actors[0]["gate"], sw.key_id(self.signer.public_key()),
                                    self.raw + b"x")
        with self.assertRaisesRegex(ValueError, "Ticket"):
            self.lookup()

    def test_prior_files(self):
        r.prior()
        meta = json.loads(r.META.read_bytes())
        (self.root/"environment.txt").write_text("\n".join([meta["commit"], meta["utc"],
                                                            *meta["environment"]])+"\n")
        shutil.copytree(r.link.ARCHIVE, self.root/"run")
        for name in ("tests.txt", "summary.txt", "verification.txt"):
            (self.root/name).write_text("synthetic\n")
        listing = "".join(f"{sha256((self.root/name).read_bytes()).hexdigest()}  {name}\n"
                          for name in r.FILES).encode()
        (self.root/"signed-link.sha256").write_bytes(listing)
        with self.assertRaises(ValueError):
            r.prior(self.root)
        meta["reported_manifest_sha256"] = sha256(listing).hexdigest()
        path = self.root/"synthetic.json"
        path.write_text(json.dumps(meta))
        with patch.object(r, "META", path), patch.object(r, "PIN", meta["reported_manifest_sha256"]):
            r.prior(self.root)
            (self.root/"run/proofs.json").write_text("[]")
            with self.assertRaises(ValueError):
                r.prior(self.root)


if __name__ == "__main__":
    unittest.main()
