"""Read service labels and state in the local ric-m2 project. No container execution."""
from collections import Counter
from datetime import datetime, timezone
import json
import os
import re
import subprocess

COMMAND = ["docker", "--host", "unix:///var/run/docker.sock", "container", "ls",
           "--all", "--filter", "label=com.docker.compose.project=ric-m2",
           "--format", '{{.Label "com.docker.compose.service"}}|{{.State}}']


def summarize(lines):
    counts = Counter()
    for line in lines:
        fields = line.split("|")
        if (len(fields) != 2 or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", fields[0])
                or fields[1] not in {"created","running","paused","restarting","removing","exited","dead"}):
            return {"status": "UNRECOGNISED_METADATA", "services": []}
        counts[tuple(fields)] += 1
    return {"status": "OBSERVED" if counts else "PROJECT_NOT_SEEN",
            "services": [dict(service=k, state=s, count=n) for (k,s),n in sorted(counts.items())]}


def snapshot():
    env = {k:v for k,v in os.environ.items() if not k.startswith("DOCKER_")}
    try:
        r = subprocess.run(COMMAND, capture_output=True, text=True, env=env, timeout=10)
        if r.returncode == 0:
            return summarize(r.stdout.splitlines())
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        pass
    return {"status":"UNAVAILABLE", "services":[]}


if __name__ == "__main__":
    report = snapshot()
    report.update(utc=datetime.now(timezone.utc).isoformat(), approved_second_writer="UNVERIFIED")
    print("=== LOCAL D2 SERVICE CHECK ===")
    print("ric-m2", report["status"])
    for row in report["services"]:
        print(row["service"], row["state"], row["count"])
    print("Second approved writer UNVERIFIED. Service labels cannot establish authority or attribution.")
    with open("services.json", "x") as f:
        print(json.dumps(report, indent=2), file=f)
