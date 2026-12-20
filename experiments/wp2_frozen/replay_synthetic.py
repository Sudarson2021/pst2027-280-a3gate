"""Exercise the unchanged offline WP2 scorer. All records below are invented."""
import csv
from datetime import datetime, timezone
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "wp1")]
import wp2 as w


def write(path, rows, sep=","):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=sep)
        writer.writeheader()
        writer.writerows(rows)


def simulate(root):
    # The archived reader locates the schedule next to its module. Redirect
    # only its data directory so a checkout remains read-only.
    w.ROOT = root
    plan, frames, log, sends = [], [], [], []
    addresses = ("192.0.2.10", "192.0.2.20")
    with (root / "source.tsv").open("x") as source, (root / "ue.tsv").open("x") as ue:
        for stream in (source, ue):
            print("frame.time_epoch\tudp.srcport\tudp.dstport\tudp.length", file=stream)
        for i, (prior, cap) in enumerate(zip(w.BASIS, w.BASIS[1:]), 1):
            origin = 1700000000 + i * 5
            plan.append(dict(attempt_id=i, prior_pct=prior, maximum_pct=cap))
            sends.append(f"attempt={i} maximum_pct={cap}")
            for j, kind in enumerate(("RICcontrolRequest","RICcontrolAcknowledge")):
                frames.append({"frame.time_epoch":f"{origin}.{j:03d}", "frame.number":2*i-1+j,
                    "ip.src":addresses[j], "ip.dst":addresses[1-j], "sctp.srcport":5000+j,
                    "sctp.dstport":5001-j, "sctp.verification_tag":f"0x{j+5}",
                    "e2ap.ricRequestorID":i, "e2ap.ricInstanceID":0, "e2ap.RANfunctionID":3,
                    "_ws.col.info":kind})
            for ms in range(-205, 260):
                sec, frac = divmod(origin*1000+ms,1000)
                stamp = datetime.fromtimestamp(sec,timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
                slot = (5000*i+ms) % 10240
                width = w.REFERENCE[prior if ms < 1 else cap]
                # Three explicit test conditions. They are never counted as lab outcomes.
                if i == 3 and 51 <= ms < 251:
                    width = 48
                if i == 1 and 51 <= ms < 251:
                    width = 12
                if not (i == 2 and 51 <= ms < 102):
                    log.append(f"{stamp}.{frac:03d}000 [SCHED] [{slot//10}.{slot%10}] Slot decisions pci=1 "
                               f"DL: ue=0 c-rnti=0x4601 rb=[0..{width}) newtx=true rv=0")
                for offset in (0,250,500,750):
                    line = f"{sec}.{frac:03d}{offset:03d}\t5000\t5001\t1208"
                    if i != 3 or offset == 0:
                        print(line, file=source)
                    if offset == 0:
                        print(line, file=ue)
    write(root/"schedule.csv", plan)
    write(root/"e2-control-endpoints.tsv", frames, "\t")
    for name in ("source","ue","e2"):
        (root/f"{name}-capture.log").write_text("0 packets dropped by kernel\n")
    (root/"status.txt").write_text("0 0 0\n")
    (root/"xapp.log").write_text("\n".join(sends)+"\n")
    (root/"du.log").write_text("\n".join(log)+"\n")
    w.score(root)
    rows = w.g1.read_rows(root/"results.csv")
    expected = [("DIVERGED","sustained_overshoot_requires_review"),
                ("UNKNOWN","sparse_slots"), ("UNKNOWN","low_source_demand")]
    expected.extend(("VERIFIED", "restore_effect" if cap==100 else "cap_effect")
                    for cap in w.BASIS[4:])
    if [(r["verdict"],r["reason"]) for r in rows] != expected:
        raise ValueError("Synthetic WP2 outcomes differ")


if __name__ == "__main__":
    print("SYNTHETIC INPUTS ONLY. No lab outcomes.")
    with TemporaryDirectory() as tmp:
        simulate(Path(tmp))
    print("Synthetic WP2 checks passed. The overshoot is an invented test case.")
