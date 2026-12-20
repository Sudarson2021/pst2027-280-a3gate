"""Constructed rows from the published exclusions. No laptop CSV required."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d2_attribution as audit


def examples():
    t = audit.read(audit.EVIDENCE/"wp2_replication_20261218.json")["targets_pct_in_order"]
    ref = audit.read(audit.EVIDENCE/"r1_d2_control_20261219.json")
    d, w = [], []
    for run in audit.RUNS:
        def verdict(n):
            return "UNKNOWN" if run == "run1" and n == 34 else "VERIFIED"
        for i, (a,b) in enumerate(zip(t, t[1:]), 1):
            pre, post = verdict(i), verdict(i+1)
            sparse = run == "run2" and i == 31
            result, reason = "UNKNOWN", "initial_sparse_slots"
            if post == "UNKNOWN":
                reason = "after_sparse_slots"
            elif pre == "VERIFIED":
                result = ("ABOVE" if a < b else "BELOW") + "_EARLIER_BAND"
                reason = "later_band_matched"
            row = dict(run=run, first=i, second=i+1, earlier_pct=a, later_pct=b,
                       earlier_verdict=pre, later_verdict=post, comparison=result, reason=reason)
            if i == 1:
                row.update({k:json.dumps(v) for k,v in ref["runs"][run]["first_pair"].items()})
            d.append(row)
            w.append(dict(run=run, previous=i, next=i+1, prior_pct=a, next_pct=b, frozen=pre,
                          recent="UNKNOWN" if sparse else "VERIFIED",
                          reason="sparse_slots" if sparse else ("restore_effect" if a==100 else "cap_effect"),
                          refresh="STATE_BLOCKED" if sparse or pre=="UNKNOWN" else "RESERVED"))
    return [[{k:str(v) for k,v in r.items()} for r in rows] for rows in (d,w)]


class Audit(unittest.TestCase):
    def test_shuffled_grid(self):
        d,w = examples()
        report = audit.join(d,w[::-1])
        self.assertEqual(report["counts"], dict(qualified_reserved=95, qualified_blocked=1,
                                                unknown_reserved=1, unknown_blocked=1))
        self.assertEqual([r[:3] for r in report["exceptions"]],
                         [["run1",33,34],["run1",34,35],["run2",31,32]])

    def test_duplicate(self):
        d,w = examples()
        with self.assertRaises(ValueError):
            audit.join(d, w[:-1]+[w[0]])

    def test_missing(self):
        d,w = examples()
        with self.assertRaises(ValueError):
            audit.join(d[:-1],w)

    def test_changed_target(self):
        d,w = examples()
        w[10]["prior_pct"] = "99"
        with self.assertRaises(ValueError):
            audit.join(d,w)

    def test_future_verdict_cannot_block_earlier_reservation(self):
        d,w = examples()
        w[32]["refresh"] = "STATE_BLOCKED"
        with self.assertRaises(ValueError):
            audit.join(d,w)

    def test_assignment_swapped_same_total(self):
        d,w = examples()
        w[0]["refresh"],w[33]["refresh"] = w[33]["refresh"],w[0]["refresh"]
        with self.assertRaises(ValueError):
            audit.join(d,w)

    def test_service_count(self):
        s = dict(status="OBSERVED", approved_second_writer="UNVERIFIED",
                 services=[dict(service=k,state="running",count=1)
                           for k in ["python_xapp_runner", *range(6)]])
        self.assertEqual(audit.services(s)["approved_second_writer"], "UNVERIFIED")
        s["services"][0]["count"] = 2
        with self.assertRaises(ValueError):
            audit.services(s)

    def test_signed_examples(self):
        report = audit.fixture()
        self.assertEqual(report, audit.read(audit.EVIDENCE/"r1_d2_attribution_fixture_20261219.json"))
        self.assertEqual(list(report["outcomes"].values()).count("UNATTRIBUTED"),13)


if __name__ == "__main__":
    unittest.main()
