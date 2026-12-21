"""Audit the stopped rehearsal. A separate opt-in probe never starts a load or restarts a process."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_guard as g
import r1_d3_pilot as lab
from r1_recovery_checks import released, require, ue

PILOT = lab.BASE / "r1-d3-live-uC9ZvD"
STOP = lab.BASE / "r1-d3-rehearsal-SCRmX3"
ERRORS = (OSError, ValueError, subprocess.SubprocessError)


def verify_record():
    record = g.read("d3_preflight_20261221")
    pilot = g.read("d3_pilot_20261219")
    guard = g.read("d3_guard_laptop_20261221")
    require(record["pilot_manifest_sha256"] == pilot["pilot_manifest_sha256"] ==
            guard["pilot_manifest_sha256"] and
            record["setup_snapshot_sha256"] == pilot["new_setup_snapshot_sha256"] and
            record["guard_manifest_sha256"] == guard["reported_manifest_sha256"], "Archive links")
    require(record["stage"] == "preflight" and record["reason"] == "UE released" and
            not any(record[k] for k in ("tunnel_probe_started","load_started","virtual_marker_observed",
                                        "quota_requests","restart_count","completed_rehearsals_added"))
            and record["current_delivery"] == "UNMEASURED" and
            record["original_d3"] == pilot["decision"] == "INCONCLUSIVE", "Scope of preflight")
    return record


def verify_stop(folder, ref):
    names = ["environment.txt","exit-code.txt","summary.txt","tests.txt"]
    require(sorted(p.name for p in folder.iterdir()) == sorted(names+["rehearsal.sha256"]),
            "Unexpected stopped rehearsal files")
    manifest = (folder/"rehearsal.sha256").read_bytes()
    require(sha256(manifest).hexdigest() == ref["rehearsal_manifest_sha256"], "Stopped manifest")
    expected = "".join(sha256((folder/n).read_bytes()).hexdigest()+"  ./"+n+"\n" for n in names)
    require(expected.encode() == manifest, "Stopped archive contents")
    env = (folder/"environment.txt").read_text().splitlines()
    require(env[:3] == [ref["commit"],ref["utc"],"Python "+ref["python"]], "Rehearsal revision")
    require((folder/"exit-code.txt").read_text().strip()=="1", "Exit code")
    tests = (folder/"tests.txt").read_text()
    require(f'Ran {ref["offline_tests_passed"]} tests in ' in tests and tests.strip().endswith("OK"),
            "Offline tests")
    lines = (folder/"summary.txt").read_text().splitlines()
    require(lines == ["Recovery setup SHA-256 at review "+ref["setup_snapshot_sha256"],
                      "STOPPED during preflight | UE released",
                      "No load started. Keep the current session and review the preflight."],
            "Stop reason")


def console_history(text):
    signals = {"Received RRC Release":"release", "RRC Connected":"connected",
               "PDU Session Establishment successful":"pdu",
               "RRC NR reconfiguration successful":"configured", "---  exiting":"exit"}
    events = [signals[x] for x in re.findall("|".join(map(re.escape,signals)), text)]
    return dict(releases=events.count("release"), latest=events[-1] if events else "unseen")


def snapshot(folder):
    saved = json.loads((folder/"events.json").read_bytes())["new_pair"]
    same_boot = ((folder/"environment.txt").read_text().splitlines()[1] ==
                 Path("/proc/sys/kernel/random/boot_id").read_text().strip())
    info = dict(same_boot=same_boot)
    for name, (pid, start) in zip(("gnb","srsue"), saved, strict=True):
        result = subprocess.run(["pgrep","-x",name],capture_output=True,text=True,timeout=5)
        require(result.returncode in (0,1), "Process check failed")
        found = result.stdout.split()
        info[name] = "ABSENT" if not found else "CHANGED_OR_MULTIPLE"
        if found == [pid] and same_boot:
            current = Path("/proc",pid,"stat").read_text().rsplit(")",1)[1].split()[19]
            if current == start:
                info[name] = "MATCH"
    log = ue.LOG
    expected_inode = int((folder/"gnb.inode").read_text())
    info["same_log"] = log.is_file() and not log.is_symlink() and log.stat().st_ino == expected_inode
    info["console"] = console_history((folder/"srsue.log").read_text(errors="replace"))
    info["gnb_tail"] = "unavailable"
    if info["same_log"]:
        with open(log, "rb", opener=lambda path, flags: os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)) as stream:
            st = os.fstat(stream.fileno())
            require(stat.S_ISREG(st.st_mode) and st.st_ino == expected_inode and
                    os.path.samestat(st, log.lstat()), "Unexpected log")
            stream.seek(max(0, st.st_size-ue.LIMIT))
            info["gnb_tail"] = ue.context(stream.read(ue.LIMIT).decode(errors="replace"))
    return info


def bound(info):
    return info["same_boot"] and info["same_log"] and info["gnb"]==info["srsue"]=="MATCH"


def identity():
    lab.verify_files()
    pair = ue.identities()
    lab.identity(pair[0],lab.GNB,lab.CFG)
    lab.identity(pair[1],lab.UE,lab.CONF)
    core = ue.run(["docker","inspect","--format","{{.State.Pid}}","open5gs_5gc"])
    require(core.isdecimal() and int(core)>1,"Core unavailable")
    return pair, core


def review(folder):
    before = snapshot(folder)
    report = dict(before=before, outcome="SESSION_CHANGED", probe=None)
    if not bound(before):
        return report
    try:
        binding = identity()
        if snapshot(folder) != before:
            return report
        result = ue.probe()
        report["probe"] = result
        after = snapshot(folder)
        report["after"] = after
        if not bound(after) or identity()!=binding:
            return report
    except ERRORS as exc:
        print("Incomplete identity or delivery check |",str(exc)[:180])
        report.update(outcome="INCONCLUSIVE",error=type(exc).__name__)
        return report
    if before["console"] != after["console"] or result["new_context"]!="unseen":
        report["outcome"] = "CONTEXT_CHANGED"
    elif (released(result) and before["console"]["latest"]=="release" and
          before["gnb_tail"]==after["gnb_tail"]=="release"):
        report["outcome"] = "RELEASE_WITHOUT_DELIVERY"
    elif result["outcome"]=="DELIVERY_OBSERVED":
        report["outcome"] = "DELIVERY_OBSERVED_REVIEW_BINDING"
    else:
        report["outcome"] = "INCONCLUSIVE"
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-stop", action="store_true")
    parser.add_argument("--probe", type=Path, metavar="OUTPUT")
    args = parser.parse_args()
    ref = verify_record()
    print("Published stop linked to the pilot and guard. No completed rehearsal.")
    if args.check_stop or args.probe:
        verify_stop(STOP, ref)
        print("Stopped manifest and all four files matched.")
    if args.probe:
        require(os.geteuid()!=0 and os.environ.get("DOCKER_HOST")=="unix:///var/run/docker.sock"
                and not os.environ.get("DOCKER_CONTEXT"), "Use the local session wrapper")
        require(sha256((PILOT/"pilot.sha256").read_bytes()).hexdigest()==ref["pilot_manifest_sha256"],
                "Pilot manifest")
        subprocess.run(["sha256sum","--quiet","-c","pilot.sha256"],cwd=PILOT,check=True)
        with args.probe.open("x") as output:
            try:
                report = review(PILOT)
            except ERRORS as exc:
                print("Check incomplete |",str(exc)[:180])
                report = dict(outcome="INCONCLUSIVE",error=type(exc).__name__)
            json.dump(report,output,indent=2)
            output.write("\n")
        print(json.dumps(report,indent=2))
        print("No load, quota request or restart. Keep the original rehearsal closed.")
