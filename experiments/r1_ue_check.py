"""Check a single lab UE using five bounded tunnel pings. No quota or process changes."""
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time

LOG = Path("/tmp/gnb.log")
LIMIT = 4*1024*1024
CORE, UE = "10.45.1.1", "10.45.1.2"
NS = ["sudo","-n","ip","netns","exec","ue1"]
GRANT = re.compile(r"\bDL: ue=0 c-rnti=0x4601\b[^,\n]*\bnewtx=true\b",re.I)


def run(args, seconds=6):
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, timeout=seconds, env={**os.environ, "LC_ALL":"C"})
    if result.returncode:
        raise ValueError(" ".join(args[:4]) + " failed: " + result.stderr.strip()[:180])
    return result.stdout.strip()


def identities():
    result = []
    for name in ("gnb","srsue"):
        pid = run(["pgrep","-x",name])
        if not pid.isdecimal():
            raise ValueError("Expected one " + name)
        # Linux /proc stat field 22 distinguishes a reused PID.
        start = Path("/proc",pid,"stat").read_text().rsplit(")",1)[1].split()[19]
        result.append((pid,start))
    return result


def context(text):
    event = "unseen"
    for line in text.splitlines():
        if "UEContextSetupResponse" in line:
            event = "setup"
        if "UEContextRelease" in line or "F1 UE context removed" in line:
            event = "release"
    return event


def fresh(text):
    return sum(1 for line in text.splitlines()
               if "Slot decisions pci=1 " in line and GRANT.search(line))


def status(replies, grants, event, changed):
    if changed:
        return "CONTEXT_CHANGED"
    if replies==5 and grants and event!="release":
        return "DELIVERY_OBSERVED"
    if replies==0 and grants==0 and event=="release":
        return "RELEASE_WITHOUT_DELIVERY"
    return "INCONCLUSIVE"


def probe():
    processes = identities()
    core_pid = run(["docker","inspect","--format","{{.State.Pid}}","open5gs_5gc"])
    if not core_pid.isdecimal() or int(core_pid)<=1:
        raise ValueError("Open5GS unavailable")
    route = run(["sudo","-n","nsenter","-t",core_pid,"-n","ip","-4","route","get",UE,"from",CORE])
    if " dev ogstun " not in route+" ":
        raise ValueError("Unexpected core route")
    print("Core path via ogstun confirmed.")
    address = run(NS+["ip","-o","-4","addr","show","dev","tun_srsue"])
    local = run(NS+["ip","-4","route","get",CORE,"from",UE])
    if "inet "+UE+"/" not in address or " dev tun_srsue " not in local+" ":
        raise ValueError("Unexpected UE address or route")
    print("UE path via tun_srsue confirmed.")
    if not stat.S_ISREG(LOG.lstat().st_mode):
        raise ValueError("Expected a regular gNB log")
    with open(LOG,"rb",opener=lambda path,flags: os.open(path,flags|os.O_NOFOLLOW)) as f:
        before = os.fstat(f.fileno())
        f.seek(max(0,before.st_size-LIMIT))
        tail = f.read(min(before.st_size,LIMIT)).decode(errors="replace")
        print("Latest context event before pings:",context(tail))
        ping = subprocess.run(NS+["ping","-n","-I","tun_srsue","-i","0.3","-c","5","-W","2",CORE],
                              capture_output=True, text=True, timeout=12)
        print(ping.stdout.strip())
        replies = {int(x) for x in re.findall(r"bytes from 10\.45\.1\.1: icmp_seq=(\d+)",ping.stdout)}
        if ping.returncode not in (0,1) or "5 packets transmitted" not in ping.stdout:
            raise ValueError("Incomplete tunnel check " + ping.stderr.strip()[:180])
        time.sleep(2)
        after = LOG.lstat()
        if (not os.path.samestat(before,after) or not 0 <= after.st_size-before.st_size <= LIMIT
                or identities()!=processes):
            raise ValueError("Process or log changed, or log slice exceeds 4 MiB")
        f.seek(before.st_size)
        block = f.read(after.st_size-before.st_size)
        if len(block)!=after.st_size-before.st_size:
            raise ValueError("Incomplete log slice")
    data = block.decode(errors="replace")
    event = context(data)
    grants = fresh(data)
    result = status(len(replies),grants,context(tail),event!="unseen")
    return dict(outcome=result,replies=len(replies),fresh_grant_lines=grants,
                fresh_log_bytes=len(block),prior_context=context(tail),new_context=event)


if __name__=="__main__":
    try:
        report = probe()
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        report = dict(outcome="INCONCLUSIVE",detail=str(exc))
    print(json.dumps(report,sort_keys=True))
    print("No quota requests or service changes. This check cannot establish quota persistence.")
    if report["outcome"]=="INCONCLUSIVE":
        sys.exit(2)
