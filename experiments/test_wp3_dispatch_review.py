"""Public records and synthetic unit tests. No real service calls."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_dispatch_review as d


class DispatchReview(unittest.TestCase):
    def test_matched_controls_different_effects(self):
        report, data, groups = d.public()
        self.assertEqual([r["effect"] for r in report], ["UNKNOWN","VERIFIED"])
        self.assertEqual([r["slots"] for r in report], [[48,55],[94,97]])
        self.assertEqual([r["recorded_request_ack_ids"] for r in report], [[34,0,3]]*2)
        self.assertEqual([r["ue_datagrams"] for r in report], [[141,156],[274,284]])
        self.assertEqual(groups["run1"][33],groups["run2"][33])
        self.assertEqual(len(data),50)

    def test_time_and_binding(self):
        record=dict(request_ns=1000000,ack_ns=1500000,observation_end_ns=251500000,
                    request_frame=7,response_frame=9,transport="ACK",attempt_id=34,
                    maximum_pct=100,prior_pct=20)
        self.assertEqual(d.timing(record,500000,100)["request_to_ack_us"],500)
        for field, wrong in (("request_frame",9),("attempt_id",33),("ack_ns",102),
                             ("transport","failure"),("observation_end_ns",251600000),
                             ("maximum_pct",75)):
            with self.assertRaises(ValueError):
                d.timing({**record,field:wrong},500000,100)
        with self.assertRaises(ValueError):
            d.timing(record,1010000,100)

    def test_file_inventory_does_not_execute_or_follow(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/"wp3_example.py").write_text("raise RuntimeError()\napp.control_slice_level_prb_quota()")
            (folder/"private.py").symlink_to(folder/"wp3_example.py")
            (folder/"bad.py").write_text("bad syntax!")
            counts,items=d.source_inventory(folder)
            self.assertEqual((counts["quota_call_files"],counts["adapter_names"],counts["skipped"]),(1,1,2))
            self.assertNotIn("example",str(counts))
            self.assertEqual(items[0]["quota_call_lines"],[2])

    def test_missing_inputs(self):
        with TemporaryDirectory() as tmp:
            self.assertEqual(d.source_inventory(Path(tmp)/"absent")[0]["status"],"UNAVAILABLE")
            self.assertIn("incomplete",d.attempt(d.previous,Path(tmp)))

    def test_metadata_is_not_authority(self):
        snapshot=dict(status="OBSERVED",services=[dict(service="wp3_adapter",state="running",count=1)])
        with patch.object(d.services,"snapshot",return_value=snapshot), \
             patch.object(d.roles,"inspect",return_value=("id","time","0","false","false")), \
             patch.object(d.roles,"query",side_effect=["PID COMMAND\n101 python3\n102 wp3_worker", "a"*40]) as cli:
            state, private = d.runtime()
        self.assertEqual(state["authority"],"UNVERIFIED")
        self.assertEqual(state["named_adapter"],1)
        self.assertEqual(state["candidate_running"],1)
        self.assertEqual(state["generic_python"],1)
        self.assertNotIn("a"*40,json.dumps(state))
        self.assertEqual(private["runner_image_revision"],"a"*40)
        self.assertEqual(cli.call_args_list[0].args,("top","id","-eo","pid,comm"))

    def test_race_and_no_docker(self):
        with patch.object(d.services,"snapshot",return_value={"status":"UNAVAILABLE","services":[]}), \
             patch.object(d.roles,"inspect",side_effect=[("first",),("second",),OSError()]), \
             patch.object(d.roles,"query",side_effect=["PID COMMAND\n101 python3", ""]):
            self.assertEqual(d.runtime()[0]["runner"],"CHANGED_DURING_SAMPLE")
            self.assertEqual(d.runtime()[0]["runner"],"UNAVAILABLE")

    def test_process_columns(self):
        self.assertEqual(d.executable_names("  PID  COMM\n 12 python3\n 13 worker thread"),
                         ["python3", "worker thread"])
        for raw in ("", "PID COMMAND", "COMMAND\npython3", "PID ARGS\n1 python3",
                    "PID COMMAND\n0 x", "PID COMMAND\n1 x\n1 y", "PID COMMAND\n7",
                    "PID COMMAND\nx python3"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                d.executable_names(raw)

    def test_runner_only_compares_formats_and_redacts(self):
        err = d.subprocess.CalledProcessError(1, "top", stderr="hidden: Couldn't find PID field in ps output")
        snapshot = d.services.summarize(["python_xapp_runner|running", "hidden|running"])
        with (patch.object(d.services, "snapshot", return_value=snapshot),
              patch.object(d.roles, "inspect", return_value=("hidden",)),
              patch.object(d.roles, "query", side_effect=[
                  err, "PID COMMAND\n34567 wp3_hidden\n34568 python3", "a"*40]) as query,
              patch.object(d, "public", side_effect=AssertionError),
              patch.object(sys, "argv", ["review", "--runner-only"]),
              d.redirect_stdout(d.StringIO()) as out):
            d.main()
        self.assertEqual([c.args[-1] for c in query.call_args_list[:2]], ["comm", "pid,comm"])
        text = out.getvalue()
        for value in ("hidden", "34567", "34568", "a"*40, "python3"):
            self.assertNotIn(value, text)
        row = json.loads(text.splitlines()[0].removeprefix("Runner indicators: "))
        self.assertEqual(row["previous_top_format"], "PID_REQUIRED")
        self.assertEqual(row["process_sample"], "OBSERVED")
        self.assertEqual(row["runner_service_running"], 1)
        self.assertEqual(row["authority"], "UNVERIFIED")

    def test_independent_checks(self):
        for top, revision, process_status, label in (
                ("PID CMD\n1 python3", OSError(), "OBSERVED", "QUERY_FAILED"),
                ("PID CMD\n1 python3", "", "OBSERVED", "ABSENT"),
                (OSError(), "a"*40, "QUERY_FAILED", "HEX_REFERENCE"),
                ("bad output", "release", "UNEXPECTED_OUTPUT", "OTHER")):
            with (patch.object(d.services, "snapshot", return_value=d.services.summarize([])),
                  patch.object(d.roles, "inspect", return_value=("id",)),
                  patch.object(d.roles, "query", side_effect=[top, revision])):
                state, private = d.runtime()
            self.assertEqual(state["runner"], "OBSERVED")
            self.assertEqual((state["process_sample"], state["revision_label"]), (process_status, label))
            self.assertEqual("generic_python" in state, process_status == "OBSERVED")
            self.assertEqual("runner_image_revision" in private, label == "HEX_REFERENCE")

    def test_stopped_service_and_failed_recheck(self):
        snapshot = d.services.summarize(["python_xapp_runner|exited"])
        with (patch.object(d.services, "snapshot", return_value=snapshot),
              patch.object(d.roles, "inspect", side_effect=[None, ("id",), OSError()]),
              patch.object(d.roles, "query", side_effect=["PID COMM\n12 python", "a"*40]) as query):
            state, _ = d.runtime()
            query.assert_not_called()
            self.assertEqual(state["runner_service_instances"], 1)
            self.assertEqual(state["runner_service_running"], 0)
            self.assertEqual(state["inspection"], "RUNNING_ROLE_UNCONFIRMED")
            state, private = d.runtime()
            self.assertEqual(state["inspection"], "RECHECK_FAILED")
            self.assertNotIn("generic_python", state)
            self.assertNotIn("runner_image_revision", private)

    def test_join_and_reopened_trace(self):
        # Mock only the archive inputs and previously tested replay routines.
        report, table, groups = d.public()
        saved = d.wp.read("r1_writer_values_20261222.json")["report"]["groups"]["run2"]
        row = dict(request_ns=1000000,ack_ns=1500000,observation_end_ns=251500000,
                   request_frame=7,response_frame=9,transport="ACK",attempt_id=34,
                   maximum_pct=100,prior_pct=20,verdict="VERIFIED")
        events=[]
        for n,t,kind,src,dst in [(7,"0.001","Request","a","b"), (9,"0.0015","Acknowledge","b","a")]:
            events.append({"frame.number":n,"frame.time_epoch":t,"e2ap.ricRequestorID":"34",
                           "_ws.col.info":"RICcontrol"+kind,"ip.src":src,"ip.dst":dst,
                           "sctp.srcport":src,"sctp.dstport":dst,"sctp.verification_tag":"t"})
        with TemporaryDirectory() as temp:
            base=Path(temp)
            cap=base/d.deploy.RUNS[1][0]/"capture"
            cap.mkdir(parents=True)
            (cap/"e2.pcap").write_bytes(b"fixture")
            bins=[line[10:18] for line in table]
            with (patch.object(d.deploy,"archive",return_value={"writer":"WP2_DIRECT"}),
                  patch.object(d.deploy,"verified",return_value=b"python_xapp_runner writer.py"),
                  patch.object(d.deploy,"entry",return_value=d.deploy.digest(b"fixture")),
                  patch.object(d.logs,"holdout",return_value=([(500000,100)]*50,[])),
                  patch.object(d.logs,"compare",return_value=saved),
                  patch.object(d.pairs,"replay",return_value=bins),
                  patch.object(d.pairs.wp,"rows",return_value=[row]*50),
                  patch.object(d.pairs.w.g1,"read_rows",return_value=events),
                  patch.object(d.frames,"selected",return_value={7:b"req",9:b"ack"}),
                  patch.object(d.frames,"classify",return_value="BOTH_MATCH")):
                result=d.trace(base,2,table,groups)
                self.assertEqual(result["effect"],report[1]["effect"])
                self.assertEqual(result["approval_link"],"UNESTABLISHED")
                self.assertEqual(result["reservation_link"],"UNESTABLISHED")
                events[1]["frame.number"]=10
                with self.assertRaisesRegex(ValueError,"Event mismatch"):
                    d.trace(base,2,table,groups)
                events[1]["frame.number"]=9
                (cap/"e2.pcap").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError,"Capture mismatch"):
                    d.trace(base,2,table,groups)

    def test_private_manifest_integrity(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            payload = dict(script_sha256=d.deploy.digest((d.HERE/"wp3_deployment_review.py").read_bytes()),
                           archive=[dict(writer="WP2_DIRECT")]*2)
            state = dict.fromkeys(("writer_identity","restricted_adapter","exclusive_writer",
                                   "credential_isolation"),"UNVERIFIED")
            contents={"private.json":json.dumps(payload),"roles.json":json.dumps(state),
                      "summary.txt":"version\ntime\n"}
            for name,data in contents.items():
                (folder/name).write_text(data)
            listing="".join(f"{d.deploy.digest(v.encode())}  {k}\n" for k,v in contents.items()).encode()
            (folder/"review.sha256").write_bytes(listing)
            reference=dict(commit="version",utc="time",reported_review_manifest_sha256=d.deploy.digest(listing))
            with patch.object(d.wp,"read",return_value=reference):
                self.assertEqual(d.previous(folder),"MATCHED")
                (folder/"private.json").write_text("changed")
                with self.assertRaises(ValueError):
                    d.previous(folder)


if __name__=="__main__":
    unittest.main()
