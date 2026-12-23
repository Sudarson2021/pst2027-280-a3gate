"""Opt-in local check for the two known ric-m2 services. Keep only categorical data."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

# Fixed container names and their respective Compose service labels.
ROLES = {"runner": ("python_xapp_runner","python_xapp_runner"),
         "termination": ("ric_e2term","e2term")}
LOCAL = ["docker","--host","unix:///var/run/docker.sock","container"]
SELECT = "|".join(('{{index .Config.Labels "com.docker.compose.project"}}',
                   '{{index .Config.Labels "com.docker.compose.service"}}',
                   "{{.Id}}","{{.State.Status}}","{{.State.StartedAt}}","{{.RestartCount}}",
                   "{{.HostConfig.Privileged}}","{{.HostConfig.ReadonlyRootfs}}"))


def query(*args):
    env = {k:v for k,v in os.environ.items() if not k.startswith("DOCKER_")}
    env["LC_ALL"] = "C"
    result = subprocess.run(LOCAL+list(args), capture_output=True, timeout=10,
                            text=True, check=True, env=env)
    return result.stdout.strip()


def account_set(text):
    lines = [s.split() for s in text.splitlines()]
    if not lines or lines[0] not in (["PID","EUID"],["PID","UID"]) or len(lines)<2:
        raise ValueError("Missing numeric account sample")
    pids, uids = set(),set()
    for pair in lines[1:]:
        if len(pair)!=2 or not all(re.fullmatch("[0-9]{1,10}",v) for v in pair):
            raise ValueError("Unexpected process columns")
        pid,uid = map(int,pair)
        if pid == 0 or pid in pids or uid >= 2**32-1:
            raise ValueError("Process sample")
        pids.add(pid)
        uids.add(uid)
    return uids


def inspect(role):
    name, service = ROLES[role]
    line = query("inspect","--format",SELECT,name)
    parts = line.split("|")
    if len(parts)!=8 or parts[:2]!=["ric-m2",service]:
        return None
    _,_,cid,state,start,count,priv,ro = parts
    if (not re.fullmatch("[0-9a-f]{64}",cid) or not start or not count.isdecimal()
            or state!="running" or {priv,ro}-{"true","false"}):
        return None
    return cid,start,count,priv,ro


def observe():
    # A container restart or a change of service invalidates the comparison.
    roles = {k:{"status":"UNAVAILABLE"} for k in ROLES}
    before, accounts = {}, {}
    for key in ROLES:
        try:
            before[key] = inspect(key)
            if before[key] is None:
                roles[key]["status"] = "RUNNING_ROLE_UNCONFIRMED"
                continue
            accounts[key] = account_set(query("top",before[key][0],"-eo","pid,euid"))
        except (ValueError, OSError, subprocess.SubprocessError):
            continue
    valid = {}
    for key, ids in accounts.items():
        try:
            if inspect(key)!=before[key]:
                roles[key]["status"] = "CHANGED_OR_UNCONFIRMED"
                continue
        except (ValueError, OSError, subprocess.SubprocessError):
            continue
        valid[key] = ids
        roles[key] = dict(status="OBSERVED", privileged=before[key][3]=="true",
                          read_only_root=before[key][4]=="true", euid_zero_seen=0 in ids,
                          distinct_euid_count=len(ids))
    overlap = "UNKNOWN"
    if len(valid)==2:
        overlap = "YES" if valid["runner"] & valid["termination"] else "NO"
    return dict(roles=roles, daemon_view_euid_overlap=overlap, writer_identity="UNVERIFIED",
                restricted_adapter="UNVERIFIED", exclusive_writer="UNVERIFIED",
                credential_isolation="UNVERIFIED")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--local-roles",type=Path,required=True,metavar="OUTPUT")
    args = p.parse_args()
    with args.local_roles.open("x") as out:
        report = observe()
        print(json.dumps(report,indent=2),file=out)
    print(json.dumps(report,indent=2))
    print("Current service samples only. No historical writer identity or authority inferred.")
