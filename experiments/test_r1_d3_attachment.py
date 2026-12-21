"""Temporary files and simulated process metadata only. No radio required."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_attachment as a
import collect_r1_d3_rehearsal as runner
from test_r1_d3_pilot import fixture


class Attachment(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.root = root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.ref = ref = a.public()
        self.enterContext(patch.object(a.recovery,"BOOT",root/"boot"))
        self.enterContext(patch.object(a,"RECOVERED",root))
        self.pair = [("21","800"),("22","900")]
        self.rows = fixture()[1]
        for frame,row in zip(ref["setup_frames"],self.rows,strict=True):
            row["frame.number"] = str(frame)
        event = {k:ref[k] for k in ("setup_frames","scope_continuity","session_manifest_sha256",
                                    "quota_requests","load_started")}
        event.update(new_pair=self.pair,outcome="DELIVERY_OBSERVED")
        for name in a.FILES:
            (root/name).write_text("fixture")
        (root/"boot").write_text("boot-id\n")
        (root/"environment.txt").write_text("date\nboot-id\n"+ref["commit"]+"\n")
        (root/"tests.txt").write_text("Ran 12 tests in 0.051s\n\nOK\n")
        (root/"before.json").write_text(json.dumps(a.recovery.receipt()["report"]))
        (root/"after.txt").write_text("5 packets transmitted, 5 received\n"
            "rtt min/avg/max/mdev = 23.089/27.977/34.213/4.799 ms\n"+json.dumps(ref["after"])+"\n")
        (root/"status.txt").write_text("CONFIRMED\n")
        (root/"events.json").write_text(json.dumps(event))
        (root/"response.txt").write_text("id-RANfunctionsAccepted\n RANfunctionID: 3\n")
        (root/"srsue.log").write_text("fixture plus later lines")
        ref["setup_sha256"] = a.digest(root/"setup.pcap")
        self.seal()

    def seal(self):
        content = "".join(f"{a.digest(self.root/n)}  {n}\n" for n in a.FILES).encode()
        (self.root/"recovery.sha256").write_bytes(content)
        self.ref["reported_manifest_sha256"] = sha256(content).hexdigest()

    def check(self):
        a.verify_files(self.root,self.ref)

    def test_public_record(self):
        self.assertEqual(a.public()["after"]["replies"],5)
        self.assertEqual(a.public()["original_d3"],"INCONCLUSIVE")

    def test_exact_manifest_and_console_growth(self):
        self.check()

    def test_replaced_manifest(self):
        (self.root/"recovery.sha256").write_text("")
        with self.assertRaisesRegex(ValueError,"manifest"):
            self.check()

    def test_snapshot_change(self):
        (self.root/"ue-at-check.txt").write_text("other")
        with self.assertRaisesRegex(ValueError,"files changed"):
            self.check()

    def test_log_replaced(self):
        (self.root/"srsue.log").write_text("new log")
        with self.assertRaisesRegex(ValueError,"log changed"):
            self.check()

    def test_different_boot(self):
        (self.root/"boot").write_text("another")
        with self.assertRaisesRegex(ValueError,"boot"):
            self.check()

    def test_wrong_rc(self):
        (self.root/"response.txt").write_text("id-RANfunctionsAccepted\n RANfunctionID: 4\n")
        self.seal()
        with self.assertRaisesRegex(ValueError,"RC acceptance"):
            self.check()

    def test_changed_probe(self):
        self.ref["after"]["replies"] = 4
        with self.assertRaisesRegex(ValueError,"delivery"):
            self.check()

    def test_changed_setup(self):
        self.rows[1]["frame.number"] = "11"
        with patch.object(a,"public",return_value=self.ref), \
                patch.object(a.lab.m.e2,"inspect_setup",return_value=self.rows), \
                patch.object(a.recovery,"services") as service:
            with self.assertRaisesRegex(ValueError,"Setup frames"):
                a.verify_lab(self.root)
            service.assert_not_called()

    def preflight(self, replies):
        self.enterContext(patch.object(a,"public",return_value=self.ref))
        self.enterContext(patch.object(a.lab.m.e2,"inspect_setup",return_value=self.rows))
        self.enterContext(patch.object(a.recovery,"services",return_value=("55","br-fixture")))
        self.enterContext(patch.object(a.lab,"verify_files"))
        self.enterContext(patch.object(runner.ue,"identities",return_value=self.pair))
        self.enterContext(patch.object(runner.ue,"probe",return_value=dict(self.ref["after"],replies=replies)))
        self.binding = self.enterContext(patch.object(a.lab,"Pilot")).return_value
        self.binding.pair = self.pair
        self.launch = self.enterContext(patch.object(a.lab,"launch"))
        return runner.preflight(self.root)

    def test_recovered_binding(self):
        session = self.preflight(5)
        self.binding.bind.assert_called_once_with(self.root)
        self.binding.guard.assert_called_once()
        self.assertEqual(session.new_setup,self.rows)
        self.assertEqual(session.core,"55")
        link = json.loads((self.root/"binding.json").read_text())
        self.assertEqual(link["recovery_manifest_sha256"],self.ref["reported_manifest_sha256"])
        self.launch.assert_not_called()

    def test_incomplete_fresh_delivery(self):
        with self.assertRaisesRegex(ValueError,"Delivery not confirmed"):
            self.preflight(4)
        self.launch.assert_not_called()


if __name__=="__main__":
    unittest.main()
