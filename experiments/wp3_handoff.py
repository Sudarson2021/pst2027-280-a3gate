#!/usr/bin/env python3
"""Offline WP3 handoff experiment. No service, network or radio interface.

The trusted harness issues synthetic signed bundles. A new Python interpreter
opens a temporary registry of public keys and records local SQLite receipts.
The fixture is deliberately limited to cell-A and a logical clock.
"""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

HERE = Path(__file__).resolve().parent
PIN = "985f962d82ade7ff1bdfa7dee4bb2afe62be120d8d1c19ca2789b8eef22104c9"
if sha256((HERE / "wp3_release_fixture.py").read_bytes()).hexdigest() != PIN:
    raise SystemExit("Unexpected receipt fixture")
sys.path.insert(0, str(HERE))
import wp3_release_fixture as f

m = f.m
ACTORS = ("sensor", "planner", "critic", "human", "gate")
EXIT = {"after_reserve": 81, "after_record": 82}


def encode(events):
    return json.dumps([[e.kind, e.actor, e.data, e.signature.hex()] for e in events])


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def decode(wire):
    items = json.loads(wire, object_pairs_hook=unique)
    if type(items) is not list or len(items) != 5:
        raise ValueError("bundle length")
    events = []
    for item in items:
        if type(item) is not list or len(item) != 4:
            raise ValueError("event length")
        kind, actor, data, sig = item
        if (type(kind) is not str or type(actor) is not str or type(data) is not dict
                or type(sig) is not str or len(sig) != 128 or bytes.fromhex(sig).hex() != sig):
            raise ValueError("event format")
        events.append(m.Event(kind, actor, data, bytes.fromhex(sig)))
    return events[:-1], events[-1]


def handoff(db, public, wire, start, finish, fault=None):
    try:
        chain, token = decode(wire)
    except (ValueError, RecursionError):
        return "FORMAT"
    try:
        # The harness supplies clock readings separately from the request.
        _, cmd = m.validate(public, chain, start)
        m.require(cmd["target"] == "cell-A", "SCOPE")
        reason = m.reserve(db, public, chain, token, lambda: start)
    except m.Denied as e:
        return str(e)
    f.check(reason == "RESERVED", reason)
    if fault == "after_reserve":
        os._exit(EXIT[fault])
    result = f.record(db, public, chain, token, lambda: finish)
    if fault == "after_record" and result == "RECORDED":
        os._exit(EXIT[fault])
    return result


def worker(mode, start, finish):
    f.check(mode in {"normal", "recover", *EXIT} and int(finish) >= int(start), "worker inputs")
    registry = json.loads(Path("registry.json").read_text(), object_pairs_hook=unique)
    f.check(set(registry) == set(ACTORS), "registry roles")
    public = {a: Ed25519PublicKey.from_public_bytes(bytes.fromhex(k))
              for a, k in registry.items()}
    with closing(m.pilot.open_db("state.db")) as db:
        if mode == "recover":
            # Only the supervisor invokes this after a known interrupted session.
            db.execute("BEGIN IMMEDIATE")
            n = db.execute("UPDATE targets SET status='UNKNOWN' "
                           "WHERE name='cell-A' AND status='PENDING'").rowcount
            db.commit()
            return "UNKNOWN" if n else "UNCHANGED"
        wire = sys.stdin.buffer.read(16385)
        if len(wire) > 16384:
            return "FORMAT"
        return handoff(db, public, wire, int(start), int(finish), mode)


def launch(directory, mode, wire, start, finish):
    # The only inherited handles are standard streams. No harness environment
    # or private keys are needed by the freshly executed interpreter.
    p = subprocess.run([sys.executable, "-IB", str(HERE / "wp3_handoff.py"),
                        "--fixture-worker", mode, str(start), str(finish)],
                       env={"LC_ALL": "C"}, close_fds=True, cwd=directory,
                       input=wire, capture_output=True, text=True, timeout=20)
    if mode in EXIT:
        f.check(p.returncode == EXIT[mode] and not p.stdout and not p.stderr,
                f"unexpected worker exit in {mode}: {p.returncode}")
        return f"EXIT_{p.returncode}"
    p.check_returncode()
    return p.stdout.strip()


def exercise(root):
    keys = {a: m.pilot.binding.Ed25519PrivateKey.generate() for a in ACTORS}
    public = {a: key.public_key() for a, key in keys.items()}
    registry = {a: k.public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
                for a, k in public.items()}

    def bundle(nonce, **params):
        chain = m.chain_for(keys, **params)
        cap = m.issue(public, {"gate": keys["gate"]}, chain, 1000, nonce)
        return chain + (cap,)

    original = bundle("N1")
    fresh = bundle("N2", run="run-B", quota=35)
    signed = encode(original)
    other = encode(fresh)
    damaged = encode(original[:-1] + (replace(original[-1], signature=bytes(64)),))
    changed = encode(fresh[:-1] + original[-1:])
    outside = encode(bundle("N3", target="cell-B"))
    rows = []

    def new(label):
        folder = root / label
        folder.mkdir(mode=0o700)
        (folder / "registry.json").write_text(json.dumps(registry))
        (folder / "registry.json").chmod(0o400)
        f.initialize(folder / "state.db")
        return folder

    def step(case, wire, expected, state, receipts, mode="normal", start=1000, finish=1001):
        reason = launch(folder, mode, wire, start, finish)
        with closing(m.pilot.open_db(folder / "state.db")) as db:
            f.check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], case)
            targets, ledger, owner, sink = f.snapshot(db)
        wanted = [("cell-A", state, 1, m.POLICY, 1200),
                  ("cell-B", "VERIFIED", 1, m.POLICY, 1200)]
        reserved = state != "VERIFIED"
        f.check(reason == expected and targets == wanted, f"{case}: {reason}, {targets}")
        f.check(ledger == ([("N1", m.root(*original[:3]), "cell-A")] if reserved else [])
                and owner == ([("cell-A", "N1")] if reserved else [])
                and sink == ([("N1", "cell-A", 20)] if receipts else []), case)
        rows.append(dict(scenario=folder.name, case=case, expected=expected,
                         observed=reason, state=state, receipts=len(sink)))

    folder = new("admission")
    step("missing_capability", encode(original[:-1]), "FORMAT", "VERIFIED", 0)
    step("damaged_signature", damaged, "SIGNATURE", "VERIFIED", 0)
    step("different_candidate", changed, "CAP_BINDING", "VERIFIED", 0)
    step("signed_other_target", outside, "SCOPE", "VERIFIED", 0)
    step("expired_at_entry", signed, "CAP_TIME", "VERIFIED", 0, start=1050, finish=1050)
    step("last_valid_tick", signed, "RECORDED", "PENDING", 1, finish=1049)
    step("repeat", signed, "NONCE_USED", "PENDING", 1, start=1049, finish=1049)
    step("other_while_pending", other, "STATE_BLOCKED", "PENDING", 1, start=1049, finish=1049)

    folder = new("expiry")
    step("expires_before_recording", signed, "CAP_TIME", "PENDING", 0, finish=1050)
    for fault, count in (("after_reserve", 0), ("after_record", 1)):
        folder = new(fault)
        step("terminate", signed, "EXIT_" + str(EXIT[fault]), "PENDING", count, fault)
        step("restart", "", "UNKNOWN", "UNKNOWN", count, "recover")
        step("repeat_recovery", "", "UNCHANGED", "UNKNOWN", count, "recover")
        step("replay", signed, "NONCE_USED", "UNKNOWN", count, start=1002, finish=1003)
        step("new_while_unknown", other, "STATE_BLOCKED", "UNKNOWN", count, start=1002, finish=1003)
    return rows


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--fixture-worker":
        print(worker(*sys.argv[2:]))
    elif len(sys.argv) == 1:
        with TemporaryDirectory(prefix="wp3-handoff-") as name:
            checks = exercise(Path(name))
        print(json.dumps(dict(scope="Offline same-user Python workers, logical clock, SQLite only",
                              script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                              receipt_fixture_sha256=PIN, checks=checks, passed=len(checks)), indent=2))
    else:
        raise SystemExit("Run without arguments")
