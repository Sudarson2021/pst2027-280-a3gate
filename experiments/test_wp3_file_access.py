"""Simulated scorer checks. No OS enforcement is inferred from these tests."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_file_access as w


def fixture(binary, folder, *args):
    if args == ("abi",):
        return "abi 4"
    arm, role = args
    if arm == "baseline":
        return "AAAAAAAA"
    if arm == "empty":
        return "DDDDDDDD"
    return dict(gate="ADDDDDDD", adapter="DDADDDDD", observer="DDDDADDD",
                recovery="DDDDDDAD").get(role, "DDDDDDDD")


def trial(override):
    def run(binary, folder, *args):
        row = fixture(binary, folder, *args)
        return override.get(args, row)
    with TemporaryDirectory() as tmp:
        return w.evaluate(None, Path(tmp), run)


class Scoring(unittest.TestCase):
    def test_match(self):
        self.assertEqual(trial({})["status"], "MATCH")

    def test_kernel_unavailable(self):
        result = trial({("abi",): "unavailable 38"})
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(list(result["arms"]), ["baseline"])

    def test_roles_swapped(self):
        result = trial({("scoped", "gate"): "DDADDDDD", ("scoped", "adapter"): "ADDDDDDD"})
        self.assertEqual(result["arms"]["scoped"]["counts"]["read_ok"], 4)
        self.assertEqual(result["status"], "MISMATCH")

    def test_write_open(self):
        self.assertEqual(trial({("scoped", "adapter"): "DDAADDDD"})["status"], "MISMATCH")

    def test_missing_access_in_control(self):
        self.assertEqual(trial({("baseline", "critic"): "DDDDDDDD"})["status"], "MISMATCH")

    def test_unexpected_error(self):
        self.assertEqual(trial({("empty", "gate"): "?DDDDDDD"})["status"], "INCOMPLETE")

    def test_missing_role(self):
        with self.assertRaises(ValueError):
            w.score("scoped", {})

    def test_unrestricted_in_empty(self):
        self.assertEqual(trial({("empty", "planner"): "AAAAAAAA"})["status"], "MISMATCH")


if __name__ == "__main__":
    unittest.main()
