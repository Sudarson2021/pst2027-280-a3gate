"""Check scoring, missing results and the real local worker controls."""
import copy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wp3_inheritance as w


class InheritanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as root:
            cls.reports = w.experiment(Path(root))
            if list(Path(root).iterdir()):
                raise RuntimeError("fixture files left behind")

    def test_controls_and_reference(self):
        self.assertTrue(w.matched(self.reports))
        reference = HERE.parent / "evidence/wp3_inheritance_20261219.json"
        self.assertEqual(self.reports, json.loads(reference.read_text())["arms"])

    def test_extra_grant(self):
        reports = copy.deepcopy(self.reports)
        scoped = reports["scoped"]
        scoped["matrix"]["critic"][1] = "proof"
        scoped["counts"] = w.score(scoped["matrix"])
        self.assertEqual(scoped["counts"]["extra"], 1)
        self.assertFalse(w.matched(reports))

    def test_swapped_roles_have_same_total(self):
        reports = copy.deepcopy(self.reports)
        scoped = reports["scoped"]
        mat = scoped["matrix"]
        mat["adapter"], mat["gate"] = mat["gate"], mat["adapter"]
        scoped["counts"] = w.score(mat)
        self.assertEqual(scoped["counts"], dict(proofs=4, closed=24, extra=2, missing=2))
        self.assertFalse(w.matched(reports))

    def test_incomplete_response(self):
        with self.assertRaises(ValueError):
            w.verify([None] * 3, [bytes(32)] * 4, b"test")

    def test_bad_proof_is_not_a_denial(self):
        with self.assertRaises(ValueError):
            w.verify(["invalid"] + [None] * 3, [bytes(32)] * 4, b"test")

    def test_inconclusive_slot(self):
        mat = copy.deepcopy(self.reports["scoped"]["matrix"])
        mat["planner"][0] = "unavailable"
        with self.assertRaises(ValueError):
            w.score(mat)


if __name__ == "__main__":
    unittest.main()
