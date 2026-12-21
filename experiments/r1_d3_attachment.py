"""Validate the recovery summary offline. Only the lab collector opens private evidence."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_recover as recovery
from r1_d3_recover import lab, require
from r1_d3_scope import digest, json_line

RECOVERED = lab.BASE/"r1-d3-recovery-XiySoX"
FILES = ("environment.txt","tests.txt","status.txt","before.json","gnb.pid","gnb.inode",
         "setup.pcap","setup.log","response.txt","events.json","after.txt","ue-at-check.txt")


def public():
    previous = recovery.receipt()
    ref = recovery.diag.g.read("d3_recovery_20261221")
    require(ref["session_manifest_sha256"] == previous["reported_manifest_sha256"], "Session link")
    require(ref["before"] == dict(outcome=previous["report"]["outcome"],
                                  transmitted=previous["transmitted"], replies=0), "Release")
    require(ref["setup_frames"] == [8,10] and ref["accepted_rc_function"] == 3, "Setup")
    require(ref["after_transmitted"] == 5 and ref["after"] == dict(
        fresh_grant_lines=10, fresh_log_bytes=73728, new_context="unseen",
        outcome="DELIVERY_OBSERVED", prior_context="setup", replies=5), "Delivery")
    times = ref["rtt_ms"]
    require(0 < times["minimum"] <= times["average"] <= times["maximum"] and
            times["mdev"] >= 0, "RTT summary")
    require(ref["quota_requests"] == 0 and ref["load_started"] is False and
            ref["scope_continuity"] == "UNESTABLISHED" and ref["release_cause"] == "UNDETERMINED"
            and ref["original_d3"] == previous["original_d3"] == "INCONCLUSIVE", "Scope")
    return ref


def verify_files(root, ref):
    content = (root/"recovery.sha256").read_bytes()
    require(sha256(content).hexdigest() == ref["reported_manifest_sha256"], "Recovery manifest")
    require(all((root/n).is_file() and not (root/n).is_symlink() for n in FILES), "Recovery files")
    rebuilt = "".join(f"{digest(root/n)}  {n}\n" for n in FILES).encode()
    require(content == rebuilt, "Recovery files changed")
    require(digest(root/"setup.pcap") == ref["setup_sha256"], "Setup capture")
    require((root/"status.txt").read_text().strip()=="CONFIRMED", "Incomplete recovery")
    env = (root/"environment.txt").read_text().splitlines()
    require(len(env)>=3 and env[2]==ref["commit"] and env[1]==recovery.BOOT.read_text().strip(),
            "Recovery revision or boot changed")
    tests = (root/"tests.txt").read_text()
    require(f'Ran {ref["offline_tests_passed"]} tests in ' in tests and
            tests.strip().endswith("OK"), "Recovery tests")
    require(json.loads((root/"before.json").read_bytes()) == recovery.receipt()["report"],
            "Prior release evidence")
    require(json_line(root/"after.txt")==ref["after"], "Recovered delivery")
    text = (root/"after.txt").read_text()
    times = "/".join(f'{ref["rtt_ms"][k]:.3f}' for k in ("minimum","average","maximum","mdev"))
    require("5 packets transmitted, 5 received" in text and times+" ms" in text, "Ping summary")
    event = json.loads((root/"events.json").read_bytes())
    keys = ("setup_frames","session_manifest_sha256","quota_requests","load_started","scope_continuity")
    require(all(event[k] == ref[k] for k in keys) and event["outcome"]==ref["after"]["outcome"],
            "Recovery event")
    require(lab.rc.accepted((root/"response.txt").read_text()), "RC acceptance")
    console = root/"srsue.log"
    snapshot = (root/"ue-at-check.txt").read_bytes()
    require(snapshot and console.is_file() and not console.is_symlink(), "UE log unavailable")
    with console.open("rb") as stream:
        require(stream.read(len(snapshot)) == snapshot, "UE log changed")


def verify_lab(root):
    ref = public()
    verify_files(root, ref)
    rows = lab.m.e2.inspect_setup(root/"setup.pcap")
    recovery.setup_order(rows, 0)
    require([int(r["frame.number"]) for r in rows] == ref["setup_frames"], "Setup frames")
    core, _ = recovery.services()
    print("Matched 12 recovery files, E2 setup, release and delivery reports.")
    return ref, rows, core


if __name__=="__main__":
    public()
    print("D3 public recovery summary consistent. Private evidence and current delivery unchecked.")
