"""Public D4 schedule checks. No imported writer or radio services."""
import ast
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_writer_review as d
import wp3_storage_review as storage


class Schedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.caps = d.schedule()
        cls.rows = list(d.evaluate(cls.caps))

    def test_final_storage_record(self):
        result = d.logs.wp.read("wp3_storage_final_laptop_20261227.json")
        self.assertEqual(result["stored_signatures"], storage.review())
        self.assertEqual(result["reconstructed_manifests"], storage.ARCHIVES)
        self.assertEqual(result["shared_conditions_matched"], 20)
        self.assertEqual(result["reserved_target"], "PENDING")

    def test_reference(self):
        self.assertEqual(d.report(self.caps, self.rows), json.loads(d.REPORT.read_bytes()))
        self.assertEqual(len(self.rows), 300)
        self.assertEqual(sum(row[3] for row in self.rows), 50)
        self.assertEqual(sum(row[4] and not row[3] for row in self.rows), 196)

    def test_guard_shape(self):
        self.assertFalse(d.rejected(self.caps))
        self.assertTrue(d.rejected([]))
        self.assertTrue(d.rejected(self.caps + [100]))
        self.assertTrue(d.rejected([100]*50))
        self.assertTrue(d.rejected(self.caps[:-1]+[20]))
        self.assertFalse(d.rejected([35]+self.caps[1:]))

    def test_changed_guard(self):
        tree = ast.parse("if len(caps) != 50 or caps[-1] != 100 or set(caps) != "
                         "{20, 35, 50, 75, 100}: raise SystemExit()")
        self.assertEqual(d.guard(tree), 1)
        tree.body[0].test.values.pop()
        with self.assertRaises(ValueError):
            d.guard(tree)

    def test_only_final_position(self):
        self.assertEqual([r[0] for r in self.rows if r[2] != 101 and not r[4]], [50]*4)
        self.assertEqual([r[5:] for r in self.rows if not r[3] and r[2] != 101],
                         [["APPROVAL_BINDING", "ISSUED"]]*200)

    def test_policy_first(self):
        self.assertEqual([r[3:] for r in self.rows if r[2] == 101],
                         [[False, False, "POLICY", "POLICY"]]*50)

    def test_reassignment_and_missing(self):
        rows = copy.deepcopy(self.rows)
        rows[1][4], rows[-6][4] = rows[-6][4], rows[1][4]
        for bad in (rows, self.rows[:-1], list(reversed(self.rows))):
            with self.assertRaises(ValueError):
                d.report(self.caps, bad)

    def test_wrong_writer_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"writer.py"
            p.write_text("not Python!")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                d.source(p, p)

    def test_archive_disagreement(self):
        with patch.object(d.logs, "review", return_value={"status": "CONSISTENT"}):
            with self.assertRaisesRegex(ValueError, "Writer history"):
                d.archive(Path("unused"))

if __name__ == "__main__":
    unittest.main()
