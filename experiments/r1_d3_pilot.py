"""One interactive, opt-in D3 pilot, limited to the recovered single-UE lab."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d3_measure as m
import r1_recovery_checks as rc
from r1_recovery_checks import require, ue

LAB = Path.home()/"Downloads/ric-graded-assurance"
BASE = LAB/"evidence"
OLD = BASE/"r1-radio-qs3fFo"
LOG = ue.LOG
GNB = LAB/"platform/ocudu/build-m3-system-mbedtls228/apps/gnb/gnb"
CFG = BASE/"milestone_03_gnb_nia1_config_20260828T171911Z.yaml"
UE = LAB/"platform/srsran4g/build-m3-zmq-mbedtls228/srsue/src/srsue"
CONF = LAB/"platform/oran-sc-ric/e2-agents/srsRAN/ue_zmq.conf"
PINS = {
    GNB:"cc660f556e64b10846a084a899bd3e116e685caf03518f960be494c502a51d72",
    CFG:"8a708dec728f152c558adea4d7e079104e72b22b6adb27b8287c7dce1be53f67",
    UE:"9a6065e49e7da3a7ad161cd95ec37e1bedbf0af1f8b3bfe1e535b91e4a61841b",
    CONF:"6079e992bada1ac96bda00c1b3ba4749978e6b1cb5cb5dc331ae734c4fd535d8",
}
SUDO = ["sudo","-n"]
MS = m.MS


def verify_files():
    for path, pin in PINS.items():
        require(ue.run(["sha256sum",str(path)],30).split()[0]==pin, "Changed "+path.name)


def identity(item, program, cfg):
    pid, start = item
    require(ue.run(["pgrep","-x",program.name])==pid, "Process changed: "+program.name)
    require(ue.run(SUDO+["readlink","/proc/"+pid+"/exe"])==str(program.resolve()), "Executable mismatch")
    args = sp.check_output(SUDO+["cat","/proc/"+pid+"/cmdline"],timeout=5).split(b"\0")
    require(os.fsencode(cfg) in args, "Configuration mismatch")
    require(Path("/proc",pid,"stat").read_text().rsplit(")",1)[1].split()[19]==start, "PID reused")


def wait_for(test, seconds, message):
    end = time.monotonic()+seconds
    while not test():
        require(time.monotonic()<end, message)
        time.sleep(.2)


def absent(name):
    return sp.run(["pgrep","-x",name], stdout=sp.DEVNULL).returncode==1


def launch(args, log, data=None):
    with log.open("xb") as err:
        if data is None:
            return sp.Popen(args, stdin=sp.DEVNULL, stdout=err, stderr=sp.STDOUT, cwd=LAB)
        with data.open("xb") as out:
            return sp.Popen(args, stdin=sp.DEVNULL, stdout=out, stderr=err, cwd=LAB)


def capture(folder, name, prefix, interface, filt, seconds, size):
    log = folder/(name+".log")
    args = SUDO+["timeout","--signal=INT","--kill-after=3s",str(seconds)]+prefix
    proc = launch(args+["tcpdump","-j","host","-nn","-i",interface,"-s",str(size),"-U","-w","-",filt],
                  log,folder/(name+".pcap"))
    wait_for(lambda: "listening on" in log.read_text(), 3, "Check "+str(log))
    return proc, log


def finish(job):
    proc, log = job
    require(proc.wait(timeout=255)==124 and "0 packets dropped by kernel" in log.read_text().splitlines(),
            "Check capture duration or drops in "+str(log))


class Load:
    def __init__(self, root, name, core, port, seconds):
        self.path = root/name
        self.path.mkdir()
        self.port = port
        self.offset = LOG.stat().st_size
        self.inode = LOG.stat().st_ino
        net = ["nsenter","-t",core,"-n"]
        ns = ["ip","netns","exec","ue1"]
        filt = "udp and src host 10.45.1.1 and dst host 10.45.1.2 and src port "+str(port)
        self.jobs = [capture(self.path,k,p,i,filt,seconds+6,96)
                     for k,p,i in (("source",net,"ogstun"), ("ue",ns,"tun_srsue"))]
        common = SUDO+["timeout","--signal=INT","--kill-after=2s",str(seconds+5)]
        args = ["-p",str(port),"-i","0.1","--forceflush"]
        self.server = launch(common+net+["iperf3","-4","-s","-1","-B",ue.CORE]+args,self.path/"server.log")
        wait_for(lambda: "listening on" in (self.path/"server.log").read_text(), 3, "iperf server unavailable")
        self.client = launch(common+ns+["iperf3","-4","-c",ue.CORE,"-B",ue.UE,"-R","-u",
                                        "-b","35M","-l","1200","-t",str(seconds)]+args,self.path/"client.log")

    def active(self):
        require(all(p.poll() is None for p in [self.client,self.server]+[j[0] for j in self.jobs]),
                "Downlink ended early")

    def save_du(self, live=False, stop=False):
        require(not LOG.is_symlink() and LOG.stat().st_ino==self.inode, "DU log changed")
        with LOG.open("rb") as f:
            f.seek(self.offset)
            raw = f.read(128*1024*1024)
        require(0<len(raw)<128*1024*1024, "Empty or excessive DU log slice")
        raw = raw[:raw.rfind(b"\n")+1]
        (self.path/("snapshot-du.log" if live else "du.log")).write_bytes(raw)
        if not stop:
            require(ue.context(raw.decode(errors="replace"))=="unseen", "Unexpected UE context change")

    def done(self, interrupted=False):
        codes = [p.wait(timeout=40) for p in (self.client,self.server)]
        (self.path/"status.txt").write_text(str(codes)+"\n")
        for job in self.jobs:
            finish(job)
        if not interrupted:
            require(codes==[0,0], "Check iperf logs")
            self.save_du()


class Pilot:
    def __init__(self, out, w):
        self.out, self.w = out, w
        self.events = {}
        self.new_ue = None
        self.pending = False
        self.restore_attempted = False
        self.stopping = False
        self.monitor = None
        self.competing = False
        self.old = OLD
        self.clock = time.time_ns()-time.monotonic_ns()

    def mark(self, name):
        stamp = time.time_ns()
        with (self.out/"timeline.txt").open("a") as f:
            f.write(f"{stamp} {time.monotonic_ns()} {name}\n")
        print(name, stamp)
        return stamp

    def bind(self, path):
        self.old = path
        self.pair = ue.identities()
        self.inode = int((path/"gnb.inode").read_text())
        require(self.pair[0][0]==(path/"gnb.pid").read_text().strip(), "Unexpected gNB")
        self.guard()
        console = (path/"srsue.log").read_text(errors="replace")
        with LOG.open("rb") as f:
            head = f.read(16*1024*1024).decode(errors="replace")
        rc.check_context(console,head)
        require(len(set(re.findall(r"ue=(\d+) cu_ue=(\d+) du_ue=(\d+).*?UEContextSetupResponse",head)))==1,
                "Ambiguous UE mapping")
        require("UEContextRelease" not in head and "F1 UE context removed" not in head, "Release detected")
        self.events["old_pair" if path==OLD else "new_pair"] = self.pair

    def guard(self):
        require(ue.identities()==self.pair and not LOG.is_symlink() and LOG.stat().st_ino==self.inode,
                "Radio or log changed")
        identity(self.pair[0],GNB,CFG)
        identity(self.pair[1],UE,CONF)
        require("Received RRC Release" not in (self.old/"srsue.log").read_text(errors="replace"),
                "UE released")
        with LOG.open("rb") as f:
            f.seek(max(0,LOG.stat().st_size-4*1024*1024))
            require(ue.context(f.read().decode(errors="replace"))!="release", "Released context")
        sockets = ue.run(["ss","-H","-n","-a","-A","sctp"]).splitlines()
        setup = self.setup if self.old==OLD else self.new_setup
        port = m.e2.endpoint(setup[0])[1]
        require(port.isdecimal() and any("ESTAB" in s and "10.0.2.10:36421" in s and
                s.split("10.0.2.10:36421")[0].strip().endswith(":"+port) for s in sockets),
                "Live E2 source port differs from the setup capture")
        for endpoint in ("10.0.2.10:36421","10.53.1.2:38412"):
            require(sum("ESTAB" in s and endpoint in s for s in sockets)==1, "Association changed")
        require(ue.run(["docker","inspect","--format","{{.State.Pid}}","open5gs_5gc"])==self.core,
                "Core changed")

    def frames(self, name, final=False):
        if not final:
            require(self.monitor[0].poll() is None, "E2 monitor stopped")
        return m.decode(self.out/"e2.pcap",self.out/(name+".tsv"),live=not final)

    def send(self, action):
        self.guard()
        require(not self.competing, "Additional E2 control. Check target ownership.")
        if action=="cap":
            require(not self.pending and self.old==OLD, "Duplicate or misplaced cap")
            self.pending = True
        else:
            require(action=="restore" and self.pending and not self.restore_attempted, "Unexpected restore")
            self.restore_attempted = True
        start = self.mark("send_"+action)
        with (HERE/"r1_d3_writer.py").open("rb") as src, (self.out/(action+".log")).open("xb") as log:
            status = sp.run(["docker","exec","-i","-w","/opt/xApps","python_xapp_runner","timeout",
                             "--signal=INT","--kill-after=2s","10s","python3","-u","-",action],
                            stdin=src, stdout=log, stderr=sp.STDOUT, timeout=16)
        require(status.returncode==0, "Writer failed. Inspect "+action+".log")
        self.events[action+"_span"] = [start,self.mark("finished_"+action)]

    def observe(self, flow, label, start, data):
        result = m.measure(self.w,data,start,label)
        self.events[label] = result
        return result["band"]

    def prepare(self):
        verify_files()
        self.core = ue.run(["docker","inspect","--format","{{.State.Pid}}","open5gs_5gc"])
        require(self.core.isdecimal() and int(self.core)>1, "Core unavailable")
        self.setup = m.e2.inspect_setup(OLD/"setup.pcap")
        self.bind(OLD)
        require(rc.accepted((OLD/"response.txt").read_text()), "Function 3 missing")
        require(ue.probe()["outcome"]=="DELIVERY_OBSERVED", "Preflight failed")
        route = ue.run(["ip","-4","route","get","10.0.2.10"]).split()
        bridge = route[route.index("dev")+1]
        require(bridge.startswith("br-"), "Unexpected RIC route")
        self.monitor = capture(self.out,"e2",[],bridge,"sctp and host 10.0.2.10 and port 36421",240,0)
        require(self.monitor[0].poll() is None, "E2 observer unavailable")
        self.mark("baseline")
        load = Load(self.out,"before",self.core,5210,30)
        time.sleep(6)
        load.active()
        load.save_du(live=True)
        data = m.series(load.path,self.w,load.port,True)
        require(self.observe(load,"baseline",data[1][0]+4000*MS,data)=="REFERENCE_BAND", "Baseline failed")
        if (self.out/"e2.pcap").stat().st_size >= 24:
            require(not self.frames("quiet"), "Unexpected E2 activity before control")
        load.active()
        require(self.monitor[0].poll() is None, "E2 observer stopped")
        self.send("cap")
        time.sleep(2)
        rows = self.frames("early")
        self.competing = len(m.controls(rows))>2
        control = m.join(m.controls(rows),self.setup,*self.events["cap_span"])
        self.events["cap"] = control
        print("20% control",control)
        load.save_du(live=True)
        data = m.series(load.path,self.w,load.port,True)
        require(self.observe(load,"after_ack",control["ack_ns"]+50*MS,data)=="LOW_BAND", "Cap not confirmed")
        self.guard()
        load.active()
        self.competing = len(m.controls(self.frames("prestop")))!=2
        require(not self.competing, "Extra control before stop")
        require(abs(time.time_ns()-time.monotonic_ns()-self.clock)<10*MS, "Clock changed")
        return load

    def restart(self, load):
        load.active()
        print("Stopping the verified gNB first. The interruption is UNKNOWN.")
        identity(self.pair[0],GNB,CFG)
        self.events["stop_ns"] = self.mark("gnb_SIGINT_request")
        sp.run(SUDO+["kill","-INT",self.pair[0][0]],check=True,timeout=5)
        self.stopping = True
        wait_for(lambda: absent("gnb"),30,"gNB did not stop. No forced kill.")
        self.mark("gnb_absent")
        if not absent("srsue"):
            identity(self.pair[1],UE,CONF)
            sp.run(SUDO+["kill","-INT",self.pair[1][0]],check=True,timeout=5)
            wait_for(lambda: absent("srsue"),30,"srsUE did not stop. No forced kill.")
        self.mark("ue_absent")
        cleanup = time.monotonic()+65
        print("Waiting 65 s for the old E2 association. The other terminal may return to its prompt.")
        load.save_du(stop=True)
        require(LOG.is_file() and not LOG.is_symlink() and LOG.stat().st_ino==self.inode,
                "Original log changed")
        sp.run(SUDO+["mv","-nT","--",str(LOG),str(self.out/"previous-gnb.log")],check=True)
        try:
            load.done(interrupted=True)
            data = m.series(load.path,self.w,load.port)
            for key,anchor in [("baseline",data[1][0]+4000*MS),("after_ack",self.events["cap"]["ack_ns"]+50*MS),
                               ("last_before_stop",self.events["stop_ns"]-200*MS)]:
                self.observe(load,key,anchor,data)
        except Exception as error:
            self.events["pre_error"] = str(error)
            print("Pre-stop evidence incomplete. Continuing recovery.",error)
        time.sleep(max(0,cleanup-time.monotonic()))
        verify_files()
        require(absent("gnb") and absent("srsue") and not os.path.lexists(LOG), "Session or log appeared")
        self.mark("gnb_start")
        self.gnb = launch(SUDO+["nohup",str(GNB),"-c",str(CFG)],self.out/"gnb-console.log")
        wait_for(lambda: LOG.is_file() and not LOG.is_symlink() and
                 "E2 Setup procedure successful" in LOG.read_text(errors="replace"),25,
                 "New gNB setup unconfirmed. Check gnb-console.log and E2 capture.")
        time.sleep(1)
        gp = ue.run(["pgrep","-x","gnb"])
        require(gp.isdecimal(), "Unexpected gNB count")
        (self.out/"gnb.pid").write_text(gp+"\n")
        (self.out/"gnb.inode").write_text(str(LOG.stat().st_ino)+"\n")
        rows = self.frames("setup")
        self.new_setup = m.e2.inspect_setup(self.out/"setup.pcap")
        self.events["setup_frames"] = [int(r["frame.number"]) for r in self.new_setup]
        require(self.events["stop_ns"]<m.e2.time_ns(self.new_setup[0])<m.e2.time_ns(self.new_setup[1]),
                "Setup order inconclusive")
        detail = ue.run(["tshark","-n","-2","-r",str(self.out/"setup.pcap"),"-Y",
                         "frame.number == "+self.new_setup[1]["frame.number"],"-V"],25)
        (self.out/"response.txt").write_text(detail)
        require(rc.accepted(detail), "Function 3 unconfirmed. Do not send a control.")
        print("New E2 setup",self.events["setup_frames"],"RC function 3 accepted")
        require(absent("srsue"), "Another srsUE appeared")
        self.mark("ue_start")
        with (self.out/"srsue.log").open("xb") as log, open("/dev/tty","rb") as tty:
            self.new_ue = sp.Popen(SUDO+[str(UE),str(CONF)],stdin=tty,stdout=log,stderr=sp.STDOUT,cwd=LAB)
        rc.check_live(self.out)
        self.bind(self.out)
        self.stopping = False
        self.competing = len(m.controls(rows))!=2
        require(not self.competing, "Additional E2 controls during restart")
        self.mark("reattached")

    def post(self):
        post = Load(self.out,"post",self.core,5211,8)
        post.done()
        self.guard()
        data = m.series(post.path,self.w,post.port)
        self.observe(post,"post_before_write",data[1][0]+4000*MS,data)
        self.events["post_end_ns"] = data[1][-1]
        self.competing = len(m.controls(self.frames("no_intervening")))!=2
        require(not self.competing, "Additional E2 controls")
        restore = Load(self.out,"restored",self.core,5212,13)
        time.sleep(3)
        restore.active()
        self.competing = len(m.controls(self.frames("restore_guard")))!=2
        require(not self.competing, "Additional control before restore")
        self.send("restore")
        restore.done()
        self.guard()
        rows = m.controls(self.frames("both"))
        require(len(rows)==4, "Inspect control count")
        control = m.join(rows[2:],self.new_setup,*self.events["restore_span"])
        print("100% control",control)
        self.events["restore"] = control
        require(self.events["post_end_ns"]<control["request_ns"], "Observation overlaps restore")
        data = m.series(restore.path,self.w,restore.port)
        result = self.observe(restore,"after_restore",control["ack_ns"]+50*MS,data)
        require(result=="REFERENCE_BAND","Restoration requires review")
        self.pending = False
        print("100% restore ACK and loaded reference observed. Waiting for the E2 archive to close.")

    def run(self):
        try:
            self.restart(self.prepare())
            self.post()
        finally:
            if self.pending and not self.restore_attempted and not self.stopping and not self.competing:
                print("Early stop. Attempting one safety restore only if the bound session is unchanged.")
                self.send("restore")
        finish(self.monitor)
        rows = m.controls(self.frames("final",True))
        require(len(rows)==4, "Unexpected final E2 control count")
        for action, setup, pair in (("cap",self.setup,rows[:2]),("restore",self.new_setup,rows[2:])):
            require(m.join(pair,setup,*self.events[action+"_span"])==self.events[action], "Control join changed")
        require(abs(time.time_ns()-time.monotonic_ns()-self.clock)<10*MS,"Clock changed")
        valid = ("pre_error" not in self.events and self.events["baseline"]["band"]=="REFERENCE_BAND"
                 and all(self.events[k]["band"]=="LOW_BAND" for k in ("after_ack","last_before_stop")))
        print("=== D3 OBSERVATION ===")
        print("Pre-restart evidence qualified:", valid)
        print("Post-attachment band before restore:",self.events["post_before_write"]["band"])
        print("Interruption UNKNOWN | UE scope continuity UNESTABLISHED | No automatic divergence claim")
        self.events.update(pre_qualified=valid, interruption="UNKNOWN", scope="UNESTABLISHED",
                           final_capture_checked=True)


def archive(pilot):
    root = pilot.out
    (root/"events.json").write_text(json.dumps(pilot.events,indent=2)+"\n")
    files = []
    for f in sorted(root.rglob("*")):
        if f.is_file() and f.name not in {"previous-gnb.log","gnb-console.log","srsue.log","pilot.sha256","console.txt"}:
            files.append(str(f.relative_to(root)))
    with (root/"pilot.sha256").open("xb") as out:
        sp.run(["sha256sum",*files],cwd=root,check=True,stdout=out)
    sp.run(["sha256sum","-c","--quiet","pilot.sha256"],cwd=root,check=True)
    print(hashlib.sha256((root/"pilot.sha256").read_bytes()).hexdigest()," pilot.sha256")


def main():
    require(os.geteuid()!=0 and len(sys.argv)==3 and sys.argv[1]=="--restart-lab-pair",
            "Use the interactive wrapper as the lab user.")
    out = Path(sys.argv[2]).resolve()
    require(out.parent==BASE and out.name.startswith("r1-d3-live-"),"Unexpected evidence location")
    sys.path.insert(0,str(out/"readers"))
    import wp2
    pilot = Pilot(out,wp2)
    try:
        pilot.run()
    except (Exception,KeyboardInterrupt) as exc:
        print("STOPPED |",type(exc).__name__,str(exc))
        if pilot.pending:
            print("Restoration UNCONFIRMED. Do not repeat the trial. Preserve the evidence.")
        if pilot.stopping:
            print("Radio recovery incomplete. Check the session before any new command.")
        print("Private evidence:",out)
        (out/"partial.json").write_text(json.dumps(pilot.events,indent=2)+"\n")
        sys.exit(1)
    archive(pilot)
    print("Private evidence:",out)
    print("=== END D3 PILOT ===")
    print("Leave this terminal open. The replacement srsUE runs here. Use the free terminal for review.")
    pilot.new_ue.wait()


if __name__ == "__main__":
    main()
