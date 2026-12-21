"""No network, device or privileged operations. Session checks use process doubles."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_session as d


class Session(unittest.TestCase):
    def setUp(self):
        self.info = dict(gnb="MATCH",srsue="MATCH",same_boot=True,same_log=True,
                         console=dict(releases=1,latest="release"),gnb_tail="release")
        self.probe = dict(outcome="RELEASE_WITHOUT_DELIVERY",prior_context="release",
                          new_context="unseen",fresh_grant_lines=0,fresh_log_bytes=0,replies=0)

    def test_record(self):
        self.assertEqual(d.verify_record()["current_delivery"], "UNMEASURED")

    def test_later_connection(self):
        self.assertEqual(d.console_history("RRC Connected\nReceived RRC Release\nRRC Connected"),
                         dict(releases=1,latest="connected"))

    def test_console_order(self):
        text = "RRC NR reconfiguration successful.\nReceived RRC Release"
        self.assertEqual(d.console_history(text)["latest"],"release")
        self.assertEqual(d.console_history("waiting")["latest"],"unseen")

    def test_private_manifest(self):
        ref = d.verify_record()
        files = {"environment.txt":ref["commit"]+"\n"+ref["utc"]+"\nPython "+ref["python"]+"\n",
                 "exit-code.txt":"1\n",
                 "summary.txt":"Recovery setup SHA-256 at review "+ref["setup_snapshot_sha256"]+
                 "\nSTOPPED during preflight | UE released\nNo load started. Keep the current session and review the preflight.\n",
                 "tests.txt":"Ran 16 tests in 0.088s\n\nOK\n"}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, data in files.items():
                (folder/name).write_text(data)
            manifest = "".join(f"{sha256(data.encode()).hexdigest()}  ./{name}\n"
                               for name,data in sorted(files.items()))
            (folder/"rehearsal.sha256").write_text(manifest)
            ref["rehearsal_manifest_sha256"] = sha256(manifest.encode()).hexdigest()
            d.verify_stop(folder,ref)
            (folder/"result.json").touch()
            with self.assertRaisesRegex(ValueError,"Unexpected"):
                d.verify_stop(folder,ref)
            (folder/"result.json").unlink()
            (folder/"exit-code.txt").write_text("0\n")
            with self.assertRaisesRegex(ValueError,"contents"):
                d.verify_stop(folder,ref)

    def test_unbound_never_probes(self):
        for key, val in (("gnb","ABSENT"),("srsue","CHANGED_OR_MULTIPLE"),
                         ("same_boot",False),("same_log",False)):
            with patch.object(d,"snapshot",return_value={**self.info,key:val}), \
                    patch.object(d,"identity") as identity, patch.object(d.ue,"probe") as ping:
                self.assertEqual(d.review(None)["outcome"],"SESSION_CHANGED")
                identity.assert_not_called()
                ping.assert_not_called()

    def assess(self, after=None, bindings=(1,1)):
        with patch.object(d,"snapshot",side_effect=[self.info,self.info,after or self.info]), \
                patch.object(d,"identity",side_effect=bindings), \
                patch.object(d.ue,"probe",return_value=self.probe) as ping:
            verdict = d.review(None)["outcome"]
            ping.assert_called_once_with()
            return verdict

    def test_release_corroborated(self):
        self.assertEqual(self.assess(),"RELEASE_WITHOUT_DELIVERY")

    def test_growth_or_partial_delivery(self):
        for key in ("replies","fresh_log_bytes","fresh_grant_lines"):
            with patch.dict(self.probe,{key:1}):
                self.assertEqual(self.assess(),"INCONCLUSIVE")

    def test_changed_during_observation(self):
        self.assertEqual(self.assess(bindings=(1,2)),"SESSION_CHANGED")
        self.assertEqual(self.assess(dict(self.info,console=dict(latest="pdu"))),"CONTEXT_CHANGED")
        self.probe["new_context"]="setup"
        self.assertEqual(self.assess(),"CONTEXT_CHANGED")

    def test_old_release_with_current_delivery(self):
        self.probe.update(outcome="DELIVERY_OBSERVED",replies=5,prior_context="setup",
                          fresh_grant_lines=8,fresh_log_bytes=8000)
        self.info["gnb_tail"]="setup"
        self.assertEqual(self.assess(),"DELIVERY_OBSERVED_REVIEW_BINDING")

    def test_missing_route_preserves_snapshot(self):
        with patch.object(d,"snapshot",return_value=self.info), patch.object(d,"identity"), \
                patch.object(d.ue,"probe",side_effect=ValueError("route")), patch("builtins.print"):
            report = d.review(None)
            self.assertEqual(report["outcome"], "INCONCLUSIVE")
            self.assertEqual(report["before"], self.info)
            self.assertIsNone(report["probe"])

    def test_missing_gnb_event(self):
        self.info["gnb_tail"]="unseen"
        self.assertEqual(self.assess(),"INCONCLUSIVE")


class SessionFiles(unittest.TestCase):
    """Run the real snapshot reader against temporary logs and synthetic process metadata."""
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = root = Path(temp.name)
        self.log = root/"gnb.log"
        self.log.write_text("UEContextSetupResponse\nUEContextReleaseCommand\n")
        (root/"gnb.inode").write_text(str(self.log.stat().st_ino))
        (root/"environment.txt").write_text("time\nmock-boot\n")
        (root/"srsue.log").write_text("RRC Connected\nReceived RRC Release\n")
        (root/"events.json").write_text('{"new_pair":[["10","111"],["20","222"]]}')
        boot = root/"proc/sys/kernel/random/boot_id"
        boot.parent.mkdir(parents=True)
        boot.write_text("mock-boot\n")
        for pid,start in (("10","111"), ("20","222")):
            path = root/"proc"/pid/"stat"
            path.parent.mkdir()
            path.write_text(pid+" (test process) S "+"0 "*18+start)
        def pgrep(args, **kwargs):
            self.assertEqual(args[:2],["pgrep","-x"])
            return Mock(returncode=0,stdout={"gnb":"10","srsue":"20"}[args[2]])
        self.enterContext(patch.object(d.subprocess,"run",side_effect=pgrep))
        self.enterContext(patch.object(d,"Path",side_effect=lambda p,*xs:root/p.lstrip("/")/Path(*xs)))
        self.enterContext(patch.object(d.ue,"LOG",self.log))

    def test_real_log_through_review(self):
        probe = dict(outcome="RELEASE_WITHOUT_DELIVERY",prior_context="release",
                     new_context="unseen",fresh_grant_lines=0,fresh_log_bytes=0,replies=0)
        with patch.object(d,"identity",return_value="stable"), patch.object(d.ue,"probe",return_value=probe) as ping:
            report = d.review(self.root)
        ping.assert_called_once_with()
        self.assertEqual(report["before"]["gnb_tail"],"release")
        self.assertEqual(report["after"],report["before"])
        self.assertEqual(report["outcome"],"RELEASE_WITHOUT_DELIVERY")

    def test_real_log_tail_is_bounded(self):
        with patch.object(d.ue,"LIMIT",8):
            self.assertEqual(d.snapshot(self.root)["gnb_tail"],"unseen")

    def test_replaced_between_stat_and_open(self):
        def rotate(path, mode, **kwargs):
            self.log.rename(self.root/"original.log")
            self.log.write_text("UEContextSetupResponse")
            return open(path, mode, **kwargs)
        with patch.object(d,"open",side_effect=rotate,create=True), patch.object(d.ue,"probe") as ping:
            with self.assertRaisesRegex(ValueError,"Unexpected log"):
                d.review(self.root)
            ping.assert_not_called()

    def test_symlink_or_rotated_log_skips_probe(self):
        old = self.log.rename(self.root/"old.log")
        self.log.symlink_to(old)
        with patch.object(d.ue,"probe") as ping:
            self.assertEqual(d.review(self.root)["outcome"],"SESSION_CHANGED")
            self.log.unlink()
            self.log.write_text("UEContextSetupResponse")
            self.assertEqual(d.review(self.root)["outcome"],"SESSION_CHANGED")
            ping.assert_not_called()


if __name__=="__main__":
    unittest.main()
