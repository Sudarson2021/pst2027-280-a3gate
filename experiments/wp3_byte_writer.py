"""Recording-only worker. No encoder, transport, radio interface or signing inputs."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_handoff as handoff

m = handoff.m
LIMIT = 16384
LENGTHS = struct.Struct("!III")


def frame(events, header, body):
    bundle = handoff.encode(events).encode("ascii")
    return LENGTHS.pack(len(bundle), len(header), len(body)) + bundle + header + body


def parse(raw):
    if not LENGTHS.size <= len(raw) <= LIMIT:
        raise ValueError("size")
    n, h, b = LENGTHS.unpack_from(raw)
    end = LENGTHS.size + n
    if not min(n, h, b) or end + h + b != len(raw):
        raise ValueError("framing")
    chain, token = handoff.decode(raw[LENGTHS.size:end].decode("ascii"))
    return chain, token, raw[end:end+h], raw[end+h:]


def fingerprints(header, body):
    return [sha256(part).hexdigest() for part in (header, body)]


def record(db, public, chain, token, header, body, clock, *, stage=None):
    """Compare the actual pair of byte strings under the same lock as receipt insertion."""
    db.execute("BEGIN IMMEDIATE")
    try:
        now = clock()
        cap = m.verify(public, token, "capability")
        m.require(cap["issued"] <= now < cap["expires"] <= cap["issued"] + m.TTL, "CAP_TIME")
        candidate, cmd = m.validate(public, chain, now)
        m.require(cmd["target"] == "cell-A", "SCOPE")
        m.require((cap["candidate"], cap["approval"]) == (candidate, chain[3].key()), "BINDING")
        nonce, target = cap["nonce"], cmd["target"]
        row = db.execute("""SELECT t.status,t.version,t.policy,t.valid_until,r.candidate,
                                  a.token_id,a.header,a.body
                           FROM targets t JOIN owner o ON o.target=t.name
                           JOIN reservations r ON r.nonce=o.nonce AND r.target=o.target
                           JOIN approved_bytes a ON a.nonce=r.nonce
                           WHERE t.name=? AND o.nonce=?""", (target, nonce)).fetchone()
        m.require(row is not None, "OWNER")
        status, version, policy, until, root, token_id, expected_header, expected_body = row
        m.require(root == candidate, "CANDIDATE")
        m.require(token_id == token.key(), "CAPABILITY")
        m.require(status == "PENDING", "STATE")
        m.require((version, policy) == (cmd["version"], cmd["policy"]), "VERSION")
        m.require(now < until, "LEASE")
        m.require(header == expected_header, "HEADER")
        m.require(body == expected_body, "MESSAGE")
        m.require(not db.execute("SELECT 1 FROM byte_receipt WHERE nonce=?", (nonce,)).fetchone(),
                  "ALREADY_RECORDED")
        # Write the two received buffers, never a copy fetched from the approved row.
        db.execute("INSERT INTO byte_receipt VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (nonce, target, version, policy, candidate, cap["approval"], token.key(),
                    cmd["quota"], header, body))
        if stage is not None:
            # Trusted fixture callback. It may insert evidence in this transaction.
            stage(db, nonce)
        db.commit()
        return "RECORDED"
    except m.Denied as exc:
        return str(exc)
    finally:
        if db.in_transaction:
            db.rollback()


def worker(tick):
    raw = sys.stdin.buffer.read(LIMIT + 1)
    try:
        chain, cap, header, body = parse(raw)
    except (ValueError, RecursionError):
        return {"result": "FORMAT", "received": None}
    registry = json.loads(Path("registry.json").read_bytes(), object_pairs_hook=handoff.unique)
    if set(registry) != set(handoff.ACTORS):
        raise ValueError("registry")
    public = {actor: handoff.Ed25519PublicKey.from_public_bytes(bytes.fromhex(key))
              for actor, key in registry.items()}
    with closing(m.pilot.open_db("state.db")) as db:
        result = record(db, public, chain, cap, header, body, lambda: tick)
    return {"result": result, "received": fingerprints(header, body)}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--fixture-worker":
        raise SystemExit("Run wp3_byte_handoff.py")
    print(json.dumps(worker(int(sys.argv[2]))))
