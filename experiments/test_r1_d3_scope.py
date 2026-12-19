import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_scope as scope


def setup(t, port, tag):
    return [{"ip.src":a, "sctp.srcport":p, "ip.dst":b, "sctp.dstport":q,
             "sctp.verification_tag":tag+str(i), "frame.time_epoch":str(t+i)}
            for i,(a,p,b,q) in enumerate([("10.0.2.1",port,"10.0.2.10","36421"),
                                          ("10.0.2.10","36421","10.0.2.1",port)])]


class Scope(unittest.TestCase):
    def test_reuse_never_proves_continuity(self):
        for port,tag in (("10","a"), ("10","b"), ("20","a"), ("20","b")):
            r = scope.compare_setup(setup(10,"10","a"),setup(30,port,tag))
            self.assertEqual(r,dict(endpoint_changed=port!="10",tag_changed=tag!="a",
                                    ue_scope_continuity="UNESTABLISHED"))

    def test_wrong_order(self):
        with self.assertRaises(ValueError):
            scope.compare_setup(setup(20,"10","a"),setup(15,"20","b"))

    def test_wrong_peer(self):
        pair = setup(30,"20","b")
        pair[1]["sctp.dstport"]="21"
        with self.assertRaises(ValueError):
            scope.compare_setup(setup(10,"10","a"),pair)

    def test_mapping_needs_both(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"log"
            path.write_text("du=0 ue=0 cu_ue=0 du_ue=0: UEContextSetupResponse\n")
            self.assertFalse(scope.mapping(path))
            with path.open("a") as f:
                f.write("Slot decisions pci=1 t=1us DL: ue=0 c-rnti=0x4601 newtx=true\n")
            self.assertTrue(scope.mapping(path))

    def test_reference(self):
        reference = json.loads((scope.HERE.parent/"evidence/r1_loaded_20261219.json").read_text())
        self.assertEqual(scope.r1_loaded.score([(80,48),(91,48)],[35.136,34.944],[22.56,25.344]),
                         reference["report"])

    def test_manifest_replacement(self):
        with tempfile.TemporaryDirectory() as root:
            d = Path(root)
            (d/"file").write_text("sample")
            (d/"manifest").write_text(scope.digest(d/"file")+"  file\n")
            pin = scope.digest(d/"manifest")
            scope.manifest(d,"manifest",pin)
            (d/"manifest").write_text("")
            with self.assertRaises(ValueError):
                scope.manifest(d,"manifest",pin)


if __name__ == "__main__":
    unittest.main()
