import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_prepack as d


def leaf(k, v):
    return {"ranParameter-ID":k, "ranParameter-valueType":("ranP-Choice-ElementFalse",
            {"ranParameter-value":("valueInt", v)})}


def message(values):
    return [leaf(k,v) for k,v in zip((11,12,13), values)]


class Prepack(unittest.TestCase):
    def test_unknown_code_rejected(self):
        with self.assertRaisesRegex(ValueError,"Unrecognised"):
            d.isolate(b"raise AssertionError()")

    def test_fields_by_id(self):
        tree = {"items":list(reversed(message([2,35,1])))}
        self.assertEqual(d.ratios(tree), [2,35,1])

    def test_reject_bad_fields(self):
        normal = message([0,20,0])
        for tree in [normal[1:],normal+normal, message([0,True,0]),message([0,20.0,0])]:
            with self.assertRaises(ValueError):
                d.ratios(tree)

    def test_grid_integrity(self):
        rows = json.loads((d.ROOT/"evidence/r1_d4_local_20261220.json").read_text())["rows"]
        for modified in [rows[1:],rows+[rows[0]]]:
            with self.assertRaises(ValueError):
                d.compare(None,modified)

    def test_detect_wrong_maximum(self):
        rows = json.loads((d.ROOT/"evidence/r1_d4_local_20261220.json").read_text())["rows"]
        def incorrect(stub,node,ue,low,high,dedicated):
            stub.e2sm_rc_compiler.pack_ric_control_header_f1(style_type=2,control_action_id=6)
            return message([low, high, dedicated])
        with self.assertRaisesRegex(ValueError, "at -1"):
            d.compare(incorrect,rows)

    def test_early_return(self):
        self.assertIsNone(d.probe(lambda *args:None,20,19,0))

    def test_header_required(self):
        with self.assertRaisesRegex(ValueError,"header"):
            d.probe(lambda *args:message([0,100,0]),0,100,0)

    def test_reference(self):
        r=json.loads((d.ROOT/"evidence/r1_d4_prepack_20261220.json").read_text())
        self.assertEqual(r["integers"],103)
        self.assertEqual(r["comparison"], {"RESERVED_unchanged":5,"POLICY_unchanged":96,
                                          "SCHEMA_changed":1,"POLICY_changed":1})
        self.assertEqual(r["selected"][0],[-1,"SCHEMA",0])
        self.assertEqual(r["selected"][-1],[101,"POLICY",100])
        self.assertEqual([c["message_ratios"] for c in r["ordering_controls"]],[None,[20,20,0]])


if __name__=="__main__":
    unittest.main()
