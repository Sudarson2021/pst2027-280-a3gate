import io
from contextlib import redirect_stdout
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r1_restart_review import review


def pair(t, tag, setup=False):
    addresses = [("a","1"),("b","2")]
    rows = []
    for j in range(2):
        i = 1-j if setup else j
        (src,p),(dst,q) = addresses[i],addresses[1-i]
        rows.append({"ip.src":src,"sctp.srcport":p,"ip.dst":dst,"sctp.dstport":q,
                     "sctp.verification_tag":tag+src,"frame.number":str(j+1),
                     "frame.time_epoch":str(t+j)})
    return rows


class RestartTests(unittest.TestCase):
    def setUp(self):
        self.before = dict(maximum_pct="100",verdict="VERIFIED",peaks="[48,48]",
                           request_frame="1",response_frame="3",observation_end_ns="3250000000")
        self.after = dict(self.before,prior_pct="100",prior_peaks="[48,48]",maximum_pct="20",peaks="[10,10]")
        self.old, self.setup, self.new = pair(2,"first"),pair(6,"second",True),pair(9,"second")

    def report(self):
        with redirect_stdout(io.StringIO()) as out:
            review(self.before,self.after,self.old,self.setup,self.new)
        return out.getvalue()

    def test_valid_context_keeps_d3_open(self):
        self.assertIn("D3 OPEN",self.report())

    def test_different_tag(self):
        self.new[1]["sctp.verification_tag"]="new"
        with self.assertRaises(ValueError):
            self.report()

    def test_wrong_chronology(self):
        self.setup = pair(10,"second",True)
        with self.assertRaises(ValueError):
            self.report()

    def test_no_verified_restore(self):
        self.before["verdict"]="UNKNOWN"
        with self.assertRaises(ValueError):
            self.report()


if __name__=="__main__":
    unittest.main()
