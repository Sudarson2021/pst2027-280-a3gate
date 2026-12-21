"""Offline session receipt by default. Explicit recovery only for the released D3 lab pair."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import argparse
import json
import os
from pathlib import Path
import stat
import subprocess as sp
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_session as diag
from r1_d3_session import lab, ue, require, PILOT
from r1_d3_scope import manifest

SESSION = lab.BASE/"r1-d3-session-6CXuBZ"
NAMES = ("environment.txt", "tests.txt", "session.json", "summary.txt")
BOOT = Path("/proc/sys/kernel/random/boot_id")


def receipt(folder=None):
    ref = diag.g.read("d3_session_20261221")
    stop = diag.verify_record()
    require(ref["stopped_rehearsal_manifest_sha256"] == stop["rehearsal_manifest_sha256"], "Stop link")
    entries = ref["reconstructed_entries"]
    content = "".join(f"{entries[k]}  {k}\n" for k in NAMES).encode()
    require(sha256(content).hexdigest() == ref["reported_manifest_sha256"], "Session manifest")
    report = ref["report"]
    require(sha256((json.dumps(report,indent=2)+"\n").encode()).hexdigest()==entries["session.json"],
            "Session data")
    require(report["before"]==report["after"] and diag.bound(report["before"])
            and report["before"]["console"]["latest"]==report["before"]["gnb_tail"]=="release"
            and ref["transmitted"]==5 and diag.released(report["probe"])
            and report["outcome"]=="RELEASE_WITHOUT_DELIVERY", "Release evidence")
    if folder is not None:
        require((folder/"session.sha256").read_bytes()==content,"Unexpected session")
        for name in NAMES:
            require(sha256((folder/name).read_bytes()).hexdigest()==entries[name],name)
    return ref


def services():
    recorded = (PILOT/"environment.txt").read_text().splitlines()
    require(recorded[1]==BOOT.read_text().strip(), "Boot changed")
    for unit in ("open5gs_5gc","ric_e2term","ric_e2mgr","python_xapp_runner"):
        line = ue.run(["docker","inspect","--format","{{.State.Running}} {{.Name}} {{.Image}}",unit])
        require(line.startswith("true ") and line[5:] in recorded,"Service or image changed: "+unit)
    pid = ue.run(["docker","inspect","--format","{{.State.Pid}}","open5gs_5gc"])
    require(pid.isdecimal() and int(pid)>1,"Core unavailable")
    route = ue.run(["ip","-4","route","get","10.0.2.10"]).split()
    require("dev" in route and route.index("dev")+1<len(route),"No RIC bridge")
    bridge = route[route.index("dev")+1]
    require(bridge.startswith("br-"),"Unexpected RIC route")
    return pid, bridge


def stamp():
    st = lab.LOG.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_ino==int((PILOT/"gnb.inode").read_text()), "Log changed")
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def stop_one(item, program, config):
    lab.identity(item,program,config)
    print("Requesting graceful stop of the verified",program.name)
    sp.run(lab.SUDO+["kill","-INT",item[0]],check=True,timeout=5)
    lab.wait_for(lambda: lab.absent(program.name),30,program.name+" still present. No forced kill.")


def release_pair(out, expected, service):
    pair = json.loads((PILOT/"events.json").read_bytes())["new_pair"]
    original = stamp()
    require(diag.snapshot(PILOT)==expected["before"],"Original pair or context changed")
    print("Rechecking the released session with five tunnel pings.")
    current = diag.review(PILOT)
    (out/"before.json").write_text(json.dumps(current,indent=2)+"\n")
    require(current==expected and diag.released(current["probe"]),"Release no longer corroborated")
    require(services()==service and diag.snapshot(PILOT)==expected["after"] and stamp()==original,
            "Activity resumed or session changed")
    lab.identity(pair[0],lab.GNB,lab.CFG)
    require(stamp()==original,"Log activity resumed before shutdown")
    stop_one(pair[1],lab.UE,lab.CONF)
    require(lab.absent("srsue") and stamp()[:2]==original[:2],"Unexpected UE or log before gNB stop")
    stop_one(pair[0],lab.GNB,lab.CFG)
    require(stamp()[:2]==original[:2],"Original log changed")
    target = out/"previous-gnb.log"
    require(not os.path.lexists(target),"Log destination occupied")
    sp.run(lab.SUDO+["mv","-nT","--",str(lab.LOG),str(target)],check=True)
    require(not os.path.lexists(lab.LOG) and target.is_file() and not target.is_symlink(),
            "Check preserved log")
    print("Previous log preserved. Allowing 65 seconds for E2 cleanup.")
    time.sleep(65)


def setup_order(rows, started):
    a,b = rows
    src,dst = map(lab.m.e2.endpoint, rows)
    require(src[0]=="10.0.2.1" and src[2:4]==("10.0.2.10","36421")
            and dst[:4]==src[2:4]+src[:2], "Unexpected E2 peer")
    require(started <= lab.m.e2.time_ns(a) < lab.m.e2.time_ns(b)
            and int(a["frame.number"])<int(b["frame.number"]), "Setup order")


def start_gnb(out, service):
    lab.verify_files()
    require(services()==service,"Core, bridge or service changed")
    require(lab.absent("srsue") and lab.absent("gnb") and not os.path.lexists(lab.LOG),
            "A radio process or log appeared")
    capture = lab.capture(out,"setup",[],service[1],"sctp and host 10.0.2.10 and port 36421",25,0)
    require(capture[0].poll() is None and lab.absent("srsue") and lab.absent("gnb")
            and not os.path.lexists(lab.LOG),"Setup capture stopped or session appeared")
    started = time.time_ns()
    print("Starting the pinned gNB and recording E2 setup.")
    gnb = lab.launch(lab.SUDO+["nohup",str(lab.GNB),"-c",str(lab.CFG)],out/"gnb-console.log")
    lab.finish(capture)
    require(gnb.poll() is None and lab.LOG.is_file() and not lab.LOG.is_symlink(),"Check gNB startup")
    pid = ue.run(["pgrep","-x","gnb"])
    require(pid.isdecimal(),"Unexpected gNB count")
    start = Path("/proc",pid,"stat").read_text().rsplit(")",1)[1].split()[19]
    lab.identity((pid,start),lab.GNB,lab.CFG)
    (out/"gnb.pid").write_text(pid+"\n")
    (out/"gnb.inode").write_text(str(lab.LOG.stat().st_ino)+"\n")
    rows = lab.m.e2.inspect_setup(out/"setup.pcap")
    setup_order(rows,started)
    detail = ue.run(["tshark","-n","-2","-r",str(out/"setup.pcap"),"-Y",
                     "frame.number == "+rows[1]["frame.number"],"-V"],25)
    (out/"response.txt").write_text(detail+"\n")
    require(lab.rc.accepted(detail),"RC function 3 acceptance missing")
    print("New E2 setup frames",*[r["frame.number"] for r in rows],"| RC function 3 accepted")
    return rows,(pid,start)


def recover(out, terminal, children):
    # No previous writer, cap or restore is invoked by this procedure.
    ref = receipt(SESSION)
    stop = diag.verify_record()
    diag.verify_stop(diag.STOP,stop)
    manifest(PILOT,"pilot.sha256",stop["pilot_manifest_sha256"])
    service = services()
    print("Original pilot, stopped rehearsal and four session files verified.")
    release_pair(out,ref["report"],service)
    rows,gnb = start_gnb(out,service)
    require(services()==service and lab.absent("srsue"),"Core changed or UE already running")
    lab.identity(gnb,lab.GNB,lab.CFG)
    print("Starting srsUE. Leave this terminal open.")
    with (out/"srsue.log").open("xb") as log:
        children.append(sp.Popen(lab.SUDO+[str(lab.UE),str(lab.CONF)],stdin=terminal,
                                 stdout=log,stderr=sp.STDOUT,cwd=lab.LAB))
    probe = StringIO()
    try:
        with redirect_stdout(probe):
            lab.rc.check_live(out)
    finally:
        (out/"after.txt").write_text(probe.getvalue())
        print(probe.getvalue(),end="")

    binding = lab.Pilot(out,diag.g.w)
    binding.core, binding.new_setup = service[0],rows
    binding.bind(out)
    require(binding.pair[0]==gnb and children[0].poll() is None,"Attachment changed")
    old = json.loads((PILOT/"events.json").read_bytes())["new_pair"]
    require(all(list(n)!=o for n,o in zip(binding.pair,old,strict=True)),"Expected a new pair")
    event = dict(new_pair=binding.pair,setup_frames=[int(r["frame.number"]) for r in rows],
                 session_manifest_sha256=ref["reported_manifest_sha256"],
                 outcome="DELIVERY_OBSERVED",scope_continuity="UNESTABLISHED",
                 load_started=False,quota_requests=0)
    (out/"events.json").write_text(json.dumps(event,indent=2)+"\n")
    (out/"ue-at-check.txt").write_bytes((out/"srsue.log").read_bytes())
    binding.guard()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recover-released-pair",type=Path,metavar="NEW_EVIDENCE")
    out = parser.parse_args().recover_released_pair
    if out is None:
        receipt()
        print("D3 session receipt matched. No radio operations.")
        return
    import fcntl
    out = out.resolve()
    require(os.geteuid()!=0 and out.parent==lab.BASE and out.name.startswith("r1-d3-recovery-")
            and os.environ.get("DOCKER_HOST")=="unix:///var/run/docker.sock"
            and not os.environ.get("DOCKER_CONTEXT"), "Use the recovery wrapper")
    lock = os.open(lab.BASE,os.O_RDONLY|os.O_DIRECTORY)
    children = []
    code = 1
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with open("/dev/tty","rb") as terminal:
            recover(out,terminal,children)
        code = 0
    except (OSError,ValueError,sp.SubprocessError,KeyboardInterrupt) as exc:
        print("RECOVERY STOPPED |",type(exc).__name__,str(exc))
        print("Keep the evidence. Review process state before any further action.")
    finally:
        os.close(lock)
    (out/"status.txt").write_text("CONFIRMED\n" if code==0 else "INCOMPLETE\n")
    names = ["environment.txt","tests.txt","status.txt","before.json","gnb.pid","gnb.inode",
             "setup.pcap","setup.log","response.txt","events.json","after.txt","ue-at-check.txt"]
    selected = names if code==0 else [n for n in names[:4] if (out/n).is_file()]
    tag = "recovery.sha256" if code==0 else "partial.sha256"
    with (out/tag).open("xb") as stream:
        sp.run(["sha256sum",*selected],stdout=stream,cwd=out,check=True)
    sp.run(["sha256sum","-c","--quiet",tag],cwd=out,check=True)
    print(sha256((out/tag).read_bytes()).hexdigest()," "+tag)
    print("Private evidence:",out)
    if code==0:
        print("=== D3 RECOVERY CONFIRMED ===")
        print("New attachment only. No rehearsal or quota command. Keep this terminal open.")
    if children and children[0].poll() is None:
        print("The replacement UE uses this terminal. Use the other terminal for review.")
        children[0].wait()
    sys.exit(code)


if __name__=="__main__":
    main()
