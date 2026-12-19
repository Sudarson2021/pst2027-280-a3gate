import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import r1_recovery_checks as r

SESSION = """Random Access Complete. c-rnti=0x4601
PDU Session Establishment successful. IP: 10.45.1.2
RRC NR reconfiguration successful."""
LOG = """NGSetupResponse
E2 Setup procedure successful.
ue=0 cu_ue=0 du_ue=0: UEContextSetupResponse
Slot decisions pci=1 t=8us: DL: ue=0 c-rnti=0x4601 rb=[0..2) newtx=true"""


class RecoveryChecks(unittest.TestCase):
    def test_release_only(self):
        original = dict(outcome="RELEASE_WITHOUT_DELIVERY",prior_context="release",new_context="unseen",
                        replies=0,fresh_grant_lines=0,fresh_log_bytes=0)
        self.assertTrue(r.released(original))
        for key,new in dict(outcome="INCONCLUSIVE",prior_context="setup",new_context="setup",
                            replies=1,fresh_grant_lines=1,fresh_log_bytes=1).items():
            self.assertFalse(r.released({**original,key:new}))

    def test_accepted(self):
        self.assertTrue(r.accepted("id-RANfunctionsAccepted\nranFunctionID: 3\n"))

    def test_rejected_or_different(self):
        self.assertFalse(r.accepted("id-RANfunctionsAccepted\nRANfunctionID: 30\n"
                                    "id-RANfunctionsRejected\nRANfunctionID: 3"))

    def test_complete(self):
        r.check_context(SESSION,LOG)

    def test_changed_or_released(self):
        for old,new in (("du_ue=0","du_ue=1"),("pci=1","pci=2"),("newtx=true","newtx=false"),
                        ("NGSetupResponse","NGSetupFailure"),("E2 Setup","UEContextRelease")):
            with self.assertRaises(ValueError):
                r.check_context(SESSION, LOG.replace(old,new))
        for wrong in (SESSION+"\nReceived RRC Release",SESSION.replace("4601","4602"),SESSION*2):
            with self.assertRaises(ValueError):
                r.check_context(wrong, LOG)


if __name__=="__main__":
    unittest.main()
