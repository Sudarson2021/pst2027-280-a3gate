"""D3 guard replay and virtual-marker scoring. No device operations."""
from bisect import bisect_left
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_guard as g
from r1_d3_delivery import packets
from r1_d3_measure import complete

MS, SECOND = g.MS, 1000*g.MS
OFFSET, RESERVE = 35*SECOND, 5*SECOND


def archive(folder=None):
    """Verify the published arithmetic and reconstructed receipt, optionally the laptop files."""
    m = g.read("d3_guard_laptop_20261221")
    r = m["result"]
    p = g.public_report()
    g.check(m["pilot_manifest_sha256"] == p["pilot_manifest_sha256"] and
            m["d4_message_manifest_sha256"] == g.read("d4_message_laptop_20261221")["reported_manifest_sha256"],
            "input manifests")
    s = r["overlapping_windows"]
    g.check(s["windows"] == (g.ns(p["cap_ack_to_stop_ms"])-g.LEAD)//g.BIN-1 and
            s["guard_pass"] == sum(s["guard_pass_then_"+k] for k in ("low", "other", "unknown")) and
            s["empty_source_both"] == r["empty_tail_bins"]-1 == s["empty_but_ue_and_low_peaks"] and
            r["empty_tail_bins"] == p["empty_tail_bins"], "overlap counts")
    names = ("environment.txt", "tests.txt", "guard.json", "summary.txt")
    entries = m["reconstructed_entries"]
    manifest = "".join(f"{entries[k]}  {k}\n" for k in names).encode()
    g.check(sha256(manifest).hexdigest() == m["reported_manifest_sha256"], "guard digest")
    g.check(sha256((json.dumps(r, indent=2)+"\n").encode()).hexdigest() == entries["guard.json"],
            "guard result")
    if folder:
        g.check((folder/"guard.sha256").read_bytes() == manifest, "guard manifest")
        for k in names:
            g.check(sha256((folder/k).read_bytes()).hexdigest() == entries[k], k)
    return s


class Tail:
    """Incrementally consume only complete classic pcap records from the source file."""
    def __init__(self):
        self.header = b""
        self.pending = b""
        self.times = []
        self.flow = None

    def feed(self, block):
        self.pending += block
        if not self.header:
            if len(self.pending) < 24:
                return
            self.header, self.pending = self.pending[:24], self.pending[24:]
        snapshot = complete(self.header + self.pending)
        self.pending = self.pending[len(snapshot)-24:]
        for stamp, key in packets(io.BytesIO(snapshot)):
            g.check(not self.times or stamp >= self.times[-1], "source time reversed")
            g.check(self.flow is None or self.flow == key[:3], "source flow changed")
            self.flow = key[:3]
            self.times.append(stamp)


def watch(path):
    """Report when the file first supplies a packet at or beyond the diagnostic cutoff."""
    tail = Tail()
    timeout = time.monotonic()+40
    with path.open("rb", buffering=0) as f:
        while time.monotonic() < timeout:
            block = f.read(256*1024)
            if block:
                tail.feed(block)
            now = time.time_ns()
            if tail.times:
                marker = tail.times[0]+OFFSET
                cutoff = marker-g.LEAD
                if tail.times[-1] >= cutoff or now >= marker:
                    counts, adequate = g.demand(tail.times, cutoff)
                    closed = tail.times[-1] >= cutoff
                    finished = time.time_ns()
                    return dict(marker_ns=marker, cutoff_ns=cutoff, observed_through_ns=tail.times[-1],
                                cutoff_covered=closed, source_counts=counts,
                                observation_offset_ms=(now-cutoff)/MS,
                                work_ms=(finished-now)/MS, margin_ms=(marker-finished)/MS,
                                finished_ns=finished,
                                provisional="PASS" if closed and adequate and cutoff <= now <= finished < marker
                                else "BLOCK")
            if not block:
                time.sleep(.002)
    raise ValueError("Source observer timed out")


def score(slots, tx, rx, live):
    """Final scoring always uses the closed captures and the original virtual marker."""
    g.check(len(tx)>0 and len(rx)>0 and len(slots)>0, "empty observation")
    marker = tx[0]+OFFSET
    cutoff = marker-g.LEAD
    g.check(marker == live["marker_ns"] and cutoff == live["cutoff_ns"], "marker changed")
    early, ok = g.demand(tx, cutoff)
    first = g.assess(slots, tx, rx, tx[0]+4200*MS)
    final = g.assess(slots, tx, rx, marker)
    edges = [bisect_left(tx, marker+i*g.BIN) for i in range(RESERVE//g.BIN+1)]
    reserve = [b-a for a,b in zip(edges, edges[1:])]
    checks = dict(timely=live["provisional"]=="PASS" and live["cutoff_covered"] and
                  cutoff <= live["finished_ns"] < marker and live["observed_through_ns"] >= cutoff,
                  early_demand=ok, counts_agree=early==live["source_counts"],
                  baseline=first["band"]=="REFERENCE_BAND", final=final["band"]=="REFERENCE_BAND",
                  delivery_span=rx[0] <= tx[0]+4000*MS and rx[-1] >= marker,
                  reserve_span=tx[-1] >= marker+RESERVE, reserve_demand=min(reserve)>=313)
    return dict(observer=live, archived_early_counts=early, baseline=first, final=final,
                source_after_marker_ms=(tx[-1]-marker)/MS,
                reserve_100ms_bins=len(reserve), minimum_reserve_count=min(reserve),
                checks=checks, outcome="REHEARSAL_MATCH" if all(checks.values()) else "INCONCLUSIVE")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guard", type=Path)
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    print("Archived guard counts", archive(args.guard))
    if args.replay:
        root = args.replay
        tx, flow = g.w.traffic(root/"source.tsv")
        rx, other = g.w.traffic(root/"ue.tsv")
        g.check(flow == other and flow[0]=="5210", "flow")
        slots = g.w.load_slots(root/"du.log")
        result = score(slots, tx, rx, json.loads((root/"observer.json").read_bytes()))
        g.check(result == json.loads((root/"result.json").read_bytes()), "result")
        print("Stored observer and closed-capture scoring agree with result.json")
