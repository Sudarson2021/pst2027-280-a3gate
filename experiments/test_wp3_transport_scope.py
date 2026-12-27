"""Invented SCTP metadata and public receipts only. No Docker, radio or capture input."""
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import wp3_transport_scope as t
from test_r1_control_fields import frame


def packet(link,ack=False,tag=4,options=False):
    raw = bytearray(frame(link,b"test"))
    off = {1:14,113:16,276:20}[link]
    a,b = bytes([192,0,2,3]),bytes([192,0,2,4])
    src,dst = ((b,5001),(a,5000)) if ack else ((a,5000),(b,5001))
    raw[off+12:off+20] = src[0]+dst[0]
    struct.pack_into("!HHI",raw,off+20,src[1],dst[1],tag)
    if options:
        raw[off]=0x46
        raw[off+20:off+20] = bytes(4)
        struct.pack_into("!H",raw,off+2,len(raw)-off)
    return bytes(raw)


class Transport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = t.receipt()

    def test_receipt_and_replacement(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name,data in t.reconstruct(json.loads(t.META.read_bytes())).items():
                (root/name).write_bytes(data)
            self.assertEqual(t.receipt(root),self.rows)
            (root/"roles.json").write_bytes(b"{}")
            with self.assertRaises(ValueError):
                t.receipt(root)

    def test_cannot_promote_authority(self):
        doc = json.loads(t.META.read_bytes())
        doc["service_sample"]["exclusive_writer"]="VERIFIED"
        with self.assertRaises(ValueError):
            t.reconstruct(doc)

    def test_links_and_options(self):
        for link in (1,113,276):
            ctx = t.context(packet(link,options=True),packet(link,True,22),link)
            self.assertEqual(ctx[2:],(4,22))
            self.assertEqual([x[1] for x in ctx[:2]],[5000,5001])

    def test_reversal(self):
        with self.assertRaisesRegex(ValueError,"reverse"):
            t.context(packet(1),packet(1),1)

    def test_truncated_or_ambiguous(self):
        for x in (packet(1)[:-1],packet(1,tag=0),frame(1,b'test',double=True)):
            with self.assertRaises(ValueError):
                t.transport(x,1)

    def test_no_filename_or_position_in_group(self):
        contexts = [t.context(packet(1),packet(1,True),1)]*102
        g = t.results(self.rows,contexts)["grouping"]
        for key in ("endpoints","request_direction","ack_direction","both_directions"):
            self.assertEqual(g[key]["with_ids"],g["ids_only"])
            self.assertEqual(g[key]["with_ids_and_bytes"],g["ids_and_bytes"])

    def test_only_reverse_tag_changes(self):
        ctx = [("a","b",6,x) for x in [1]*50+[2]*50+[3,4]]
        result = t.results(self.rows,ctx)["grouping"]
        self.assertEqual(result["request_direction"]["with_ids"]["distinct"],50)
        self.assertEqual(result["ack_direction"]["with_ids"]["distinct"],102)
        self.assertEqual(result["both_directions"]["spans"],[[1,50],[2,50],[3,1],[4,1]])

    def test_reused_tuple_and_redaction(self):
        ctx = [("private1","private2",k,2) for k in [1]*50+[2]*50+[1,1]]
        g = t.results(self.rows,ctx)["grouping"]
        self.assertEqual(g["both_directions"]["spans"],[[1,50],[2,50],[1,2]])
        self.assertEqual(g["both_directions"]["with_ids"]["requests_in_repeated_groups"],3)
        self.assertNotIn("private",json.dumps(g))

    def test_missing_data(self):
        with self.assertRaises(ValueError):
            t.results(self.rows,[(1,2,3,4)]*101)

    def test_callback_and_scheduled_order(self):
        groups = t.fields.prior(t.frames.read("control_frames_20261221"))
        def simulate(base, visit):
            for group,rows in groups.items():
                path=base/(group+".pcap")
                path.write_bytes(struct.pack("<IHHIIII",0xa1b2c3d4,2,4,0,0,262144,1))
                pairs, data = [], {}
                for i,q,_ in rows:
                    req,ack=2*i-1,2*i
                    data[req],data[ack]=packet(1),packet(1,True)
                    pairs.append(([req,ack],[req,ack],q))
                visit(group,path,pairs[::-1] if reverse else pairs,data)
            return groups
        with TemporaryDirectory() as tmp, patch.object(t.frames,"audit",simulate):
            reverse=False
            self.assertEqual(t.replay(Path(tmp),self.rows)["grouping"]["endpoints"]["context_count"],1)
            reverse=True
            with self.assertRaisesRegex(ValueError,"Order"):
                t.replay(Path(tmp),self.rows)


if __name__ == "__main__":
    unittest.main()
