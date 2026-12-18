#!/usr/bin/env python3
"""Read pinned WP2 evidence and selected local Docker metadata. No network probes."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ROLES = {"runner": "python_xapp_runner", "termination": "ric_e2term"}
RUNS = [
    ("wp2-frozen-Bpzrlj", "wp2_holdout_20261217.json",
     "05d22ec95bae18315c940f30d3592e58733b7774b60c0ae2ad07963788e0eab5"),
    ("wp2-radio-87OUWY/replication-2", "wp2_replication_20261218.json",
     "2927012ad10d749cfbc57fe0b6b85a42eb40c0cf372ef7f9929b6f9477b2c868"),
]
WRITER = "abdcd0e0eb341f255c003ebe3fb44b221d7d71eb95c0bd564293526f1c25cebe"
HEX = r"[0-9a-f]{64}"
# Return only these fields from the local Docker CLI. No full inspect output.
FORMAT = "|".join([
    "{{.State.Status}}", "{{.Image}}", '{{index .Config.Labels "com.docker.compose.project"}}',
    "{{.Config.User}}", "{{.HostConfig.Privileged}}", "{{.HostConfig.ReadonlyRootfs}}",
    "{{range .NetworkSettings.Networks}}{{.NetworkID}} {{end}}",
])


def digest(data):
    return sha256(data).hexdigest()


def verified(path, expected):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 2**20:
        raise ValueError("file unavailable or unexpected")
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError("digest mismatch")
    return data


def entry(manifest, filename):
    # A manifest never selects a path. Look up an explicit allowlisted basename.
    matches = [m[1] for line in manifest.decode().splitlines()
               if (m := re.fullmatch("(" + HEX + r")  " + re.escape(filename), line))]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous entry")
    return matches[0]


def archive(run, pins, collector):
    review = verified(run / "review.sha256", pins["review"])
    if entry(review, "freeze.sha256") != pins["freeze"]:
        raise ValueError("review points to a different freeze")
    freeze = verified(run / "freeze.sha256", pins["freeze"])
    writer = verified(run / "writer.py", entry(freeze, "writer.py"))
    script = verified(run / "collect.sh", entry(freeze, "collect.sh"))
    capture = verified(run / "capture/capture.sha256", entry(review, "capture/capture.sha256"))
    metadata = verified(run / "capture/metadata.txt", entry(capture, "metadata.txt"))
    images = {}
    for role, service in ROLES.items():
        values = re.findall(r"^/" + re.escape(service) + r" (sha256:" + HEX + r")$",
                            metadata.decode(), re.M)
        if len(values) != 1:
            raise ValueError("image record missing or ambiguous")
        images[role] = values[0]
    match = digest(writer) == WRITER and digest(script) == collector
    return {"status": "VERIFIED_SUBSET", "writer": "WP2_DIRECT" if match else "UNCLASSIFIED",
            "image_ids": images}


def inspect(role):
    # Fixed lab services on the local Unix socket only. Never use a remote context.
    env = {k: v for k, v in os.environ.items()
           if k not in ("DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_TLS_VERIFY", "DOCKER_TLS")}
    try:
        result = subprocess.run(["docker", "--host", "unix:///var/run/docker.sock",
                                 "container", "inspect", "--format", FORMAT, ROLES[role]],
                                env=env, timeout=10, capture_output=True, text=True)
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return {"status": "UNAVAILABLE"}
    if result.returncode:
        return {"status": "UNAVAILABLE"}
    fields = result.stdout.rstrip("\n").split("|")
    if len(fields) != 7:
        return {"status": "UNEXPECTED_METADATA"}
    state, image, project, user, privileged, readonly, networks = fields
    if project != "ric-m2":
        return {"status": "PROJECT_UNCONFIRMED"}
    if (not re.fullmatch("sha256:" + HEX, image)
            or {privileged, readonly} - {"true", "false"}):
        return {"status": "UNEXPECTED_METADATA"}
    declared = user.split(":")[0]
    category = ("default" if not declared else "root" if declared in ("0", "root")
                else "numeric_nonzero" if re.fullmatch(r"[1-9][0-9]*", declared)
                else "other_unresolved")
    ids = networks.split()
    return {"status": "RUNNING" if state == "running" else "NOT_RUNNING",
            "image_id": image, "user_declaration": category,
            "privileged": privileged == "true", "read_only_root": readonly == "true",
            "_networks": ids if ids and all(re.fullmatch(HEX, n) for n in ids) else []}


def compare(a, b):
    if not a or not b:
        return "UNKNOWN"
    return "SAME" if a == b else "DIFFERENT"


def summarize(runs, current):
    # Only the fixed summary is safe to print. Do not print raw Docker fields.
    lines = []
    for i, run in enumerate(runs, 1):
        lines.append(f"WP2 run {i} | {run['status']} | writer={run.get('writer', 'UNKNOWN')}")
    for role in ROLES:
        service = current[role]
        lines.append(f"{role} | {service['status']}")
        if "image_id" in service:
            lines.append(f"  configured user={service['user_declaration']} | "
                         f"privileged={service['privileged']} | read-only root={service['read_only_root']}")
        first, second = (r.get("image_ids", {}).get(role) for r in runs)
        lines.append(f"  image run1/run2={compare(first, second)} | "
                     f"run2/current={compare(second, service.get('image_id'))}")
    a, b = (current[k] for k in ROLES)
    overlap = "UNKNOWN"
    if all(c["status"] == "RUNNING" and c.get("_networks") for c in (a, b)):
        overlap = "YES" if set(a["_networks"]).intersection(b["_networks"]) else "NO"
    lines.append("Runner and termination share a recorded Docker network | " + overlap)
    lines.append("Restricted adapter, exclusive writer and credential isolation | UNVERIFIED")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="Private evidence parent")
    parser.add_argument("--local-docker", action="store_true", help="Read two lab services")
    parser.add_argument("--private-output", type=Path, help="New private JSON file for image IDs")
    args = parser.parse_args()
    runs = []
    for directory, ref, collector in RUNS:
        pins = json.loads((ROOT / "evidence" / ref).read_text())["manifest_sha256"]
        try:
            runs.append(archive(args.base / directory, pins, collector))
        except (OSError, ValueError):
            runs.append({"status": "INCOMPLETE_OR_MISMATCH"})
    current = {k: inspect(k) if args.local_docker else {"status": "NOT_REQUESTED"} for k in ROLES}
    lines = summarize(runs, current)
    for item in current.values():
        item.pop("_networks", None)
    private = dict(utc=datetime.now(timezone.utc).isoformat(), script_sha256=digest(Path(__file__).read_bytes()),
                   archive=runs, docker=current, summary=lines)
    if args.private_output:
        with os.fdopen(os.open(args.private_output, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                               0o600), "w", encoding="utf-8") as f:
            print(json.dumps(private, indent=2), file=f)
    print(*lines, sep="\n")


if __name__ == "__main__":
    main()
