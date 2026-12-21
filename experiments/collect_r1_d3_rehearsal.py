"""Single 45 s load on the verified recovered UE. No quota, E2 send or restart."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d3_rehearsal as test
import r1_d3_attachment as attachment
import r1_d3_pilot as lab
from r1_recovery_checks import require, ue

PORT = 5210


def save(path, record):
    with path.open("x") as file:
        json.dump(record, file, indent=2)
        file.write("\n")
    print(json.dumps(record, indent=2))


def preflight(out):
    root = attachment.RECOVERED
    ref, setup, core = attachment.verify_lab(root)
    pair = [list(x) for x in ue.identities()]
    require(pair == json.loads((root/"events.json").read_bytes())["new_pair"],
            "Session changed since recovery. No load authorised.")
    lab.verify_files()
    session = lab.Pilot(out, test.g.w)
    session.core, session.new_setup = core, setup
    session.bind(root)
    require([list(x) for x in session.pair] == pair, "Identity changed")
    save(out/"binding.json", dict(recovery_manifest_sha256=ref["reported_manifest_sha256"],
                                  setup_sha256=ref["setup_sha256"], setup_frames=ref["setup_frames"],
                                  recovery_commit=ref["commit"]))
    report = ue.probe()
    save(out/"probe.json", report)
    require(report["outcome"] == "DELIVERY_OBSERVED" and report["replies"]==5 and
            report["fresh_grant_lines"]>0 and report["new_context"]=="unseen", "Delivery not confirmed")
    session.guard()
    return session


def collect(out, session):
    started = []
    try:
        return measure(out, session, started)
    finally:
        # Do not seal partial files while a bounded worker can still be writing.
        for job in started:
            if job.poll() is None:
                print("Waiting for a temporary load or capture process to finish.")
                job.wait(timeout=65)


def measure(out, session, started):
    net = ["nsenter","-t",session.core,"-n"]
    ns = ["ip","netns","exec","ue1"]
    prefix = lab.SUDO + ["timeout","--signal=INT","--kill-after=2s","60s"]
    filt = f"udp and src host {ue.CORE} and dst host {ue.UE} and src port {PORT}"
    jobs = []
    clock = time.time_ns()-time.monotonic_ns()
    offset = ue.LOG.stat().st_size
    for name, loc, dev in (("source",net,"ogstun"), ("ue",ns,"tun_srsue")):
        log = out/(name+".log")
        cmd = prefix+loc+["tcpdump","--immediate-mode","-j","host","-nn","-i",dev,
                          "-s","96","-U","-w","-",filt]
        job = lab.launch(cmd, log, out/(name+".pcap"))
        started.append(job)
        jobs.append((job, log))
        lab.wait_for(lambda: "listening on" in log.read_text(), 3, "Check "+log.name)
    args = ["-p",str(PORT),"-i","0.1","--forceflush"]
    server = lab.launch(prefix+net+["iperf3","-4","-s","-1","-B",ue.CORE]+args, out/"server.log")
    started.append(server)
    lab.wait_for(lambda: "listening on" in (out/"server.log").read_text(), 3, "Check server.log")
    session.guard()
    require(server.poll() is None and all(j.poll() is None for j,_ in jobs), "Listener stopped")
    print("35 Mbit/s downlink for 45 s. The marker at 35 s is virtual. Waiting for both captures.")
    client = lab.launch(prefix+ns+["iperf3","-4","-c",ue.CORE,"-B",ue.UE,"-R","-u",
                                   "-b","35M","-l","1200","-t","45"]+args, out/"client.log")
    started.append(client)
    try:
        live = test.watch(out/"source.pcap")
        save(out/"observer.json", live)
    finally:
        codes = [proc.wait(timeout=65) for proc in (client,server)]
        save(out/"exit.json", codes)
        for job in jobs:
            lab.finish(job)
    require(codes==[0,0], "Check iperf logs")
    require(abs(time.time_ns()-time.monotonic_ns()-clock)<10*lab.MS, "Clock changed")
    session.guard()
    with ue.LOG.open("rb") as stream:
        require(os.fstat(stream.fileno()).st_ino == session.inode, "DU log changed")
        stream.seek(offset)
        raw = stream.read(128*1024*1024)
    require(0<len(raw)<128*1024*1024 and b"\n" in raw, "Check DU log size")
    require(ue.context(raw.decode(errors="replace"))=="unseen", "UE context changed")
    (out/"du.log").write_bytes(raw[:raw.rfind(b"\n")+1])
    data = lab.m.series(out, test.g.w, PORT)
    report = test.score(*data, live)
    save(out/"result.json", report)
    return report["outcome"]


if __name__=="__main__":
    if os.geteuid()==0 or len(sys.argv)!=3 or sys.argv[1]!="--recovered-load-only":
        sys.exit("Use the load-only wrapper as the lab user.")
    root = Path(sys.argv[2]).resolve()
    require(root.parent==lab.BASE and root.name.startswith("r1-d3-rehearsal-"), "Output folder")
    stage = "preflight"
    try:
        session = preflight(root)
        stage = "collection"
        outcome = collect(root, session)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print("STOPPED during", stage, "|", str(exc))
        if stage == "preflight":
            print("No load started. Keep the current session and review the preflight.")
        else:
            print("Preserve incomplete evidence. Review the temporary job logs before repeating.")
        sys.exit(1)
    print("Load only. No quota or restart. Original D3 remains inconclusive.")
    sys.exit(0 if outcome=="REHEARSAL_MATCH" else 2)
