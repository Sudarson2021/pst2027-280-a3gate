#!/usr/bin/env python3
"""Test named marker access after exec. This is a disposable Linux fixture only."""
import errno
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROLES = ("orchestrator", "planner", "critic", "gate", "adapter", "observer", "recovery")
MARKERS = ("issue", "write", "observe", "reconcile")
ALLOWED = {("gate", "issue"), ("adapter", "write"), ("observer", "observe"),
           ("recovery", "reconcile")}
ARMS = ("baseline", "empty", "scoped")


def score(arm, matrix):
    if arm not in ARMS or set(matrix) != set(ROLES):
        raise ValueError("incomplete roles")
    reads, writes = set(), set()
    for role, row in matrix.items():
        if not re.fullmatch("[AD]{8}", row):
            raise ValueError("inconclusive response")
        for i, name in enumerate(MARKERS):
            if row[2*i] == "A":
                reads.add((role, name))
            if row[2*i+1] == "A":
                writes.add((role, name))
    pairs = {(r, m) for r in ROLES for m in MARKERS}
    expected_reads = {"baseline": pairs, "empty": set(), "scoped": ALLOWED}[arm]
    expected_writes = pairs if arm == "baseline" else set()
    return dict(read_ok=len(reads), read_denied=len(pairs-reads),
                write_open_ok=len(writes), write_open_denied=len(pairs-writes),
                exact=reads == expected_reads and writes == expected_writes)


def call(binary, folder, *args):
    p = subprocess.run([str(binary), *args], cwd=folder, close_fds=True,
                       stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       env={"LC_ALL": "C"}, timeout=10)
    if p.returncode or p.stderr:
        raise RuntimeError("worker failed " + str(p.returncode) + " " + p.stdout.strip()[:32])
    return p.stdout.strip()


def evaluate(binary, folder, run=call):
    report = dict(status="INCOMPLETE", columns=MARKERS, arms={})
    markers = [folder / (name + ".marker") for name in MARKERS]
    for path in markers:
        with path.open("xb") as f:
            f.write(path.name.encode())
        path.chmod(0o600)
    try:
        abi = run(binary, folder, "abi")
        if re.fullmatch(r"unavailable [0-9]+", abi):
            report["unavailable"] = errno.errorcode.get(int(abi.split()[1]), "OTHER")
        elif re.fullmatch(r"abi [1-9][0-9]*", abi):
            report["abi"] = int(abi.split()[1])
        else:
            raise ValueError("unrecognised ABI response")
        for arm in ARMS:
            if arm != "baseline" and "abi" not in report:
                break
            matrix = {role: run(binary, folder, arm, role) for role in ROLES}
            counts = score(arm, matrix)
            report["arms"][arm] = dict(matrix=matrix, counts=counts)
            if not counts["exact"]:
                report["status"] = "MISMATCH"
                break
        else:
            report["status"] = "MATCH"
        if any(p.read_bytes() != p.name.encode() for p in markers):
            report["status"] = "MISMATCH"
            report["error"] = "marker changed"
    except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        report["error"] = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else type(exc).__name__
    return report


if __name__ == "__main__":
    if len(sys.argv) != 2 or os.geteuid() == 0:
        raise SystemExit("Use the unprivileged reproduction wrapper")
    binary = Path(sys.argv[1]).resolve(strict=True)
    with TemporaryDirectory(prefix="wp3-named-") as tmp:
        print(json.dumps(evaluate(binary, Path(tmp)), indent=2))
