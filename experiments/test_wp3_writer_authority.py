"""Offline controls for handoff reconstruction, historical grouping and local role summaries."""
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import wp3_writer_authority as w
import wp3_service_roles as roles


class Writer(unittest.TestCase):
    def test_original_five_files(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            files = w.reconstruct(json.loads(w.META.read_bytes()),
                                  (w.E/"wp3_byte_handoff_20261222.json").read_bytes())
            for n,b in files.items():
                (folder/n).write_bytes(b)
            self.assertEqual(w.handoff(folder), w.handoff())
            (folder/"encoder.json").write_bytes(b"other")
            with self.assertRaises(ValueError):
                w.handoff(folder)

    def test_time_change(self):
        meta = json.loads(w.META.read_bytes())
        meta["test_seconds"] += 0.001
        with self.assertRaises(ValueError):
            w.reconstruct(meta, (w.E/meta["reference"]).read_bytes())

    def test_groups_and_limits(self):
        doc = w.assessment(w.handoff())
        self.assertEqual(doc, json.loads(w.REPORT.read_bytes()))
        g = doc["grouping"]
        self.assertEqual(g["request_ids_and_bytes"]["groups_by_size"], {"1":1,"2":49,"3":1})
        self.assertEqual(g["bytes_only"]["groups_by_size"], {"20":3,"21":2})
        self.assertEqual(g["archive_and_request_ids"]["requests_in_repeated_groups"],2)
        self.assertEqual(doc["historical_approval_link"],"UNESTABLISHED")
        self.assertEqual(doc["exclusive_writer"],"UNVERIFIED")

    def test_identifier_reassignment(self):
        rows = w.public_rows(w.handoff())
        other = list(rows)
        other[0],other[1] = (rows[0][:2]+rows[1][2:],rows[1][:2]+rows[0][2:])
        self.assertEqual(w.counts(r[2:] for r in rows),w.counts(r[2:] for r in other))
        with self.assertRaises(ValueError):
            w.compare(other,rows)

    def test_header_message_order(self):
        refs = w.handoff()
        refs[35] = tuple(reversed(refs[35]))
        with self.assertRaises(ValueError):
            w.public_rows(refs)

    def test_wrong_pilot_id_or_missing_row(self):
        rows = w.public_rows(w.handoff())
        for changed in [rows[:-1], rows[:-1]+[("pilot",2,2,*rows[-1][3:])]]:
            with self.assertRaises(ValueError):
                w.compare(changed,rows)


class Roles(unittest.TestCase):
    def line(self, service, cid, start="time"):
        return f"ric-m2|{service}|{cid*64}|running|{start}|0|false|false"

    def observe(self, ids="PID EUID\n91 12345",changed=False):
        a = self.line("python_xapp_runner","a")
        b = self.line("e2term","b")
        last = self.line("e2term","b","restart") if changed else b
        with patch.object(roles,"query",side_effect=[a,"PID EUID\n39 12345",b,ids,a,last]):
            return roles.observe()

    def test_matching_accounts_redacted(self):
        doc = self.observe()
        self.assertEqual(doc["daemon_view_euid_overlap"],"YES")
        for text in ("a"*64,"12345","python_xapp_runner"):
            self.assertNotIn(text,json.dumps(doc))
        self.assertEqual(doc["writer_identity"],"UNVERIFIED")

    def test_disjoint_accounts_cannot_establish_authority(self):
        doc = self.observe("PID UID\n13 0")
        self.assertEqual(doc["daemon_view_euid_overlap"],"NO")
        self.assertTrue(doc["roles"]["termination"]["euid_zero_seen"])
        for k in ("restricted_adapter","exclusive_writer","credential_isolation"):
            self.assertEqual(doc[k],"UNVERIFIED")

    def test_changed_container(self):
        doc = self.observe(changed=True)
        self.assertEqual(doc["daemon_view_euid_overlap"],"UNKNOWN")
        self.assertEqual(doc["roles"]["termination"],{"status":"CHANGED_OR_UNCONFIRMED"})

    def test_malformed_process_table(self):
        for sample in ("PID EUID","PID EUID\n42 root","PID EUID\n42 0\n42 1","PID COMMAND\n42 1"):
            with self.assertRaises(ValueError):
                roles.account_set(sample)

    def test_other_project_and_timeout(self):
        with patch.object(roles,"query",side_effect=[self.line("python_xapp_runner","a").replace(
                "ric-m2","other"),subprocess.TimeoutExpired("docker",10)]) as q:
            self.assertEqual(roles.observe()["daemon_view_euid_overlap"],"UNKNOWN")
            self.assertEqual(q.call_count,2)
            self.assertTrue(all(call.args[0]=="inspect" for call in q.call_args_list))

    def test_local_read_only(self):
        a,b = self.line("python_xapp_runner","a"),self.line("e2term","b")
        samples = [a,"PID EUID\n1 0",b,"PID EUID\n2 1",a,b]
        with patch.object(subprocess,"run",side_effect=[
                subprocess.CompletedProcess([],0,s) for s in samples]) as run:
            roles.observe()
            self.assertEqual(run.call_count,6)
            for call in run.call_args_list:
                cmd = call.args[0]
                self.assertEqual(cmd[:4],["docker","--host","unix:///var/run/docker.sock","container"])
                self.assertIn(cmd[4],{"inspect","top"})
                if cmd[4]=="top":
                    self.assertEqual(cmd[6:],["-eo","pid,euid"])
                else:
                    self.assertNotIn(".Env",cmd[6])
                self.assertFalse(any(k.startswith("DOCKER_") for k in call.kwargs["env"]))


def synthetic():
    from pycrate_asn1dir.E2AP import E2AP_PDU_Descriptions
    from test_r1_control_fields import fixture, frame
    from r1_d4_message import fixed_bytes
    refs = w.handoff()
    expected = w.public_rows(refs)
    header = bytes.fromhex("0100000102000005")
    pack = E2AP_PDU_Descriptions.E2AP_PDU.to_aper
    groups = w.fields.prior(w.fields.frames.read("control_frames_20261221"))
    def exercise(bad):
        def simulate(base, visit):
            for group, rows in groups.items():
                path = base/(group+".pcap")
                link = {"run1":1,"run2":113,"pilot":276}[group]
                path.write_bytes(struct.pack("<IHHIIII",0xa1b2c3d4,2,4,0,0,262144,link))
                data, pairs = {}, []
                for i,q,_ in rows:
                    rid = 1 if group=="pilot" else i
                    req,ack = 2*i-1,2*i
                    msg = fixed_bytes(q)
                    if group=="run1" and i==1:
                        if bad=="message":
                            msg = fixed_bytes(35)
                        if bad=="identity":
                            rid = 2
                    data[req] = frame(link,pack(fixture(True,rid,header,msg)))
                    data[ack] = frame(link,pack(fixture(False,2 if bad=="ack" and i==1 else rid)))
                    pairs.append(([req,ack],[req,ack],q))
                visit(group,path,pairs,data)
            return groups
        with TemporaryDirectory() as tmp, patch.object(w.fields.frames,"audit",simulate):
            return w.compare(w.replay(Path(tmp),refs),expected)
    w.check(exercise(None)==w.assessment(refs)["grouping"],"Synthetic replay")
    for edit, reason in (("message","Received IE mismatch"),("identity","Per-position identity"),
                         ("ack","Request and ACK differ")):
        try:
            exercise(edit)
        except ValueError as exc:
            if reason in str(exc):
                continue
            raise
        raise ValueError("Changed input accepted")
    print("Synthetic decoder check passed for 102 pairs and three negative controls. No lab data.")


if __name__=="__main__":
    if sys.argv[1:]==["--synthetic"]:
        synthetic()
    else:
        unittest.main()
