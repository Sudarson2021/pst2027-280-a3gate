"""Synthetic ACK boundaries, archived public controls and failure cases."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d5_guard as d
import replay_synthetic


class GuardStart(unittest.TestCase):
    def setUp(self):
        self.doc = d.wp.read("r1_writer_values_20261222.json")
        self.paired = []
        self.data = []
        for run in (1,2):
            for i,q in enumerate(d.w.BASIS[1:],1):
                p = d.w.REFERENCE[q]
                if run == 1:
                    self.paired.append([i,q]+[90,p,360,100]*4)
                self.data.append([run,i,d.w.BASIS[i-1],q]+[45,p,180,50]*5)

    def result(self):
        return d.analyse(self.data,self.paired)["run1"]

    def test_writer_reconstruction(self):
        _, groups = d.wp.public(d.wp.read("wp2_paired_20261222.json"))
        d.receipt(self.doc,groups)
        self.doc["report"]["groups"]["pilot"]["logged_100_at_these"] = 0
        with self.assertRaisesRegex(ValueError,"reconstruction"):
            d.receipt(self.doc,groups)

    def test_missing_receipt(self):
        _, groups = d.wp.public(d.wp.read("wp2_paired_20261222.json"))
        with TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            d.receipt(self.doc,groups,Path(tmp))

    def test_half_open(self):
        times = [i*d.w.GUARD for i in range(-1,6)]
        slots = list(zip(times,[50,1,2,3,4,5,51]))
        values = d.slices(slots,times,times,0)
        self.assertEqual(d.combine(values,0),[2,2,2,2,2,4,2,2])
        self.assertEqual(d.combine(values,1),[2,3,2,2,2,5,2,2])

    def test_incomplete_traffic(self):
        with self.assertRaisesRegex(ValueError,"span"):
            d.slices([], [0,249999999], [0,250000000],0)

    def test_one_early_high_peak(self):
        self.data[0][5] = 48
        out = self.result()
        self.assertEqual(out["decreases_above_band_in_first_50ms"],[1])
        self.assertEqual(out["changes"],[[1,"inconclusive_peaks","cap_effect"]])
        self.assertEqual(out["candidates_at_ack"],[])
        self.assertEqual(out["frozen"],{"VERIFIED":50})

    def test_tolerance_and_slot_boundary(self):
        self.data[0][4:6] = [5,11]
        self.assertEqual(self.result()["changes"],[])
        self.data[0][4] = 4
        self.assertEqual(self.result()["changes"],[[1,"sparse_slots","cap_effect"]])

    def test_candidate_requires_two_qualified_bins(self):
        self.data[0][5] = self.data[0][13] = 12
        self.paired[0][3] = 12
        self.assertEqual(self.result()["candidates_at_ack"],[1])
        self.data[0][6] = 132
        self.assertEqual(self.result()["candidates_at_ack"],[])
        self.assertEqual(self.result()["at_ack"]["low_source_demand"],1)

    def test_run_and_position(self):
        self.data[0],self.data[50] = self.data[50],self.data[0]
        with self.assertRaisesRegex(ValueError,"order"):
            self.result()
        self.data.pop()
        with self.assertRaisesRegex(ValueError,"schedule"):
            self.result()

    def test_frozen_change(self):
        self.data[0][-1] -= 1
        self.data[0][11] += 1
        with self.assertRaisesRegex(ValueError,"Frozen counts"):
            self.result()

    def test_invalid_slices(self):
        for index,x in ((5,53),(6,-1),(7,True),(4,0)):
            v = self.data[0].copy()
            v[index] = x
            with self.assertRaises(ValueError):
                d.combine(v[4:],0)

    def test_synthetic_extraction(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), patch.object(d.w,"ROOT",Path(tmp)):
            cap = Path(tmp)
            replay_synthetic.simulate(cap)
            rows = d.pairs.wp.rows(cap/"results.csv")
            data = d.extract(cap,1,rows)
            self.assertEqual(len(data),50)
            for row, line in zip(rows,data,strict=True):
                q = line[3]
                self.assertEqual(d.combine(line[4:],1),d.pairs.compact(row,[line[1],q,0,q,0]))
            rows[0]["observation_end_ns"] = "0"
            with self.assertRaisesRegex(ValueError,"endpoint"):
                d.extract(cap,1,rows[:1])


if __name__ == "__main__":
    unittest.main()
