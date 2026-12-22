"""Synthetic paired counts and checks on public metadata. No live operations."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import r1_paired_effects as p


class Paired(unittest.TestCase):
    def setUp(self):
        self.doc = p.frames.read("control_fields_20261221")
        self.groups = p.receipt(self.doc)
        self.ref = json.loads((p.wp.EVIDENCE/p.frames.RUNS[1][1]).read_bytes())
        self.rows = []
        for i,q in enumerate(self.ref["targets_pct_in_order"],1):
            if i == 34:
                self.rows.append([i,q,48,48,366,141,55,48,363,156,94,48,364,274,97,48,365,284])
            else:
                self.rows.append([i,q]+[80,p.w.REFERENCE[q],365,100]*4)

    def result(self):
        return p.evaluate(self.rows,self.groups,self.ref)

    def test_public_reconstruction(self):
        self.assertEqual(sum(map(len,self.groups.values())),102)
        with redirect_stdout(StringIO()):
            p.controls(self.ref,self.groups)

    def test_private_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/"fields.sha256").write_text("replaced")
            with self.assertRaisesRegex(ValueError,"Private field manifest"):
                p.receipt(self.doc,Path(tmp))

    def test_replaced_entry(self):
        self.doc["reconstructed_entries"]["tests.txt"]="f"*64
        with self.assertRaisesRegex(ValueError,"Field manifest"):
            p.receipt(self.doc)

    def test_wrong_maximum_count(self):
        self.doc["maxima_pct"]["run1"]["20"]=11
        with self.assertRaisesRegex(ValueError,"Quota counts"):
            p.receipt(self.doc)

    def test_peak_equality_independent_of_coverage(self):
        stats = self.result()
        self.assertEqual(stats[100]["both_verified"],9)
        self.assertEqual(stats[100]["identical_peak_pairs"],10)

    def test_tolerance_distinct_from_equality(self):
        self.rows[0][3] += 1
        stats = self.result()
        self.assertEqual(stats[20]["both_verified"],10)
        self.assertEqual(stats[20]["both_exact_reference"],9)
        self.assertEqual(stats[20]["identical_peak_pairs"],9)

    def test_order_and_missing(self):
        self.rows.reverse()
        with self.assertRaisesRegex(ValueError,"Position"):
            self.result()
        self.rows.pop()
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            self.result()

    def test_same_total_wrong_run(self):
        self.rows[33][2:10],self.rows[33][10:] = self.rows[33][10:],self.rows[33][2:10]
        with self.assertRaisesRegex(ValueError,"Attempt 34"):
            self.result()

    def test_different_decoded_field(self):
        self.groups["run2"][0][3]=35
        with self.assertRaisesRegex(ValueError,"Position"):
            self.result()

    def test_quality_boundaries(self):
        v = [50,10,313,1]*2
        self.assertEqual(p.verdict(20,v)[0],"VERIFIED")
        for index,n,reason in [(0,49,"sparse_slots"),(6,312,"low_source_demand"),
                               (7,0,"missing_ue_delivery")]:
            changed = v.copy()
            changed[index] = n
            self.assertEqual(p.verdict(20,changed),("UNKNOWN",reason))

    def test_nonintegral_count(self):
        self.assertEqual(p.packets(35.04),365)
        with self.assertRaisesRegex(ValueError,"packet count"):
            p.packets(35.041)

    def test_private_layout_with_synthetic_logs(self):
        import replay_synthetic
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            root = Path(tmp)
            cap = root/"capture"
            cap.mkdir()
            with patch.object(p.w,"ROOT",cap):
                replay_synthetic.simulate(cap)
            (cap/"schedule.csv").rename(root/"schedule.csv")
            for name,module in (("wp2.py",p.w),("review_g1.py",p.w.g1)):
                (root/name).write_bytes(Path(module.__file__).read_bytes())
            original = (cap/"results.csv").read_bytes()
            with patch.object(p.wp,"check_manifests"), patch.object(p.wp,"compare"):
                result = p.replay(root,{},self.ref,"run1",self.groups["run1"])
            self.assertEqual(len(result),50)
            self.assertEqual((cap/"results.csv").read_bytes(),original)
            self.assertEqual(p.verdict(20,result[0])[0],"DIVERGED")


if __name__=="__main__":
    unittest.main()
