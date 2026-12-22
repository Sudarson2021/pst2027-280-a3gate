"""Synthetic writer logs and checksum chains. No lab services."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_writer_values as audit


def seal(folder, name, files):
    data = "".join(f"{sha256((folder/item).read_bytes()).hexdigest()}  {item}\n"
                   for item in files).encode()
    (folder/name).write_bytes(data)
    return sha256(data).hexdigest()


class Writer(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.focus = audit.receipt()
        _, self.groups = audit.wp.public(audit.wp.read("wp2_paired_20261222.json"))
        self.lines = [f"2026-12-01T00:00:{i:02d}.000031+00:00 attempt={i} maximum_pct={q}\n"
                      for i, q, *_ in self.groups["run1"]]
        self.logged = audit.parse("".join(self.lines).encode())
        self.bounds = [(t+500000,t+1000000) for t, _ in self.logged]

    def compare(self):
        return audit.compare(self.groups["run1"], self.focus["run1"], self.logged, self.bounds)

    def test_full_schedule(self):
        result = self.compare()
        self.assertEqual((result["value_matches"], result["logged_100_at_these"]), (50,10))
        self.assertEqual(result["request_minus_writer_ns_min_max"], [500000,500000])

    def test_input_not_normalised(self):
        self.logged[33] = self.logged[33][0], 101
        result = self.compare()
        self.assertEqual(result["value_exceptions"], [34])
        self.assertEqual(result["logged_101_at_these"], 1)

    def test_swap_preserves_totals(self):
        a, b = self.logged[:2]
        self.logged[:2] = [(a[0],b[1]), (b[0],a[1])]
        self.assertEqual(self.compare()["value_exceptions"], [1,2])

    def test_clock_order_and_equality(self):
        self.logged[0] = self.bounds[0][0], 20
        self.logged[1] = self.bounds[0][1], 35
        self.logged[2] = self.bounds[2][0]+1, 100
        self.assertEqual(self.compare()["timing_exceptions"], [2,3])
        self.assertEqual(self.compare()["request_minus_writer_ns_min_max"][0], -1)

    def test_incomplete_or_ambiguous(self):
        for lines in [self.lines[:-1], self.lines[::-1], self.lines+self.lines[:1],
                      self.lines+["attempt=recovery maximum_pct=100\n"],
                      [self.lines[0].replace("+00:00","")]+self.lines[1:]]:
            with self.assertRaises(ValueError):
                audit.parse("".join(lines).encode())

    def test_wrong_restoration(self):
        self.focus["run1"][0] = 2
        with self.assertRaisesRegex(ValueError, "Restoration"):
            self.compare()

    def test_ack_order(self):
        self.bounds[0] = self.bounds[0][::-1]
        with self.assertRaisesRegex(ValueError, "Transaction"):
            self.compare()

    def test_pilot(self):
        doc = audit.wp.read("r1_d3_pilot_20261219.json")
        events = dict(doc["observations"], final_capture_checked=True)
        for name, q in [("cap",20), ("restore",100)]:
            times = doc["timeline_ns"]
            events[name+"_span"] = [times["send_"+name], times["finished_"+name]]
            stamp = datetime.fromtimestamp(events[name]["request_ns"]/1e9 - 0.01, timezone.utc)
            (self.root/(name+".log")).write_text(f"info\n{stamp.isoformat()} maximum_pct {q}\n")
        (self.root/"events.json").write_text(json.dumps(events))
        doc["pilot_manifest_sha256"] = seal(self.root, "pilot.sha256", ["events.json","cap.log","restore.log"])
        vals = audit.pilot(self.root, doc)
        result = audit.compare(self.groups["pilot"], [2], *vals)
        self.assertEqual(result["value_matches"], 2)
        self.assertEqual(result["timing_exceptions"], [])
        (self.root/"restore.log").write_text("replaced")
        with self.assertRaisesRegex(ValueError, "digest"):
            audit.pilot(self.root, doc)

    def test_holdout_and_log_replacement(self):
        root = self.root
        cap = root/"capture"
        cap.mkdir()
        (root/"writer.py").write_bytes(b"synthetic")
        (root/"collect.sh").write_bytes(b"synthetic")
        digest = sha256(b"synthetic").hexdigest()
        (cap/"xapp.log").write_text("".join(self.lines))
        (root/"schedule.csv").write_text("attempt_id,maximum_pct\n" +
            "".join(f"{i},{q}\n" for i, q, *_ in self.groups["run1"]))
        (cap/"results.csv").write_text("attempt_id,maximum_pct,transport,request_ns,ack_ns\n" +
            "".join(f"{i},{q},ACK,{t},{a}\n" for (i,q,*_), (t,a) in zip(self.groups["run1"], self.bounds)))
        freeze = seal(root, "freeze.sha256", ["schedule.csv","writer.py","collect.sh"])
        seal(cap, "capture.sha256", ["xapp.log"])
        rev = seal(root, "review.sha256", ["freeze.sha256","capture/capture.sha256","capture/results.csv"])
        args = root, {"manifest_sha256":dict(freeze=freeze,review=rev)}, digest, self.groups["run1"]
        with patch.object(audit, "WRITER", digest):
            self.assertEqual(audit.holdout(*args), (self.logged,self.bounds))
            (cap/"xapp.log").write_text("replaced")
            with self.assertRaisesRegex(ValueError, "digest"):
                audit.holdout(*args)

    def test_receipt_replacement(self):
        (self.root/"january.sha256").write_text("changed")
        with self.assertRaisesRegex(ValueError, "digest"):
            audit.receipt(self.root)


if __name__ == "__main__":
    unittest.main()
