from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_wp2_coverage as a


def synthetic(run="run1", attempt=1, target=20, ref=10, sparse=()):
    bins = [[48 if i in sparse else 94, ref, 35, 5] for i in range(40)]
    for i in range(39):
        thin = i in sparse or i+1 in sparse
        yield dict(run=run, attempt=attempt, target_pct=target,
                   frozen="UNKNOWN" if (run, attempt)==("run1",34) else "VERIFIED",
                   start_ms=250+100*i, end_ms=450+100*i,
                   result="UNKNOWN" if thin else "MATCH",
                   reason="sparse_slots" if thin else ("restore_effect" if target==100 else "cap_effect"),
                   bins_slots_peak_source_ue=json.dumps(bins[i:i+2]))


class Coverage(unittest.TestCase):
    def test_edges_and_episode_merging(self):
        b, _ = a.unpack(list(synthetic(sparse=[0,1,5,39])), "run1", 1, 20, 10)
        out = a.summarise(b, 10)
        self.assertEqual([out[k] for k in ("sparse_bins","affected_windows","episodes","longest_ms")],
                         [4,5,3,200])
        self.assertEqual(json.loads(out["spans_ms"]), [[250,450],[750,850],[4150,4250]])

    def test_one_sparse_bin_two_windows(self):
        b, counts = a.unpack(list(synthetic(sparse=[1])), "run1", 1, 20, 10)
        self.assertEqual((a.summarise(b,10)["sparse_bins"],counts["sparse_slots"]), (1,2))

    def test_inconsistent_shared_value(self):
        rows = list(synthetic())
        pair = json.loads(rows[1]["bins_slots_peak_source_ue"])
        pair[0][0] = 95
        rows[1]["bins_slots_peak_source_ue"] = json.dumps(pair)
        with self.assertRaisesRegex(ValueError,"Shared bin"):
            a.unpack(rows, "run1", 1, 20, 10)

    def test_metadata_and_outcomes(self):
        for key, wrong in (("start_ms",251), ("attempt",2), ("frozen","UNKNOWN"),
                           ("result","UNKNOWN"), ("bins_slots_peak_source_ue","[null,null]")):
            rows = list(synthetic())
            rows[0][key] = wrong
            with self.assertRaises(ValueError):
                a.unpack(rows, "run1", 1, 20, 10)

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            a.unpack(list(synthetic())[:-1], "run1", 1, 20, 10)

    def test_synthetic_grid(self):
        schedule = json.loads((a.DATA/"wp2_replication_20261218.json").read_text())
        public = json.loads((a.DATA/"wp2_persistence_20261219.json").read_text())
        rows = []
        # Artificial positions chosen to exercise the aggregate checks.
        for run, thin in [("run1",{1:4,2:4,4:5,9:3,3:3,6:3}),("run2",{1:2,2:2,3:2,6:2})]:
            for n, target in enumerate(schedule["targets_pct_in_order"],1):
                ref = schedule["frozen_rule"]["reference_peak_prbs_by_pct"][str(target)]
                rows.extend(synthetic(run,n,target,ref,range(1,thin.get(n,0))))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(len(a.audit(rows,public,schedule)),100)
            with self.assertRaises(ValueError):
                a.audit(rows[:-1],public,schedule)


if __name__ == "__main__":
    unittest.main()
