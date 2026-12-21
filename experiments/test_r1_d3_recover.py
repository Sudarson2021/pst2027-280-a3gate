"""Temporary files and process doubles only. No device, signal, radio or network operations."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import r1_d3_recover as r
from test_r1_d3_pilot import fixture


class Recover(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.out = self.root/"new"
        self.out.mkdir()
        self.pair = [["10","200"],["20","201"]]
        (self.root/"events.json").write_text(json.dumps({"new_pair":self.pair}))
        self.ref = r.receipt()
        self.expected = self.ref["report"]
        self.service = ("99","br-example")
        self.enterContext(patch.object(r,"PILOT",self.root))
        self.calls = self.enterContext(patch.object(r.sp,"run"))
        self.enterContext(patch.object(r.sp,"Popen"))
        self.enterContext(patch.object(r.time,"sleep"))

    def mock(self, obj, name, **opts):
        return self.enterContext(patch.object(obj,name,**opts))

    def test_public(self):
        self.assertEqual(self.expected["probe"]["replies"],0)
        self.assertEqual(self.ref["original_d3"],"INCONCLUSIVE")

    def test_wrong_manifest(self):
        (self.root/"session.sha256").write_text("unexpected")
        with self.assertRaisesRegex(ValueError,"Unexpected session"):
            r.receipt(self.root)

    def guards(self):
        self.mock(r,"services",return_value=self.service)
        self.stamp = self.mock(r,"stamp",return_value=(1,2,3,4))
        self.snapshot = self.mock(r.diag,"snapshot",return_value=self.expected["before"])
        self.review = self.mock(r.diag,"review",return_value=deepcopy(self.expected))
        self.identity = self.mock(r.lab,"identity")
        self.stop = self.mock(r,"stop_one")

    def reject(self):
        with self.assertRaises(ValueError):
            r.release_pair(self.out,self.expected,self.service)
        self.stop.assert_not_called()
        self.calls.assert_not_called()

    def test_resumed_delivery(self):
        self.guards()
        self.review.return_value["probe"]["replies"]=1
        self.reject()

    def test_new_grant(self):
        self.guards()
        self.review.return_value["probe"]["fresh_grant_lines"]=1
        self.reject()

    def test_session_changed(self):
        self.guards()
        self.snapshot.return_value=dict(self.expected["before"],srsue="ABSENT")
        self.reject()
        self.review.assert_not_called()

    def test_log_growth(self):
        self.guards()
        self.stamp.side_effect=[(1,2,3,4),(1,2,4,5)]
        self.reject()

    def test_timeout_does_not_signal_second_process(self):
        self.guards()
        self.stop.side_effect=ValueError("still present")
        with self.assertRaisesRegex(ValueError,"still present"):
            r.release_pair(self.out,self.expected,self.service)
        self.stop.assert_called_once_with(self.pair[1],r.lab.UE,r.lab.CONF)

    def test_wrong_identity_prevents_signal(self):
        self.mock(r.lab,"identity",side_effect=ValueError("changed"))
        with self.assertRaisesRegex(ValueError,"changed"):
            r.stop_one(self.pair[0],r.lab.GNB,r.lab.CFG)
        self.calls.assert_not_called()

    def test_no_forced_signal(self):
        self.mock(r.lab,"identity")
        self.mock(r.lab,"wait_for",side_effect=ValueError("timeout"))
        with self.assertRaisesRegex(ValueError,"timeout"):
            r.stop_one(self.pair[0],r.lab.GNB,r.lab.CFG)
        self.calls.assert_called_once_with(["sudo","-n","kill","-INT","10"],check=True,timeout=5)

    def test_setup_chronology_and_peer(self):
        rows = fixture()[1]
        r.setup_order(rows,0)
        with self.assertRaisesRegex(ValueError,"order"):
            r.setup_order(rows,10**12)
        rows[1]["ip.src"]="10.0.2.11"
        with self.assertRaisesRegex(ValueError,"peer"):
            r.setup_order(rows,0)

    def test_graceful_sequence(self):
        self.guards()
        log=self.root/"gnb.log"
        log.write_text("original")
        self.mock(r.lab,"LOG",new=log)
        self.mock(r.lab,"absent",return_value=True)
        self.calls.side_effect=lambda args,**kwargs:log.rename(args[-1])
        r.release_pair(self.out,self.expected,self.service)
        self.assertEqual([call.args[0] for call in self.stop.call_args_list], self.pair[::-1])
        self.assertEqual((self.out/"previous-gnb.log").read_text(),"original")

    def test_new_binding_after_delivery(self):
        self.mock(r,"receipt",return_value=self.ref)
        self.mock(r.diag,"verify_stop")
        self.mock(r,"manifest")
        self.mock(r,"services",return_value=self.service)
        self.mock(r,"release_pair")
        new = [("40","400"),("41","401")]
        self.mock(r,"start_gnb",return_value=(fixture()[1],new[0]))
        self.mock(r.lab,"absent",return_value=True)
        self.mock(r.lab,"identity")
        self.mock(r.lab.rc,"check_live")
        binding=Mock(pair=new)
        self.mock(r.lab,"Pilot",return_value=binding)
        r.sp.Popen.return_value.poll.return_value=None
        r.recover(self.out,None,[])
        self.assertEqual(json.loads((self.out/"events.json").read_text())["quota_requests"],0)
        binding.bind.assert_called_once_with(self.out)
        binding.guard.assert_called_once()
        binding.send.assert_not_called()


if __name__=="__main__":
    unittest.main()
