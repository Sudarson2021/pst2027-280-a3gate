"""Exercise local role assignment, rejection boundaries and persistence."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_wp3_offline_role as review

a = review.a


class OfflineRole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = a.run()

    def test_matrix(self):
        counts = review.audit(self.doc)
        self.assertEqual(sum(counts.values()), 60)
        self.assertEqual(counts["RECORDED"], 5)
        self.assertEqual(counts["ROLE_SCOPE"], 15)
        self.assertEqual(counts["INTERRUPTED"], 5)
        self.assertEqual(sum(r["state"] == "PENDING" for r in self.doc["rows"]), 25)
        self.assertEqual(sum(r["reservation"] is None for r in self.doc["rows"]), 35)

    def test_no_false_live_claim(self):
        for field, value in (("e2_requests", 1), ("deployed_writer", "VERIFIED"),
                             ("live_D4", "CLOSED"), ("G2", "CLOSED"), ("source", "0"*64)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                review.audit(dict(self.doc, **{field: value}))

    def test_saved_trace(self):
        for field, value in (("proof", "0"*128), ("effective", 100), ("approval", "0"*64),
                             ("reserved_digests", []), ("offered_digests", []),
                             ("e2_response", "ACK"), ("independent_readback", "VERIFIED"),
                             ("replay", "RECORDED"), ("state", "VERIFIED")):
            doc = deepcopy(self.doc)
            doc["rows"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                review.audit(doc)

    def test_swapped_proofs(self):
        doc = deepcopy(self.doc)
        first, second = [r for r in doc["rows"] if r["proof"]][:2]
        first["proof"] = second["proof"]
        with self.assertRaisesRegex(ValueError, "Receipt"):
            review.audit(doc)

    def test_repeat_or_missing(self):
        for rows in (self.doc["rows"][:1], [self.doc["rows"][0]]*60):
            with self.assertRaises(ValueError):
                review.audit(dict(self.doc, rows=rows))

    def test_role_separation(self):
        key = a.sw.Ed25519PrivateKey.generate()
        identity = a.sw.key_id(key.public_key())
        data = dict(worker=identity)
        with self.assertRaisesRegex(a.m.Denied, "ROLE_REUSE"):
            a.require_role(key.public_key(), a.designate(key, data), data, {})

    def test_issuer_and_scope(self):
        row = self.doc["rows"][0]
        for field, value in (("source", "0"*64), ("worker", "0"*64),
                             ("role", "OTHER"), ("version", True)):
            with self.subTest(field=field), self.assertRaisesRegex(a.m.Denied, "ROLE_SCOPE"):
                a.require_role(a.pub(self.doc["issuer"]), row["role"],
                               dict(row["reservation"], **{field:value}), {})
        with self.assertRaisesRegex(a.m.Denied, "ROLE_SIGNATURE"):
            a.require_role(a.pub(self.doc["registry"]["gate"]), row["role"], row["reservation"], {})


if __name__ == "__main__":
    unittest.main()
