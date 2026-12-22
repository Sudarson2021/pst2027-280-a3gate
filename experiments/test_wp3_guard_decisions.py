"""Pair identities, frozen outcomes and the private refresh interface."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_guard_decisions as g


class GuardDecisions(unittest.TestCase):
    def setUp(self):
        self.doc = g.wp.read("wp3_readback_laptop_20261219.json")
        self.result = json.loads(g.REPORT.read_bytes())
        self.records = self.result["rows"]

    def test_full_replay(self):
        states = g.observed()
        records = g.evaluate(states,g.refresh(self.doc),self.doc)
        self.assertEqual(g.summarise(records,self.doc), self.result)
        self.assertEqual(self.result["changed"],[[2,16,17]])
        self.assertEqual(records[64],[2,16,75,100,"UNKNOWN","VERIFIED","VERIFIED",
                                      "STATE_BLOCKED","RESERVED"])

    def test_prior_unknown_and_sparse_refresh(self):
        self.assertEqual(self.records[33][4:],["UNKNOWN","UNKNOWN","VERIFIED",
                                              "STATE_BLOCKED","STATE_BLOCKED"])
        self.assertEqual(self.records[79][4:],["VERIFIED","VERIFIED","UNKNOWN",
                                              "STATE_BLOCKED","STATE_BLOCKED"])

    def test_no_lookahead(self):
        states = g.observed()
        states[2,17] = ["UNKNOWN","UNKNOWN"]
        rows = g.evaluate(states,g.refresh(self.doc),self.doc)
        self.assertEqual(rows[64],self.records[64])
        self.assertEqual(rows[65][-2:],["STATE_BLOCKED","STATE_BLOCKED"])
        self.assertEqual(rows[66:],self.records[66:])

    def test_grid(self):
        for data in (self.records[:-1], self.records[::-1], self.records+[self.records[-1]]):
            with self.assertRaisesRegex(ValueError,"grid"):
                g.summarise(data,self.doc)

    def test_wrong_position_same_counts(self):
        self.doc["runs"]["run2"]["blocked_pair"]["previous"] = 32
        with self.assertRaisesRegex(ValueError,"position"):
            g.refresh(self.doc)

    def test_incomplete_refresh_summary(self):
        self.doc["runs"]["run1"]["recent"] = {"VERIFIED":48}
        with self.assertRaisesRegex(ValueError,"totals"):
            g.refresh(self.doc)

    def test_frozen_block_reassigned(self):
        self.records[33][-1],self.records[32][-1] = self.records[32][-1],self.records[33][-1]
        with self.assertRaisesRegex(ValueError,"Frozen"):
            g.summarise(self.records,self.doc)

    def synthetic(self):
        rows = []
        for run,i,q,nxt,_,old,recent,_,decision in self.records:
            reason = "restore_effect" if q==100 else "cap_effect"
            bins = [[90,g.d5.w.REFERENCE[q],35.04,6.048] for _ in range(2)]
            if recent=="UNKNOWN":
                reason = "sparse_slots"
                bins[0][0] = 47
            rows.append(dict(run=f"run{run}",previous=i,next=i+1,prior_pct=q,next_pct=nxt,
                             frozen=old,recent=recent,reason=reason,refresh=decision,
                             bins_slots_peak_source_ue=json.dumps(bins),gap_ns=4751000000))
        return rows

    def test_private_checks(self):
        for name,value in (("gap_ns",249999999),("next",31),("reason","cap_effect"),
                           ("bins_slots_peak_source_ue","[[80,10,35,6],[80,10,35,6]]")):
            rows = self.synthetic()
            rows[79][name] = value
            with self.assertRaises(ValueError):
                g.compare_private(rows,self.records)

    def test_synthetic_archive(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            rows = self.synthetic()
            with (folder/"pairs.csv").open("w",newline="") as stream:
                out = csv.DictWriter(stream,fieldnames=list(rows[0]))
                out.writeheader()
                out.writerows(rows)
            files = ["environment.txt","tests.txt","pairs.csv","summary.txt"]
            for name in files:
                if name != "pairs.csv":
                    (folder/name).write_text("synthetic")
            listing = "".join(f"{sha256((folder/n).read_bytes()).hexdigest()}  {n}\n" for n in files)
            (folder/"readback.sha256").write_text(listing)
            with patch.object(g,"READBACK",sha256(listing.encode()).hexdigest()):
                g.compare_private(g.private_rows(folder), self.records)
                (folder/"pairs.csv").write_text("changed")
                with self.assertRaisesRegex(ValueError,"digest"):
                    g.private_rows(folder)


if __name__ == "__main__":
    unittest.main()
