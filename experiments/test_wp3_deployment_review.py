"""No Docker daemon or radio is needed for these tests."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_deployment_review as review


def fixture(root):
    def record(name, data):
        (root / name).write_bytes(data)
        return review.digest(data)

    (root / "capture").mkdir()
    writer = record("writer.py", b"synthetic text only")
    script = record("collect.sh", b"synthetic collector")
    freeze = record("freeze.sha256", f"{writer}  writer.py\n{script}  collect.sh\n".encode())
    meta = record("capture/metadata.txt", ("/python_xapp_runner sha256:" + "a"*64 +
                                           "\n/ric_e2term sha256:" + "b"*64 + "\n").encode())
    capture = record("capture/capture.sha256", f"{meta}  metadata.txt\n".encode())
    main = record("review.sha256", f"{freeze}  freeze.sha256\n{capture}  capture/capture.sha256\n".encode())
    return {"review": main, "freeze": freeze}, writer, script


class Tests(unittest.TestCase):
    def test_known_pair_only(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            pins, writer, script = fixture(root)
            with patch.object(review, "WRITER", writer):
                self.assertEqual(review.archive(root, pins, script)["writer"], "WP2_DIRECT")
                self.assertEqual(review.archive(root, pins, "0"*64)["writer"], "UNCLASSIFIED")
            self.assertEqual(review.archive(root, pins, script)["writer"], "UNCLASSIFIED")

    def test_bad_metadata_or_wrong_pins(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            pins, _, script = fixture(root)
            with self.assertRaises(ValueError):
                review.archive(root, dict(pins, review="0"*64), script)
            (root / "capture/metadata.txt").write_text("changed")
            with self.assertRaises(ValueError):
                review.archive(root, pins, script)

    def test_duplicate_entries(self):
        with self.assertRaises(ValueError):
            review.entry((b"a"*64 + b"  writer.py\n")*2, "writer.py")

    def test_private_fields_absent_from_summary(self):
        row = "|".join(["running", "sha256:"+"a"*64, "ric-m2", "sensitive-name",
                        "false", "true", "e"*64+" "])
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, row)) as call:
            current = {k: review.inspect(k) for k in review.ROLES}
        self.assertEqual(call.call_count, 2)
        for args, kwargs in call.call_args_list:
            self.assertEqual(args[0][:5], ["docker", "--host", "unix:///var/run/docker.sock",
                                             "container", "inspect"])
            self.assertNotIn(".Env", args[0][-2])
        lines = "\n".join(review.summarize([{"status":"UNKNOWN"}]*2, current))
        for needle in ("sensitive-name", "a"*64, "e"*64, "sha256:"):
            self.assertNotIn(needle, lines)
        self.assertIn("network | YES", lines)
        self.assertIn("UNVERIFIED", lines)
        self.assertNotIn("PASS", lines)

    def test_unavailable(self):
        with patch.object(subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(review.inspect("runner"), {"status": "UNAVAILABLE"})
        self.assertEqual(review.compare(None, None), "UNKNOWN")

    def test_stopped_or_other_project(self):
        line = f"exited|sha256:{'b'*64}|ric-m2||false|false|\n"
        for data, want in [(line, "NOT_RUNNING"), (line.replace("ric-m2", "other"), "PROJECT_UNCONFIRMED"),
                           ("invalid", "UNEXPECTED_METADATA")]:
            with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, data)):
                self.assertEqual(review.inspect("runner")["status"], want)


if __name__ == "__main__":
    unittest.main()
