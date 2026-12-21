"""Synthetic raw captures and temporary archives only."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import audit_r1_d3_rehearsal as audit
from test_r1_d3_rehearsal import HEADER, record

M = audit.r.MS
T = 35*audit.NS


class Replay(unittest.TestCase):
    def setUp(self):
        self.ref = audit.r.g.read("d3_rehearsal_20261221")
        self.result = self.ref["result"]
        self.obs = self.result["observer"]

    def test_record(self):
        audit.public(self.ref)
        audit.sources()

    def test_timing_disagreement(self):
        self.obs["margin_ms"] += .001
        with self.assertRaisesRegex(ValueError,"timeline"):
            audit.public(self.ref)

    def test_incorrect_binding(self):
        self.ref["binding"]["setup_frames"].reverse()
        with self.assertRaisesRegex(ValueError,"link"):
            audit.public(self.ref)

    def test_failed_window(self):
        self.result["final"]["bins"][1][0]=49
        with self.assertRaisesRegex(ValueError,"final"):
            audit.public(self.ref)

    def test_d3_cannot_be_promoted(self):
        self.ref["original_d3"]="VERIFIED"
        with self.assertRaisesRegex(ValueError,"Scope"):
            audit.public(self.ref)

    def test_missing_check(self):
        del self.result["checks"]["delivery_span"]
        with self.assertRaisesRegex(ValueError,"checks"):
            audit.public(self.ref)

    def test_missing_source_record(self):
        self.obs.update(marker_ns=T,cutoff_ns=T-50*M,observed_through_ns=T-20*M)
        with self.assertRaisesRegex(ValueError,"absent"):
            audit.recount([0,T],self.obs,self.result)

    def test_early_pass_lost_tail(self):
        tx=[0]+[T+i*M for i in (-250,-200,-150,-100) for _ in range(183)]+[T-50*M,T]
        self.obs.update(marker_ns=T,cutoff_ns=T-50*M,observed_through_ns=T-50*M,source_counts=[366,366])
        with self.assertRaisesRegex(ValueError,"Window counts"):
            audit.recount(tx,self.obs,self.result)

    def test_tampered_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            self.ref["reported_manifest_sha256"]=seal(root)
            (root/"du.log").write_text("unexpected")
            with self.assertRaisesRegex(ValueError,"Archive changed"):
                audit.sealed(root,self.ref)

    def test_raw_to_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            # A compact synthetic trace has traffic only at the relevant edges and windows.
            tx = [0,4000*M,4100*M]
            tx = [0]+[left+i*200000 for left in tx[1:] for i in range(365)]
            tx += [T+(i-5)*50*M+j*200000 for i in range(5) for j in range(183)]
            tx += [T+i*100*M+j*200000 for i in range(50) for j in range(361)]+[T+5*audit.NS]
            rx = [0,4001*M,4101*M,T-199*M,T-99*M,T]
            for name,times in (("source",tx),("ue",rx)):
                (root/(name+".pcap")).write_bytes(HEADER+b"".join(map(record,times)))
                (root/(name+".log")).write_text("0 packets dropped by kernel\n")
                (root/(name+".tsv")).write_text("frame.time_epoch\tudp.srcport\tudp.dstport\tudp.length\n"+
                    "".join(f"{t//audit.NS}.{t%audit.NS:09d}\t5210\t5300\t1208\n" for t in times))
            slots = [(left+i*M,48) for left in (4000*M,4100*M,T-200*M,T-100*M) for i in range(90)]
            with (root/"du.log").open("w") as f:
                for idx,(tick,_) in enumerate(slots):
                    stamp=datetime.fromtimestamp(tick/audit.NS,timezone.utc).isoformat()
                    print(stamp,f"[ {idx}.0] Slot decisions pci=1 DL: ue=0 c-rnti=0x4601 rb=[0..48) newtx=true",file=f)
            self.obs.update(marker_ns=T,cutoff_ns=T-50*M,observed_through_ns=T-50*M,
                            finished_ns=T-40*M,observation_offset_ms=9,work_ms=1,margin_ms=40,
                            source_counts=[366,366])
            result = audit.r.score(slots,tx,rx,self.obs)
            self.ref["result"] = audit.relative(result)
            self.ref["reconstructed_file_sha256"]={}
            for name,data in dict(observer=self.obs,result=result,binding=self.ref["binding"],
                                  probe=self.ref["probe"],exit=[0,0]).items():
                path=root/(name+".json")
                path.write_text(json.dumps(data))
                self.ref["reconstructed_file_sha256"][path.name]=audit.digest(path)
            (root/"environment.txt").write_text(self.ref["commit"]+"\n"+self.ref["utc"]+"\nPython 3.12.3\n")
            (root/"exit-code.txt").write_text("0\n")
            self.ref["reported_manifest_sha256"]=seal(root)
            audit.public(self.ref)
            out=audit.audit(root,self.ref)
            self.assertEqual(out["source_50ms_from_minus250"],[183]*5)
            self.assertEqual(out["reserve_100ms"],[361]*50)
            self.assertEqual(out["minimum_reserve_mbps"],34.656)


def seal(root):
    body="".join(f"{audit.digest(p)}  ./{p.name}\n" for p in sorted(root.iterdir()))
    path=root/"rehearsal.sha256"
    path.write_text(body)
    return audit.digest(path)


if __name__=="__main__":
    unittest.main()
