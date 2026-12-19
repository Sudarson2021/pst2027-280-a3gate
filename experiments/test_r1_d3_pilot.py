"""Test only synthetic rows and process doubles. Never start a lab process."""
import io
import struct
import unittest
import sys
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import r1_d3_measure as m
import r1_d3_pilot as pilot


def fixture():
    def row(frame, forward, info):
        ep = ["10.0.2.10","36421","10.0.2.1","54321","tag1"] if forward else [
              "10.0.2.1","54321","10.0.2.10","36421","tag2"]
        return dict(zip(m.FIELDS,[str(frame),str(frame),*ep,"3","1","0",info]))
    return [row(5,True,"RICcontrolRequest"),row(6,False,"SACK, RICcontrolAcknowledge")], [
        row(1,False,"E2setupRequest"),row(2,True,"E2setupResponse")]


def match(rows, setup):
    return m.join(rows, setup, 4*10**9, 7*10**9)


class PilotTests(unittest.TestCase):
    def test_join_and_tags(self):
        rows, setup = fixture()
        self.assertEqual(match(rows,setup)["frames"],[5,6])
        rows[1]["sctp.verification_tag"]="other"
        with self.assertRaises(ValueError):
            match(rows,setup)

    def test_ids_function_and_failure(self):
        for key, value in (("e2ap.RANfunctionID","2"),("e2ap.ricInstanceID","2"),
                           ("e2ap.ricRequestorID","2"),("_ws.col.Info","RICcontrolFailure"),
                           ("frame.time_epoch","4")):
            rows,setup = fixture()
            rows[1][key]=value
            with self.assertRaises(ValueError):
                match(rows,setup)

    def test_ambiguous_and_missing(self):
        rows,setup = fixture()
        for records in ([],rows[:1],rows*2):
            with self.assertRaises(ValueError):
                match(records,setup)

    def test_decode_header_case(self):
        records, setup = fixture()
        for header in ("_ws.col.info","_ws.col.Info"):
            def fake(args,stdout,**kw):
                stdout.write(("\t".join(m.FIELDS[:-1]+[header])+"\n").encode())
                for row in records:
                    stdout.write(("\t".join(row[k] for k in m.FIELDS)+"\n").encode())
            with tempfile.TemporaryDirectory() as d, patch.object(m.subprocess,"run",fake):
                rows = m.decode(Path("synthetic"),Path(d)/"out.tsv")
                self.assertEqual(match(m.controls(rows),setup)["frames"],[5,6])

    def test_capture_snapshot(self):
        for order in "<>":
            header = struct.pack(order+"I",0xa1b2c3d4)+bytes(20)
            record = struct.pack(order+"IIII",1,2,3,3)+b"xyz"
            self.assertEqual(m.complete(header+record+record[:-1]),header+record)
        with self.assertRaises(ValueError):
            m.complete(b"invalid")

    def test_observation_quality(self):
        b = [50,10,30,1]
        self.assertEqual(m.classify([b,b]),"LOW_BAND")
        self.assertEqual(m.classify([[55,47,31,1],[51,49,32,5]]),"REFERENCE_BAND")
        self.assertEqual(m.classify([b,[51,48,32,5]]),"OTHER_BAND")
        for poor in ([49,10,31,1],[50,10,29,1],[60,48,33,0]):
            self.assertEqual(m.classify([poor,b]),"UNKNOWN")

    def test_interrupted_sequence(self):
        for pending, stopping, competing, sent, should_restore in (
                (False,False,False,False,False),(True,False,False,False,True),
                (True,True,False,False,False),(True,False,True,False,False),
                (True,False,False,True,False)):
            p = pilot.Pilot(None,None)
            p.pending,p.stopping,p.competing,p.restore_attempted=pending,stopping,competing,sent
            p.prepare=Mock(side_effect=ValueError("fixture"))
            p.restart=Mock()
            p.send=Mock()
            with self.assertRaises(ValueError), redirect_stdout(io.StringIO()):
                p.run()
            p.restart.assert_not_called()
            if should_restore:
                p.send.assert_called_once_with("restore")
            else:
                p.send.assert_not_called()

    def test_guard_precedes_writer(self):
        p = pilot.Pilot(None,None)
        p.guard = Mock(side_effect=ValueError("released"))
        with self.assertRaises(ValueError):
            p.send("cap")
        self.assertFalse(p.pending)


if __name__=="__main__":
    unittest.main()
