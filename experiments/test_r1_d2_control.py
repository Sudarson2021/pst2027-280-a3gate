from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d2_control as d
import r1_d2_services as services
from unittest.mock import patch
from types import SimpleNamespace


def inputs(old=20, new=35):
    a = dict(attempt_id=1, maximum_pct=old, observation_end_ns=250*d.MS, verdict="VERIFIED",
             reason="cap_effect", transport="ACK")
    b = dict(attempt_id=2, maximum_pct=new, request_ns=450*d.MS, prior_pct=old,
             verdict="VERIFIED", reason="restore_effect" if new == 100 else "cap_effect",
             transport="ACK")
    return a, b, [[50, d.REF[old], 30, 1] for _ in range(2)], [[50, d.REF[new], 30, 1] for _ in range(2)]


class D2(unittest.TestCase):
    def test_directed_grid(self):
        for a in d.REF:
            for b in d.REF:
                if a != b:
                    self.assertEqual(d.compare_pair(*inputs(a,b))[0],
                                     "ABOVE_EARLIER_BAND" if b>a else "BELOW_EARLIER_BAND")

    def test_inadequate_before(self):
        for col, value in ((0,49),(1,12),(2,29.999),(3,0)):
            a,b,x,y = inputs()
            x[1][col] = value
            self.assertEqual(d.compare_pair(a,b,x,y)[0], "UNKNOWN")

    def test_unknown_at_either_end(self):
        a,b,x,y = inputs()
        self.assertEqual(d.compare_pair(dict(a, verdict="UNKNOWN", reason="sparse_slots"),b,x,y),
                         ("UNKNOWN","initial_sparse_slots"))
        y[0][0] = 48
        self.assertEqual(d.compare_pair(a,dict(b, verdict="UNKNOWN", reason="sparse_slots"),x,y),
                         ("UNKNOWN","after_sparse_slots"))

    def test_no_cherry_picking(self):
        a,b,x,y = inputs()
        y[1][1] = d.REF[20]
        with self.assertRaises(ValueError):
            d.compare_pair(a,b,x,y)

    def test_boundaries(self):
        a,b,x,y = inputs()
        x[0][1] += 1
        y[0][1] -= 1
        self.assertEqual(d.compare_pair(a,b,x,y)[0], "ABOVE_EARLIER_BAND")
        for change in (dict(request_ns=b["request_ns"]-1),dict(attempt_id=3),
                       dict(prior_pct=50),dict(transport="failure")):
            with self.assertRaises(ValueError):
                d.compare_pair(a,dict(b,**change),x,y)

    def test_missing_bin(self):
        a,b,x,y = inputs()
        with self.assertRaises(ValueError):
            d.compare_pair(a,b,x,y[:1])

    def test_archived_d3_numbers(self):
        e = d.saved.EVIDENCE
        ref = d.read(e/"r1_d3_delivery_20261219.json")["report"]
        timing = d.read(e/"r1_d3_timing_20261219.json")
        self.assertEqual(ref["timing_manifest_sha256"], timing["audit_manifest_sha256"])
        self.assertEqual([r["unique"] for r in ref["bins"]], timing["timing"]["ue_counts"])
        self.assertEqual(sum(r["received"] for r in ref["bins"]),123)
        for row in ref["bins"]:
            low, med, high = row["capture_gap_min_median_max_ms"]
            self.assertTrue(0 < low <= med <= high)
            self.assertEqual(row["absent"]+row["ambiguous"]+row["reversed_time"],0)
        self.assertEqual(ref["decision"], "INCONCLUSIVE")


class ServiceCheck(unittest.TestCase):
    def test_duplicate_and_stopped(self):
        rows = services.summarize(["runner|running","runner|running","second|exited"])
        self.assertEqual(rows["services"], [
            dict(service="runner",state="running",count=2),
            dict(service="second",state="exited",count=1)])

    def test_no_project_or_malformed(self):
        self.assertEqual(services.summarize([])["status"],"PROJECT_NOT_SEEN")
        for value in ("|running","runner|running|other","one|invalid"):
            self.assertEqual(services.summarize([value])["status"],"UNRECOGNISED_METADATA")

    def test_local_only(self):
        with patch.dict(services.os.environ, DOCKER_CONTEXT="other", DOCKER_HOST="other"), \
             patch.object(services.subprocess, "run", return_value=SimpleNamespace(returncode=1)) as run:
            self.assertEqual(services.snapshot()["status"],"UNAVAILABLE")
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[1:5], ["--host","unix:///var/run/docker.sock","container","ls"])
        self.assertIn("label=com.docker.compose.project=ric-m2",cmd)
        self.assertNotIn("DOCKER_CONTEXT",run.call_args.kwargs["env"])
        self.assertNotIn("DOCKER_HOST",run.call_args.kwargs["env"])


if __name__ == "__main__":
    unittest.main()
