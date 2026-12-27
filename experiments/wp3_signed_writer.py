"""Disposable recording worker for the WP3 synthetic signed receipt test."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_byte_writer as w

m = w.m
TICK = 1001  # fixed logical time, not a host timestamp


def key_id(public):
    return public.public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def signed_input(domain, value):
    return bytes.fromhex(m.digest(domain, value))


def assignment(raw, worker_id):
    return {"worker": worker_id, "frame_sha256": sha256(raw).hexdigest()}


def statement(ticket):
    return {"ticket": ticket, "result": "RECORDED", "logical_ms": TICK}


def authentic(key, domain, data, signature):
    if type(signature) is not str or len(signature) != 128:
        return False
    try:
        sig = bytes.fromhex(signature)
        if sig.hex() != signature:
            return False
        key.verify(sig, signed_input(domain, data))
        return True
    except (ValueError, InvalidSignature):
        return False


def record_assigned(db, public, signer, ticket, raw, *, stage=None):
    if type(ticket) is not dict or set(ticket) != {"assignment", "signature"}:
        return "FORMAT"
    job = ticket["assignment"]
    if not authentic(public["gate"], "writer-assignment-v1", job, ticket["signature"]):
        return "GATE"
    if type(job) is not dict or job.keys() != {"worker", "frame_sha256"}:
        return "FORMAT"
    worker = key_id(signer.public_key())
    if job["worker"] != worker:
        return "WRITER"
    if job != assignment(raw, worker):
        return "FRAME"
    try:
        chain, token, header, body = w.parse(raw)
    except (ValueError, RecursionError):
        return "FORMAT"
    return w.record(db, public, chain, token, header, body, lambda: TICK, stage=stage)


def attempt(db, public, signer, ticket, raw):
    result = record_assigned(db, public, signer, ticket, raw)
    if result != "RECORDED":
        return result, None
    # record() commits before returning. Loss of this response leaves an evidence gap.
    return result, signer.sign(signed_input("writer-receipt-v1", statement(ticket))).hex()


def worker():
    keys = json.loads(Path("registry.json").read_bytes(), object_pairs_hook=w.handoff.unique)
    if set(keys) != set(w.handoff.ACTORS) or len(set(keys.values())) != len(keys):
        raise ValueError("Fixture registry")
    registry = {n: Ed25519PublicKey.from_public_bytes(bytes.fromhex(k)) for n,k in keys.items()}
    private = Ed25519PrivateKey.generate()
    print(key_id(private.public_key()), flush=True)
    # One supervised pipe, a finite batch of locally generated test inputs.
    jobs = json.loads(sys.stdin.buffer.read(300000), object_pairs_hook=w.handoff.unique)
    with closing(m.pilot.open_db("state.db")) as db:
        for ticket, frame in jobs:
            print(json.dumps(attempt(db, registry, private, ticket, bytes.fromhex(frame))))


if __name__ == "__main__":
    if sys.argv[1:] != ["--local-fixture"]:
        raise SystemExit("Use wp3_signed_link.py")
    worker()
