"""Checks for disposable worker assignments, receipts and the synthetic public archive."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_signed_link as link

h, sw, m = link.h, link.sw, link.m


class SignedLink(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "review"
        shutil.copytree(link.ARCHIVE, self.folder)
        self.proofs = json.loads((self.folder / "proofs.json").read_bytes())

    def reject(self, reason):
        (self.folder / "proofs.json").write_text(json.dumps(self.proofs))
        with self.assertRaisesRegex(ValueError, reason):
            link.audit(self.folder)

    def test_reference_and_fresh_run(self):
        link.previous()
        self.assertEqual(link.run(self.root / "new"), link.audit(link.ARCHIVE))
        self.assertNotEqual((self.root/"new/public_keys.json").read_bytes(),
                            (self.folder/"public_keys.json").read_bytes())

    def test_swapped_receipts(self):
        for i, a in enumerate(self.proofs):
            sig = a["receipt_signature"]
            for j, b in enumerate(self.proofs):
                if i != j:
                    with self.subTest(i=i, j=j):
                        a["receipt_signature"] = b["receipt_signature"]
                        self.reject("Receipt signature")
            a["receipt_signature"] = sig

    def test_wrong_assignment(self):
        self.proofs[0]["ticket"] = self.proofs[1]["ticket"]
        self.reject("Assigned frame")

    def test_wrong_worker_key(self):
        self.proofs[0]["ticket"]["assignment"]["worker"] = self.proofs[1]["ticket"]["assignment"]["worker"]
        self.reject("Gate signature")

    def test_wrong_approval(self):
        events = json.loads(self.proofs[0]["bundle"])
        events[3][-1] = json.loads(self.proofs[1]["bundle"])[3][-1]
        self.proofs[0]["bundle"] = json.dumps(events)
        (self.folder/"proofs.json").write_text(json.dumps(self.proofs))
        with self.assertRaisesRegex(m.Denied, "SIGNATURE"):
            link.audit(self.folder)

    def test_incomplete_or_reordered(self):
        self.proofs.reverse()
        self.reject("Expected transaction")
        self.proofs.reverse()
        self.proofs.pop()
        self.reject("shorter")

    def test_registry_replacement(self):
        path = self.folder/"public_keys.json"
        keys = json.loads(path.read_bytes())
        keys["gate"] = keys["human"]
        path.write_text(json.dumps(keys))
        with self.assertRaisesRegex(ValueError, "Actor registry"):
            link.audit(self.folder)

    def test_scope_change(self):
        path = self.folder/"results.json"
        doc = json.loads(path.read_bytes())
        doc["live_writer"] = "VERIFIED"
        path.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "Outcome report"):
            link.audit(self.folder)

    def test_preserve_existing_folder(self):
        with self.assertRaisesRegex(ValueError, "Output already exists"):
            link.run(self.folder)
        self.assertEqual(link.audit(self.folder), link.audit(link.ARCHIVE))

    def test_commit_before_signing_and_lost_response(self):
        actors = h.d4.actors()
        path = self.root/"case"
        pair = h.vectors()[20]
        events = h.prepare(path, actors, 20, pair)
        raw = h.writer.frame(events, *pair)
        signer = sw.Ed25519PrivateKey.generate()
        ticket = link.assign(actors[0]["gate"], sw.key_id(signer.public_key()), raw)
        failure = Mock(wraps=signer)
        def fail_after_commit(_):
            self.assertEqual(h.snapshot(path)[-1], [h.expected_receipt(events, pair)])
            raise RuntimeError("lost response")
        failure.sign.side_effect = fail_after_commit
        with closing(m.pilot.open_db(path/"state.db")) as db:
            with self.assertRaisesRegex(RuntimeError, "lost response"):
                sw.attempt(db, actors[1], failure, ticket, raw)
        with closing(m.pilot.open_db(path/"state.db")) as db:
            self.assertEqual(sw.attempt(db, actors[1], signer, ticket, raw),
                             ("ALREADY_RECORDED", None))
        self.assertEqual(len(h.snapshot(path)[-1]), 1)

    def test_no_attestation_for_incomplete_frame(self):
        keys, public = h.d4.actors()
        signer = sw.Ed25519PrivateKey.generate()
        ticket = link.assign(keys["gate"], sw.key_id(signer.public_key()), b"x")
        self.assertEqual(sw.attempt(None, public, signer, ticket, b"x"), ("FORMAT", None))


if __name__ == "__main__":
    unittest.main()
