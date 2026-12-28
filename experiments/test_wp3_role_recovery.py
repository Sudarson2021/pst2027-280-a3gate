"""Offline checks only. Existing A/B tests cover signed bundle and receipt mutations."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_role_recovery as r


class RoleRecovery(unittest.TestCase):
    def test_recorded_and_interrupted(self):
        with TemporaryDirectory() as folder:
            for case in ("approved", "interrupted_record"):
                result = r.trial(Path(folder)/case, 100, r.h.vectors()[100], case, r.a.revision())
                self.assertEqual(result["history"], ["PENDING", "UNKNOWN", "VERIFIED"])
                self.assertEqual(result["receipts_preserved"], int(case == "approved"))
                self.assertEqual(result["checks"]["shared_key"], "ROLE_REUSE")
                self.assertEqual(result["checks"]["repeat"], "STATE")
                self.assertEqual(result["final_version"], 2)
                self.assertEqual(len(result["checks"]), 14)

    def test_pending_coverage(self):
        self.assertEqual(set(r.CASES), {k for k, (_, reserved) in r.a.CASES.items() if reserved})
        self.assertEqual(len(r.CASES)*len(r.h.QUOTAS), 25)

    def test_separate_keys(self):
        generate = r.sw.Ed25519PrivateKey.generate
        issuer = generate().public_key()
        worker = r.sw.key_id(generate().public_key())
        public = {k:generate().public_key() for k in (*r.h.handoff.ACTORS, "observer", "recovery")}
        self.assertTrue(r.separated(public, issuer, worker))
        for role in ("gate", "human", "observer"):
            self.assertFalse(r.separated(dict(public, recovery=public[role]), issuer, worker))
        self.assertFalse(r.separated(public, issuer, r.sw.key_id(public["recovery"])))
        self.assertFalse(r.separated(public, public["observer"], worker))
        del public["observer"]
        self.assertFalse(r.separated(public, issuer, worker))

    def test_archive_digest_first(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            manifest = folder/"review.sha256"
            manifest.write_bytes(b"test")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                r.archive(folder, "0"*64)
            with self.assertRaisesRegex(ValueError, "Manifest size"):
                r.archive(folder, sha256(b"test").hexdigest())

    def test_changed_archive_member(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            listing = ""
            for name in r.FILES:
                (folder/name).write_bytes(b"fixture")
                listing += sha256(b"fixture").hexdigest()+"  "+name+"\n"
            (folder/"review.sha256").write_bytes(listing.encode())
            (folder/"results.json").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                r.archive(folder, sha256(listing.encode()).hexdigest())


if __name__ == "__main__":
    unittest.main()
