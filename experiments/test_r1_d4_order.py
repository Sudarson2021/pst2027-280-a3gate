"""Check the D4 laptop receipt, both directions of each swap and plan controls."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_order as d


class Order(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.caps = d.writer.schedule()
        keys, cls.public = d.writer.actors()
        cls.chains = tuple(d.m.chain_for(keys, run=f"position-{i}", quota=q)
                           for i, q in enumerate(cls.caps, 1))
        cls.plan = tuple(d.m.root(*c[:3]) for c in cls.chains)

    def test_full_experiment(self):
        result = d.experiment()
        self.assertEqual(result, json.loads(d.REFERENCE.read_bytes()))
        self.assertEqual(result["groups"], [
            ["equal", 225, 225, 0, 225, 0],
            ["changed_interior", 960, 960, 0, 960, 0],
            ["changed_final", 40, 0, 0, 40, 0]])
        self.assertEqual(result["in_place_controls_passed"], 50)

    def test_equal_quota_different_position(self):
        a, b = self.chains[0], self.chains[4]
        self.assertEqual(a[1].data["quota"], b[1].data["quota"])
        self.assertEqual(d.validate(self.public, a, self.plan[0]), "VALID")
        self.assertEqual(d.validate(self.public, b, self.plan[0]), "WRONG_POSITION")
        self.assertEqual(d.validate(self.public, (*a[:3], b[3])), "APPROVAL_BINDING")

    def test_signature_checked_before_plan(self):
        c = self.chains[0]
        bad = (*c[:3], replace(c[3], signature=bytes(64)))
        for expected in self.plan[:2]:
            self.assertEqual(d.validate(self.public, bad, expected), "SIGNATURE")

    def test_moving_expectation_loses_order_check(self):
        c = self.chains[1]
        self.assertEqual(d.validate(self.public, c, self.plan[0]), "WRONG_POSITION")
        self.assertEqual(d.validate(self.public, c, self.plan[1]), "VALID")

    def test_missing_or_reversed_pair(self):
        row = next(d.comparisons(self.caps, self.public, self.chains, self.plan))
        for rows in ([], [row], [row, row], [[2, 1, *row[2:]]]):
            with self.assertRaises(ValueError):
                d.summarise(self.caps, rows)

    def test_one_direction_changed(self):
        row = next(d.comparisons(self.caps, self.public, self.chains, self.plan))
        row[-1][-1] = "VALID"
        with self.assertRaisesRegex(ValueError, "Pair or decision"):
            d.summarise(self.caps, [row])

    def test_schedule_reassignment(self):
        with self.assertRaisesRegex(ValueError, "published position"):
            d.summarise([self.caps[1], self.caps[0], *self.caps[2:]], [])

    def test_original_files(self):
        files = d.receipt(json.loads(d.LAPTOP.read_bytes()))
        with TemporaryDirectory() as work:
            folder = Path(work)
            for name, data in files.items():
                (folder / name).write_bytes(data)
            d.original(folder, files)
            (folder / "tests.txt").write_bytes(b"x" * len(files["tests.txt"]))
            with self.assertRaises(ValueError):
                d.original(folder, files)

    def test_receipt_and_limits(self):
        for key, value in (("summary", ["changed"]), ("live_D4", "CLOSED"),
                           ("writer_executed", True), ("new_radio_trials", 1)):
            meta = json.loads(d.LAPTOP.read_bytes())
            meta[key] = value
            with self.assertRaises(ValueError):
                d.receipt(meta)


if __name__ == "__main__":
    unittest.main()
