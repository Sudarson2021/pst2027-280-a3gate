import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_delivery as d

M = d.MS


def sample(prefix=b"A", order="<", length=1208):
    data = bytearray(96)
    data[0], data[9] = 0x45, 17
    struct.pack_into("!HHH", data, 20, 5210, 44444, length)
    data[28:60] = prefix*32
    return (struct.pack(order+"IHHIIII", 0xa1b2c3d4, 2, 4, 0, 0, 96, 101) +
            struct.pack(order+"IIII", 3, 50, 96, 1228) + data)


class Delivery(unittest.TestCase):
    def test_prefix_and_byte_order(self):
        a, b = [list(d.packets(io.BytesIO(sample(order=o)))) for o in ("<", ">")]
        self.assertEqual(a,b)
        self.assertEqual(a[0][0], 3000050000)
        self.assertEqual(a[0][1][-1], b"A"*32)
        self.assertEqual(list(d.packets(io.BytesIO(sample(length=10)))), [])

    def test_truncated(self):
        for raw in (sample()[:-1], sample()[:25], sample()[:10]):
            with self.assertRaises(ValueError):
                list(d.packets(io.BytesIO(raw)))

    def test_half_open_and_unique(self):
        a,b = d.compare([(0,1),(10*M,2),(20*M,3)], [(800*M,1),(900*M,2),(1000*M,3)],1000*M)
        self.assertEqual([a["received"], b["received"]], [1,1])
        self.assertEqual(a["capture_gap_min_median_max_ms"], [800,800,800])
        self.assertEqual(b["capture_gap_min_median_max_ms"], [890,890,890])

    def test_ambiguity_anywhere_in_flow(self):
        a,b = d.compare([(0,1),(1,1),(2,2)], [(800*M,1),(900*M,2),(2000*M,2)],1000*M)
        for row in (a,b):
            self.assertEqual(row["ambiguous"],1)
            self.assertIsNone(row["capture_gap_min_median_max_ms"])

    def test_missing_and_reversed(self):
        a,_ = d.compare([(900*M,1)], [(800*M,1),(801*M,2)],1000*M)
        self.assertEqual([a[k] for k in ("unique","absent","reversed_time")], [0,1,1])

    def test_reused_pid(self):
        c = d.epochs({"old_pair":[["5","10"],["6","15"]],"new_pair":[["5","20"],["6","15"]]})
        self.assertTrue(c["gnb_process_changed"])
        self.assertFalse(c["ue_process_changed"])

    def test_series_agreement(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p/"ue.pcap").write_bytes(sample())
            for stamp in ("3.000050000", "3.000050001"):
                (p/"ue.tsv").write_text("frame.time_epoch\tudp.srcport\tudp.dstport\tudp.length\n"+
                                        stamp+"\t5210\t44444\t1208\n")
                if stamp.endswith("0"):
                    self.assertEqual(len(d.read_stream(p,"ue")),1)
                else:
                    with self.assertRaises(ValueError):
                        d.read_stream(p,"ue")

    def test_public_numbers(self):
        ref = json.loads((d.HERE.parent/"evidence/r1_d3_timing_20261219.json").read_text())
        pilot = json.loads((d.HERE.parent/"evidence"/ref["pilot_summary"]).read_text())
        t = ref["timing"]
        self.assertAlmostEqual(t["first_source_after_marker_ms"]+t["source_span_ms"]-
                               t["baseline_marker_to_stop_ms"], t["last_source_relative_stop_ms"])
        self.assertAlmostEqual(t["baseline_marker_to_stop_ms"]-t["first_source_after_marker_ms"]-
                               30000, t["stop_minus_nominal_end_ms"])
        self.assertAlmostEqual(-t["last_source_relative_stop_ms"]-200,
                               ref["last_source_to_start_of_final_window_ms"])
        for i,row in enumerate(pilot["windows"]["last_before_stop"]["bins"]):
            self.assertAlmostEqual(row[3], t["ue_counts"][i]*0.096)
            self.assertAlmostEqual(row[2], t["source_counts"][i]*0.096)


if __name__ == "__main__":
    unittest.main()
