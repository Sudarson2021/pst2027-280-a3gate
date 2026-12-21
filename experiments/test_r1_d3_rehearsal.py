"""Synthetic packet, timing and preflight tests. No radio or network access."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_rehearsal as r
import collect_r1_d3_rehearsal as runner

M, T = r.MS, r.OFFSET
HEADER = struct.pack("<IHHIIII", 0xa1b2c3d4, 2, 4, 0, 0, 96, 101)


def record(tick, dest=5300):
    data = bytearray(96)
    data[0], data[9] = 0x45, 17
    struct.pack_into("!HHH", data, 20, 5210, dest, 1208)
    sec, ns = divmod(tick, r.SECOND)
    return struct.pack("<IIII",sec,ns//1000,96,1228)+data


class Rehearsal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slots = [(i*M,48) for i in range(41000)]
        cls.tx = list(range(0,41*r.SECOND,250000))

    def setUp(self):
        self.live = dict(marker_ns=T,cutoff_ns=T-50*M,observed_through_ns=T-49*M,
                         cutoff_covered=True,source_counts=[400,400],finished_ns=T-40*M,
                         provisional="PASS")

    def score(self, **changes):
        data = dict(slots=self.slots, tx=self.tx, rx=self.tx, live=self.live)
        return r.score(**{**data, **changes})

    def test_archive(self):
        self.assertEqual(r.archive()["guard_pass_then_unknown"],1)

    def test_control(self):
        result = self.score()
        self.assertEqual(result["outcome"], "REHEARSAL_MATCH")
        self.assertEqual(result["reserve_100ms_bins"], 50)

    def test_late_processing(self):
        self.live["finished_ns"] = T
        self.assertFalse(self.score()["checks"]["timely"])

    def test_cutoff_marker_is_fixed(self):
        self.live["marker_ns"] += 1
        with self.assertRaisesRegex(ValueError,"marker"):
            self.score()

    def test_observation_disagrees(self):
        self.live["source_counts"][0] -= 1
        self.assertEqual(self.score()["outcome"],"INCONCLUSIVE")

    def test_reserve_has_hole_despite_later_packet(self):
        tx = [x for x in self.tx if not T+200*M <= x < T+300*M]
        result = self.score(tx=tx)
        self.assertTrue(result["checks"]["reserve_span"])
        self.assertFalse(result["checks"]["reserve_demand"])

    def test_reserve_short_by_one_packet(self):
        result = self.score(tx=self.tx[:160000])
        self.assertTrue(result["checks"]["reserve_demand"])
        self.assertFalse(result["checks"]["reserve_span"])

    def test_last_50ms_lost(self):
        tx = [x for x in self.tx if not T-50*M <= x < T]
        result = self.score(tx=tx)
        self.assertTrue(result["checks"]["early_demand"])
        self.assertEqual(result["final"]["band"],"UNKNOWN")

    def test_missing_grants_or_delivery(self):
        for data in (dict(slots=self.slots[:34940]),dict(rx=self.tx[:139500])):
            self.assertEqual(self.score(**data)["outcome"], "INCONCLUSIVE")

    def test_complete_records_only(self):
        data = HEADER+record(0)+record(M)
        t = r.Tail()
        for x in data[:-1]:
            t.feed(bytes([x]))
        self.assertEqual(t.times,[0])
        t.feed(data[-1:])
        self.assertEqual(t.times,[0,M])

    def test_flow_and_clock(self):
        for extra in (record(0), record(2*M, dest=5301)):
            with self.assertRaises(ValueError):
                r.Tail().feed(HEADER+record(M)+extra)

    def test_observer_excludes_packet_at_cutoff(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"mock.pcap"
            p.write_bytes(HEADER+record(0)+record(T-250*M)*313+record(T-150*M)*313+record(T-50*M))
            with patch.object(r.time,"time_ns",side_effect=[T-45*M,T-44*M]):
                observed = r.watch(p)
        self.assertEqual(observed["source_counts"],[313,313])
        self.assertEqual(observed["provisional"],"PASS")
        self.assertEqual(observed["margin_ms"],44)

    def test_no_packet_at_or_after_cutoff(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"mock.pcap"
            p.write_bytes(HEADER+record(0)+record(T-250*M)*313+record(T-150*M)*313)
            with patch.object(r.time,"time_ns",return_value=T):
                self.assertEqual(r.watch(p)["provisional"],"BLOCK")

    def test_partial_capture_waits_for_writer(self):
        worker = Mock()
        worker.poll.return_value = None
        def fail(out, session, started):
            started.append(worker)
            raise ValueError("listener unavailable")
        with patch.object(runner,"measure",side_effect=fail), patch("builtins.print"):
            with self.assertRaisesRegex(ValueError, "listener unavailable"):
                runner.collect(None, None)
        worker.wait.assert_called_once_with(timeout=65)

    def test_released_ue_stops_at_probe(self):
        pair = [("10","22")]
        with tempfile.TemporaryDirectory() as d, patch.object(runner.attachment,"RECOVERED",Path(d)), \
                patch.object(runner.attachment,"verify_lab",return_value=(runner.attachment.public(),[],"2")), \
                patch.object(runner.ue,"identities",return_value=pair), \
                patch.object(runner.lab,"verify_files"), patch.object(runner.lab,"Pilot") as session, \
                patch.object(runner.lab.m.e2,"inspect_setup"), patch.object(runner.ue,"run",return_value="2"), \
                patch.object(runner.ue,"probe",return_value={"outcome":"RELEASE_WITHOUT_DELIVERY"}), \
                patch.object(runner.lab,"launch") as launch, patch("builtins.print"):
            session.return_value.pair = pair
            (Path(d)/"events.json").write_text('{"new_pair":[["10","22"]]}')
            with self.assertRaisesRegex(ValueError,"Delivery not confirmed"):
                runner.preflight(Path(d))
            launch.assert_not_called()

    def test_session_mismatch_stops_before_load(self):
        with tempfile.TemporaryDirectory() as d, patch.object(runner.attachment,"RECOVERED",Path(d)), \
                patch.object(runner.attachment,"verify_lab",return_value=(runner.attachment.public(),[],"2")), \
                patch.object(runner.ue,"identities",return_value=[("10","22")]), \
                patch.object(runner.lab,"verify_files") as verify:
            (Path(d)/"events.json").write_text('{"new_pair":[["10","21"]]}')
            with self.assertRaisesRegex(ValueError,"Session changed"):
                runner.preflight(Path(d))
            verify.assert_not_called()


if __name__ == "__main__":
    unittest.main()
