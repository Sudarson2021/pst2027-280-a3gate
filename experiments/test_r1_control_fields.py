"""Metadata and synthetic layout checks. Optional in-memory codec exercise."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import r1_control_fields as f


def fixture(request=True, requestor=1, header=b"header", message=b"message"):
    fields = [(29,"RICrequestID",dict(ricRequestorID=requestor,ricInstanceID=0)),
              (5,"RANfunctionID",3)]
    if request:
        fields.extend([(22,"RICcontrolHeader",header),(23,"RICcontrolMessage",message),
                       (21,"RICcontrolAckRequest","ack")])
    rows = [dict(id=i,criticality="reject",value=(name,data)) for i,name,data in fields]
    kind = "initiatingMessage" if request else "successfulOutcome"
    label = "RICcontrolRequest" if request else "RICcontrolAcknowledge"
    return kind,dict(procedureCode=4,criticality="reject",value=(label,dict(protocolIEs=rows)))


def frame(link, data, flags=3, double=False):
    off,proto = {1:(14,12),113:(16,14),276:(20,0)}[link]
    prefix = bytearray(off)
    prefix[proto:proto+2] = b"\x08\x00"
    chunk = struct.pack("!BBH",0,flags,16+len(data))+bytes(12)+data+bytes(-len(data)%4)
    body = bytes(12)+struct.pack("!BBH",3,0,16)+bytes(12)+chunk*(1+double)
    ip = bytearray(20)
    ip[0],ip[9] = 69,132
    ip[2:4] = (20+len(body)).to_bytes(2,"big")
    return bytes(prefix+ip+body)


class Fields(unittest.TestCase):
    def setUp(self):
        self.doc = f.frames.read("control_frames_20261221")

    def test_reference(self):
        g = f.prior(self.doc)
        self.assertEqual(g["run1"][33],[34,100,"BOTH_MATCH"])
        self.assertEqual(g["pilot"],[[1,20,"BOTH_MATCH"],[2,100,"BOTH_MATCH"]])

    def test_reallocated_totals(self):
        self.doc["counts_by_scheduled_pct"].update({"20":20,"35":21})
        with self.assertRaisesRegex(ValueError,"Quota counts"):
            f.prior(self.doc)

    def test_changed_verdict(self):
        self.doc["wp2_review"]["VERIFIED"] = 100
        with self.assertRaisesRegex(ValueError,"Review scope"):
            f.prior(self.doc)

    def test_report_change(self):
        self.doc["reconstructed_entries"]["report.json"] = "a"*64
        with self.assertRaisesRegex(ValueError,"report digest"):
            f.prior(self.doc)

    def test_manifest_and_changed_entry(self):
        d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        text = (self.doc["commit"]+"\n"+self.doc["utc"]+"\nPython 3.12.3\n"
                "TShark (Wireshark) 4.4.0.\nother synthetic environment lines\n")
        report = dict(columns=["position","scheduled_maximum_pct","comparison"],groups=f.prior(self.doc))
        files = dict(zip(["environment.txt","tests.txt","previous.txt","report.json","summary.txt"],
                         [text,"tests","previous",json.dumps(report,indent=2)+"\n","summary"]))
        manifest = b""
        for name,content in files.items():
            (d/name).write_text(content)
            sha = f.digest(content.encode())
            manifest += f"{sha}  {name}\n".encode()
            if name != "environment.txt":
                self.doc["reconstructed_entries"][name] = sha
        (d/"frames.sha256").write_bytes(manifest)
        self.doc["reported_manifest_sha256"] = f.digest(manifest)
        with patch.object(f,"PIN",f.digest(manifest)):
            f.prior(self.doc,d)
            (d/"summary.txt").write_text("changed")
            with self.assertRaisesRegex(ValueError,"Private entries"):
                f.prior(self.doc,d)

    def test_links_and_padding(self):
        for link in [1,113,276]:
            for size in [1,2,3,4,151]:
                data = bytes(range(size))
                self.assertEqual(f.payload(frame(link,data),link),data)

    def test_incomplete_or_ambiguous(self):
        for data in [frame(1,b"abc",1),frame(1,b"abc",double=True),frame(1,b"abc")[:-1]]:
            with self.assertRaises(ValueError):
                f.payload(data,1)

    def test_named_fields(self):
        self.assertEqual(f.ies(fixture(),True,1),(b"header",b"message"))
        self.assertIsNone(f.ies(fixture(False),False,1))

    def test_wrong_requestor(self):
        with self.assertRaisesRegex(ValueError,"identity"):
            f.ies(fixture(False),False,2)

    def test_wrong_type(self):
        with self.assertRaisesRegex(ValueError,"Control type"):
            f.ies(fixture(False),True,1)

    def test_repeated_ie(self):
        req = fixture()
        rows = req[1]["value"][1]["protocolIEs"]
        rows.append(rows[2])
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            f.ies(req,True,1)

    def test_mislabelled(self):
        req = fixture()
        rows = req[1]["value"][1]["protocolIEs"]
        rows[2]["id"],rows[3]["id"] = 23,22
        with self.assertRaisesRegex(ValueError,"labels"):
            f.ies(req,True,1)

    def test_extra_command_in_ack(self):
        ack = fixture(False)
        ack[1]["value"][1]["protocolIEs"].append(dict(id=22,value=("RICcontrolHeader",b"abc")))
        with self.assertRaisesRegex(ValueError,"in ACK"):
            f.ies(ack,False,1)


def offline_examples(lib):
    """Exercise both decoders on invented in-memory values. No transport."""
    from pycrate_asn1dir.E2AP import E2AP_PDU_Descriptions
    obj = E2AP_PDU_Descriptions.E2AP_PDU
    refs = f.frames.references()
    codec = f.schema(lib)
    with tempfile.TemporaryDirectory() as tmp:
        helper = f.rc.setup(lib,Path(tmp))
        for i,q in enumerate((20,35,50,75,100),1):
            header,message,_ = f.rc.exercise(*helper,[0,q,0])
            req = obj.to_aper(fixture(True,i,header,message))
            ack = obj.to_aper(fixture(False,i))
            for link in (1,113,276):
                pair = [f.payload(frame(link,value),link) for value in (req,ack)]
                f.check(f.decode_pair(codec,refs,*pair,i,q)==[0,q,0],"Synthetic decode")
        for args in [(req+b"x",ack,i,q),(req,ack,i,20),(req,ack,1,q)]:
            try:
                f.decode_pair(codec,refs,*args)
            except ValueError:
                continue
            raise RuntimeError("Negative example accepted")
        synthetic_schedule(Path(tmp), lib, helper, refs)


def synthetic_schedule(tmp,lib,helper,refs):
    """Use temporary invented records in place of private inputs and TShark joins."""
    from pycrate_asn1dir.E2AP import E2AP_PDU_Descriptions
    groups = f.prior(f.frames.read("control_frames_20261221"))
    wire = {q:f.rc.exercise(*helper,[0,q,0]) for q in [20,35,50,75,100]}
    def simulate(base,visit):
        result={}
        for group,rows in groups.items():
            path=base/(group+".pcap")
            link=1 if group=="pilot" else 276
            pairs=[]
            with path.open("wb") as stream:
                stream.write(struct.pack("<IHHIIII",0xa1b2c3d4,2,4,0,0,262144,link))
                for i,q,_ in rows:
                    rid=1 if group=="pilot" else i
                    h,m,_=wire[q]
                    pair=[2*i-1,2*i]
                    pairs.append((pair,[k*10**9 for k in pair],q))
                    for k,req in zip(pair,[True,False]):
                        value=E2AP_PDU_Descriptions.E2AP_PDU.to_aper(fixture(req,rid,h,m))
                        data=frame(link,value)
                        stream.write(struct.pack("<IIII",k,0,len(data),len(data))+data)
            result[group]=f.frames.compare(path,pairs,refs,visit,group)
        return result
    with patch.object(f.frames,"audit",simulate):
        results=f.audit(tmp,lib,groups)
        f.check([len(results[k]) for k in groups] == [50,50,2],"Synthetic group sizes")
        print("Synthetic pcap exercise passed for the full 50 + 50 + 2 schedule. No lab data.")
    print("Synthetic decoder checks passed for five quotas and three link formats, plus three negative controls.")


if __name__ == "__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--example":
        offline_examples(Path(sys.argv[2]))
    else:
        unittest.main()
