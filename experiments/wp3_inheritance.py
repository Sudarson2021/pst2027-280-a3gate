#!/usr/bin/env python3
"""Offline Linux test of explicit descriptor inheritance with four disposable markers.

The launcher creates all inputs. No service access, external keys or environment
configuration. A proof in this experiment means possession of a test marker only.
"""
from contextlib import ExitStack
import fcntl
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory

ROLES = ("orchestrator", "planner", "critic", "gate", "adapter", "observer", "recovery")
MARKERS = ("issue", "write", "observe", "reconcile")
# Independent of the positional mapping used to launch workers.
ALLOWED = {("gate", "issue"), ("adapter", "write"),
           ("observer", "observe"), ("recovery", "reconcile")}
ARMS = ("shared", "empty", "scoped")

# Standalone child. The supervisor supplies only its four fixture slots and
# a random challenge. Reject unexpected objects before reading any bytes.
CHILD = r"""
import errno, fcntl, hmac, json, os, stat, sys
slots, challenge = json.load(sys.stdin)
reply = []
for fd, dev, inode in slots:
    try:
        info = os.fstat(fd)
    except OSError as exc:
        if exc.errno != errno.EBADF:
            raise
        reply.append(None)
        continue
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 0 or
        (info.st_dev, info.st_ino) != (dev, inode) or info.st_size != 32 or
        fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE != os.O_RDONLY):
        raise RuntimeError("unexpected fixture slot")
    data = os.pread(fd, 32, 0)
    if len(data) != 32:
        raise RuntimeError("incomplete marker")
    reply.append(hmac.digest(data, bytes.fromhex(challenge), 'sha256').hex())
print(json.dumps(reply))
"""


def provision(root, stack):
    slots, markers = [], []
    for i in range(len(MARKERS)):
        marker = secrets.token_bytes(32)
        path = root / f"temporary-{i}"
        with path.open("xb") as out:
            out.write(marker)
        with path.open("rb") as inp:
            path.unlink()
            fd = fcntl.fcntl(inp, fcntl.F_DUPFD_CLOEXEC, 32)
            stack.callback(os.close, fd)
        info = os.fstat(fd)
        if info.st_nlink or os.get_inheritable(fd):
            raise RuntimeError("fixture setup failed")
        slots.append((fd, info.st_dev, info.st_ino))
        markers.append(marker)
    return slots, markers


def verify(reply, markers, challenge):
    if type(reply) is not list or len(reply) != len(MARKERS):
        raise ValueError("missing worker results")
    decisions = []
    for value, marker in zip(reply, markers, strict=True):
        if value is None:
            decisions.append("closed")
        else:
            expected = hmac.digest(marker, challenge, "sha256").hex()
            if not isinstance(value, str) or not hmac.compare_digest(value, expected):
                raise ValueError("invalid fixture proof")
            decisions.append("proof")
    return decisions


def measure(root, slots, markers, indices):
    challenge = secrets.token_bytes(32)
    result = subprocess.run(
        [sys.executable, "-IBS", "-c", CHILD], cwd=root, env={"LC_ALL": "C"},
        input=json.dumps([slots, challenge.hex()]), text=True, capture_output=True,
        pass_fds=tuple(slots[i][0] for i in indices), close_fds=True, timeout=15, check=True)
    return verify(json.loads(result.stdout), markers, challenge)


def score(matrix):
    if set(matrix) != set(ROLES):
        raise ValueError("incomplete role set")
    seen = set()
    for role, row in matrix.items():
        if len(row) != len(MARKERS) or not set(row) <= {"closed", "proof"}:
            raise ValueError("unexpected decision")
        seen.update((role, key) for key, value in zip(MARKERS, row) if value == "proof")
    return dict(proofs=len(seen), closed=len(ROLES)*len(MARKERS)-len(seen),
                extra=len(seen-ALLOWED), missing=len(ALLOWED-seen))


def experiment(root):
    # Controls and scoped workers use exactly the same disposable objects.
    grants = {"gate": [0], "adapter": [1], "observer": [2], "recovery": [3]}
    reports = {}
    with ExitStack() as stack:
        slots, markers = provision(root, stack)
        for arm in ARMS:
            matrix = {}
            for role in ROLES:
                indices = {"shared": range(4), "empty": [], "scoped": grants.get(role, [])}[arm]
                matrix[role] = measure(root, slots, markers, indices)
            reports[arm] = dict(matrix=matrix, counts=score(matrix))
    return reports


def matched(reports):
    expected = {"shared": (28, 0, 24, 0), "empty": (0, 28, 0, 4), "scoped": (4, 24, 0, 0)}
    return set(reports) == set(ARMS) and all(
        score(reports[arm]["matrix"]) == reports[arm]["counts"] ==
        dict(zip(("proofs", "closed", "extra", "missing"), expected[arm]))
        for arm in ARMS)


if __name__ == "__main__":
    if sys.platform != "linux" or len(sys.argv) != 1:
        raise SystemExit("Run on Linux without arguments")
    with TemporaryDirectory(prefix="wp3-markers-") as folder:
        arms = experiment(Path(folder))
    ok = matched(arms)
    print(json.dumps(dict(scope="Linux same-account inheritance of synthetic markers only",
                          script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                          columns=MARKERS, arms=arms, matched=ok), indent=2))
    if not ok:
        raise SystemExit("Observed matrix differs from the specified controls or role policy")
