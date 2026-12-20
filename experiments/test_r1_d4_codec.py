"""Public regression tests. These do not require the optional codec packages."""
import copy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_codec as codec


class Codec(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(codec.REFERENCE.read_text())

    def test_archive(self):
        codec.verify(self.report)
        self.assertEqual(self.report["source_sha256"], codec.PINS)
        self.assertEqual(self.report["upstream_commit"], codec.COMMIT)
        self.assertEqual({row[-2] for row in self.report["sweep"]}, {79})
        self.assertEqual(self.report["header_bytes"], 8)
        self.assertEqual(self.report["e2ap_requests"], 0)

    def test_bad_source_stops_before_execution(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "e2sm_rc_module.py").write_text("raise AssertionError")
            with self.assertRaisesRegex(ValueError, "differs"):
                codec.setup(path, path)

    def test_reordered_input(self):
        self.report["sweep"].reverse()
        with self.assertRaisesRegex(ValueError, "grid"):
            codec.verify(self.report)

    def test_changed_minimum(self):
        self.report["sweep"][21][1] = 1
        with self.assertRaisesRegex(ValueError, "ratios"):
            codec.verify(self.report)

    def test_extra_equivalence(self):
        rows = self.report["sweep"]
        rows[21][-1] = rows[22][-1]
        with self.assertRaisesRegex(ValueError, "message groups"):
            codec.verify(self.report)

    def test_lost_boundary_pair(self):
        self.report["sweep"][-1][-1] = "00" * 32
        with self.assertRaisesRegex(ValueError, "message groups"):
            codec.verify(self.report)

    def test_wrong_decoded_action(self):
        reader = Mock()
        other = copy.deepcopy(codec.EXPECTED)
        other["ric-controlHeader-formats"][1]["ric-ControlAction-ID"] = 5
        reader.decode.return_value = other
        with self.assertRaisesRegex(ValueError, "decoded value"):
            codec.decoded(reader, codec.HEADER, b"header", codec.EXPECTED)

    def test_reencode_mismatch(self):
        reader = Mock()
        reader.decode.return_value = codec.EXPECTED
        reader.encode.return_value = b"other"
        with self.assertRaisesRegex(ValueError, "re-encoding"):
            codec.decoded(reader, codec.HEADER, b"header", codec.EXPECTED)

    def test_early_return_cannot_emit_header(self):
        def invalid(stub, *args):
            stub.e2sm_rc_compiler.pack_ric_control_header_f1()
            return None
        with self.assertRaisesRegex(ValueError, "early return"):
            codec.exercise(invalid, Mock(), Mock(), [20, 19, 0])


if __name__ == "__main__":
    unittest.main()
