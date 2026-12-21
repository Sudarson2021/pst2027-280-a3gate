"""Offline tests with invented bytes and archived public metadata."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import json

sys.path.insert(0,str(Path(__file__).resolve().parent))
import r1_control_frames as frames
import r1_d3_archive_record as record
from test_r1_d3_pilot import fixture


def digest(data):
    return sha256(data).hexdigest()


class Archive(unittest.TestCase):
    def setUp(self):
        self.doc=record.read("d3_archive_20261221")

    def test_average(self):
        self.assertEqual(record.verify(self.doc),(18226,34.99392))

    def test_lost_tail(self):
        self.doc["summary"]["source_50ms_from_minus250"][-1]-=1
        with self.assertRaisesRegex(ValueError,"Final"):
            record.verify(self.doc)

    def test_changed_reserve_order_same_totals(self):
        s=self.doc["summary"]["reserve_100ms"]
        s[0],s[1]=s[1],s[0]
        with self.assertRaisesRegex(ValueError,"Transcript"):
            record.verify(self.doc)

    def test_wrong_manifest(self):
        self.doc["reported_manifest_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"manifest"):
            record.verify(self.doc)


class Frames(unittest.TestCase):
    def setUp(self):
        self.header=b"header-1"
        self.msg=bytes(range(79))
        self.refs=digest(self.header),{digest(self.msg):20}
        self.req=b"stub"+self.header+b"other"+self.msg+b"end"
        self.path=Path(self.enterContext(tempfile.TemporaryDirectory()))/"sample.pcap"

    def capture(self, order="<", full=True):
        with self.path.open("wb") as f:
            f.write(struct.pack(order+"IHHIIII",0xa1b2c3d4,2,4,0,0,262144,1))
            for sec,data in enumerate([b"other",self.req,b"ack"],1):
                f.write(struct.pack(order+"IIII",sec,1,len(data),len(data)+int(not full))+data)

    def run_pairs(self, count=1):
        return frames.compare(self.path,[([2,3],[2000001000,3000001000],20)]*count,self.refs)

    def test_public_grid(self):
        self.assertEqual(len(frames.references()[1]),101)

    def test_frame_number_and_endianness(self):
        for order in ("<",">"):
            self.capture(order)
            self.assertEqual(self.run_pairs(),[[1,20,"BOTH_MATCH"]])

    def test_wrong_time(self):
        self.capture()
        with self.assertRaisesRegex(ValueError,"time"):
            frames.selected(self.path,{2:2000001001})

    def test_duplicate_frame(self):
        self.capture()
        with self.assertRaisesRegex(ValueError,"Reused"):
            self.run_pairs(2)

    def test_truncation(self):
        self.capture(full=False)
        with self.assertRaisesRegex(ValueError,"Truncation"):
            self.run_pairs()

    def test_other_target(self):
        self.assertEqual(frames.classify(self.req,b"ack",35,self.refs),"OTHER_REFERENCE")

    def test_controls(self):
        for req,ack,reason in [(self.req,self.msg,"REVIEW_ACK_HIT"),
                               (self.req+self.msg,b"","AMBIGUOUS"),
                               (self.msg+self.header,b"","HEADER_OR_ORDER_UNRESOLVED"),
                               (self.req[:-5],b"","NO_MESSAGE_MATCH")]:
            self.assertEqual(frames.classify(req,ack,20,self.refs),reason)

    def test_three_groups_with_synthetic_captures(self):
        # Exercise the complete file layout, reference paths and pcap joins.
        # External decodes and earlier private evidence checks use stand-ins.
        root=self.path.parent
        second=json.loads((frames.wp.EVIDENCE/"wp2_replication_20261218.json").read_bytes())
        def write(path, manifest, ticks):
            data=bytearray(struct.pack("<IHHIIII",0xa1b2c3d4,2,4,0,0,262144,1))
            for i in range(1,max(ticks)+1):
                ns,blob=ticks.get(i,(0,b"other"))
                data+=struct.pack("<IIII",ns//10**9,ns%10**9//1000,len(blob),len(blob))+blob
            path.mkdir(parents=True)
            (path/"e2.pcap").write_bytes(data)
            (path/manifest).write_text(digest(data)+"  e2.pcap\n")
        ticks={}
        rows=[]
        results=[]
        for i,q in enumerate(second["targets_pct_in_order"],1):
            pair=fixture()[0]
            for j,row in enumerate(pair):
                index=2*i-1+j
                row["frame.number"]=row["frame.time_epoch"]=str(index)
                row["e2ap.ricRequestorID"]=str(i)
                ticks[index]=(index*10**9,b"ack" if j else self.req)
            rows.extend(pair)
            results.append(dict(attempt_id=i,maximum_pct=q,request_frame=2*i-1,response_frame=2*i,
                                request_ns=(2*i-1)*10**9,ack_ns=2*i*10**9))
        for name,_,_ in frames.RUNS:
            write(root/name/"capture","capture.sha256",ticks)
        events=dict(frames.read("d3_pilot_20261219")["observations"],final_capture_checked=True)
        ticks={}
        for tag in ("cap","restore"):
            req,ack=events[tag]["frames"]
            ticks[req]=(events[tag]["request_ns"],self.req)
            ticks[ack]=(events[tag]["ack_ns"],b"ack")
        run=root/"r1-d3-live-uC9ZvD"
        write(run,"pilot.sha256",ticks)
        (run/"events.json").write_text(json.dumps(events))
        for module,attr,ret in [(frames,"references",self.refs),(frames.wp,"check_manifests",None),
                (frames,"archive",{"writer":"WP2_DIRECT"}),(frames.wp,"rows",results),
                (frames.wp,"compare",None),(frames.m,"decode",rows),(frames,"manifest",None),
                (frames.pilot,"controls",None)]:
            self.enterContext(patch.object(module,attr,return_value=ret))
        groups=frames.audit(root)
        self.assertEqual({k:len(v) for k,v in groups.items()},{"run1":50,"run2":50,"pilot":2})
        self.assertEqual(groups["pilot"],[[1,20,"BOTH_MATCH"],[2,100,"OTHER_REFERENCE"]])
        (run/"e2.pcap").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"Unbound pilot"):
            frames.audit(root)

    def test_join_and_swapped_results(self):
        rows=[]
        results=[]
        for i in range(1,51):
            pair=fixture()[0]
            for j,row in enumerate(pair):
                index=2*i+j
                row["frame.number"]=row["frame.time_epoch"]=str(index)
                row["e2ap.ricRequestorID"]=str(i)
            rows.extend(pair)
            results.append(dict(attempt_id=i,maximum_pct=20,request_frame=2*i,response_frame=2*i+1,
                                request_ns=2*i*10**9,ack_ns=(2*i+1)*10**9))
        self.assertEqual(len(frames.wp_pairs(rows,results)),50)
        results[2]["request_frame"]=results[1]["request_frame"]
        with self.assertRaisesRegex(ValueError,"Frozen join"):
            frames.wp_pairs(rows,results)


if __name__=="__main__":
    unittest.main()
