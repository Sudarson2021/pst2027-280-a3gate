import io
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import r1_ue_check as u

GRANT = "Slot decisions pci=1 t=4us: DL: ue=0 c-rnti=0x4601 rb=[0..2) newtx=true\n"


class Check(unittest.TestCase):
    def test_filters(self):
        self.assertEqual(u.fresh(GRANT),1)
        for v in ("pci=1 ", "ue=0 ", "0x4601", "newtx=true"):
            self.assertEqual(u.fresh(GRANT.replace(v,"other")),0)

    def test_contradiction_and_partial(self):
        self.assertEqual(u.status(5,1,"release",False),"INCONCLUSIVE")
        self.assertEqual(u.status(4,1,"setup",False),"INCONCLUSIVE")
        self.assertEqual(u.status(5,0,"setup",False),"INCONCLUSIVE")

    def simulate(self, count, initial, addition):
        with TemporaryDirectory() as d:
            path = Path(d)/"log"
            path.write_text(initial+"\n"+GRANT)
            def ping(args, **kwargs):
                with path.open("a") as f:
                    f.write(addition)
                text = "".join(f"64 bytes from 10.45.1.1: icmp_seq={i} ttl=64\n" for i in range(1,count+1))
                return subprocess.CompletedProcess(args,0 if count else 1,text+"5 packets transmitted","")
            with patch.object(u,"LOG",path), patch.object(u,"identities",return_value=[1,2]), \
                    patch.object(u,"run",side_effect=["1234","route dev ogstun","inet 10.45.1.2/24","route dev tun_srsue"]), \
                    patch.object(u.subprocess,"run",side_effect=ping), patch.object(u.time,"sleep"), redirect_stdout(io.StringIO()):
                return u.probe()

    def test_released_with_old_grant(self):
        report = self.simulate(0,"UEContextSetupResponse\nUEContextReleaseCommand","")
        self.assertEqual(report["outcome"],"RELEASE_WITHOUT_DELIVERY")
        self.assertEqual(report["fresh_grant_lines"],0)

    def test_delivery(self):
        self.assertEqual(self.simulate(5,"UEContextSetupResponse",GRANT)["outcome"],"DELIVERY_OBSERVED")

    def test_context_changed(self):
        self.assertEqual(self.simulate(5,"UEContextSetupResponse",GRANT+"UEContextReleaseCommand")["outcome"],
                         "CONTEXT_CHANGED")


if __name__=="__main__":
    unittest.main()
