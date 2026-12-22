"""Test absolute positions, streaks and the original file interface with invented splits."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import r1_d5_review as review


class Review(unittest.TestCase):
    def setUp(self):
        self.doc = review.d5.wp.read("r1_d5_guard_20261222.json")
        self.rows = review.public(self.doc)

    def test_reconstruct(self):
        result = review.reconstruct(self.doc,self.rows)
        self.assertEqual(result["at_ack"]["longest_by_run"],[33,34])
        self.assertEqual(result["frozen"]["longest_by_run"],[33,50])
        self.assertEqual(result["changed"]["frozen_slots"],[65,61])

    def test_endpoints(self):
        self.assertEqual(review.longest([]),0)
        self.assertEqual(review.longest([False,True,True]),2)
        self.assertEqual(review.longest([True,True,False]),2)
        self.assertEqual(review.longest([True]*50),50)

    def test_same_total_wrong_position(self):
        self.doc["reported"]["run2"]["changes"][0][0] = 18
        with self.assertRaisesRegex(ValueError,"Reported change"):
            review.reconstruct(self.doc,self.rows)

    def test_repeated_change(self):
        self.doc["reported"]["run2"]["changes"] *= 2
        with self.assertRaisesRegex(ValueError,"position"):
            review.reconstruct(self.doc,self.rows)

    def test_mixed_runs(self):
        self.rows[33][2:10],self.rows[33][10:18] = self.rows[33][10:18],self.rows[33][2:10]
        with self.assertRaisesRegex(ValueError,"totals"):
            review.reconstruct(self.doc,self.rows)

    def test_overlap_and_scope(self):
        self.doc["windows_ms_from_ack"]["at_ack"][1][1] = 250
        with self.assertRaisesRegex(ValueError,"Timing"):
            review.public(self.doc)

    def test_reported_flags(self):
        self.doc["reported"]["run1"]["decreases_above_band_in_first_50ms"] = [1]
        with self.assertRaisesRegex(ValueError,"screen"):
            review.reconstruct(self.doc,self.rows)

    def test_wrong_joint_total(self):
        self.doc["derived"]["at_ack"]["jointly_verified_positions"] = 49
        with self.assertRaisesRegex(ValueError,"Derived"):
            review.reconstruct(self.doc,self.rows)

    def test_published_export(self):
        data = review.archive(review.d5.wp.E/"r1_d5_guard_20261222",self.doc,self.rows)
        self.assertEqual(review.coverage(data,self.rows),self.doc["table_audit"])
        self.assertEqual(data[65][4::4],[39,46,19,13,48])
        data[65][4] += 1
        data[65][8] -= 1
        with self.assertRaisesRegex(ValueError,"frozen assembly"):
            review.coverage(data,self.rows)

    def test_synthetic_archive(self):
        # The first slice and within-bin splits here are invented for the test only.
        with TemporaryDirectory() as temp:
            root = Path(temp)
            with (root/"bins.csv").open("w", newline="") as f:
                out = csv.writer(f)
                out.writerow(review.d5.HEADER)
                for run,col in ((1,2),(2,10)):
                    for r in self.rows:
                        i,q = r[:2]
                        head = [run,i,review.d5.w.BASIS[i-1],q]
                        n0 = 10 if (run,i) in ((1,34),(2,16)) else 45
                        v = [n0,review.d5.w.REFERENCE[q],180,50]
                        for k in (col,col+4):
                            n,p,s,u = r[k:k+4]
                            v.extend([n//2,p,s//2,u//2,n-n//2,p,s-s//2,u-u//2])
                        out.writerow(head+v)
            env = [self.doc["commit"],self.doc["utc"],"Python "+self.doc["python"]]
            (root/"environment.txt").write_text("\n".join(env)+"\n")
            (root/"tests.txt").write_text("control ... ok\n"*11+"OK\n")
            for name in ("summary.txt","replay.txt"):
                text = "".join(k+" "+json.dumps(v,sort_keys=True)+"\n"
                               for k,v in self.doc["reported"].items())
                (root/name).write_text(text+"limits\nstatus\n")
            raw = "".join(f"{sha256((root/n).read_bytes()).hexdigest()}  {n}\n"
                          for n in review.FILES).encode()
            (root/"guard.sha256").write_bytes(raw)
            self.doc["bins_sha256"] = sha256((root/"bins.csv").read_bytes()).hexdigest()
            pin = sha256(raw).hexdigest()
            self.assertEqual(len(review.archive(root,self.doc,self.rows,pin=pin)),100)
            (root/"bins.csv").write_text("replacement")
            with self.assertRaisesRegex(ValueError,"digest"):
                review.archive(root,self.doc,self.rows,pin=pin)


if __name__ == "__main__":
    unittest.main()
