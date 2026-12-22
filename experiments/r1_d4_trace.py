"""Synthetic approval through checked Format 1 output to local reservation. No transport."""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d4_codec as codec
import r1_d4_message as message
import wp3_monitor as m

E = HERE.parent / "evidence"
REPORT = E / "r1_d4_trace_20261222.json"
ALLOWED = (20, 35, 50, 75, 100)
CODEC_PIN = "f6361d5ad1a959c9782d086834897a22065224fef9fdaf0479f7d8e582e268b7"
check = codec.require


def cases():
    # Expected first stop is specified separately from the monitor and codec.
    grid = ALLOWED + (101,)
    for signed, proposed in product(grid, repeat=2):
        want = "POLICY" if proposed == 101 else (
            "APPROVAL_BINDING" if signed != proposed else "RESERVED")
        yield signed, proposed, None, None, want
    for q in (-1, 0, 19, 99):
        yield q, q, None, None, "SCHEMA" if q == -1 else "POLICY"
    for q, other in zip(ALLOWED, ALLOWED[1:] + ALLOWED[:1]):
        yield q, q, None, other, "OUTPUT_MISMATCH"
    # The helper alone would map a substituted 101 back to the approved 100.
    yield 100, 100, 101, None, "INPUT_MISMATCH"


def archived():
    raw = codec.REFERENCE.read_bytes()
    check(sha256(raw).hexdigest() == CODEC_PIN, "Codec record")
    return json.loads(raw)


def lookup(doc, q):
    row = doc["sweep"][q+1]
    check(row[0] == q, "Archive order")
    return dict(header_sha256=doc["header_sha256"], ratios=row[1:4],
                message_bytes=row[4], message_sha256=row[5])


def encode(objects, q):
    header, body, ratios = codec.exercise(*objects, [0, q, 0])
    return dict(header_sha256=sha256(header).hexdigest(), ratios=ratios,
                message_bytes=len(body), message_sha256=sha256(body).hexdigest())


def matches(output, approved, header):
    size, digest = message.reference(approved)
    return (output["header_sha256"] == header and output["message_bytes"] == size
            and output["message_sha256"] == digest and output["ratios"] == [0, approved, 0]
            and all(type(x) is int for x in output["ratios"]))


def actors():
    keys = {role: m.pilot.binding.Ed25519PrivateKey.generate()
            for role in ("sensor", "planner", "critic", "human", "gate")}
    return keys, {actor: key.public_key() for actor, key in keys.items()}


def trial(path, actors, signed, proposed, offered, pack, header):
    keys, public = actors
    approval = m.chain_for(keys, quota=signed)[3]
    chain = (*m.chain_for(keys, quota=proposed)[:3], approval)
    root = m.root(*chain[:3])
    nonce = "trace"
    m.pilot.initialize(path)
    output = adapter_input = token = None
    with closing(m.pilot.open_db(path)) as db:
        db.execute("ALTER TABLE targets ADD COLUMN policy TEXT DEFAULT 'human-policy-v1'")
        db.execute("ALTER TABLE targets ADD COLUMN valid_until INTEGER DEFAULT 1200")
        try:
            cap = m.issue(public, {"gate": keys["gate"]}, chain, m.NOW, nonce)
            token = cap.key()
            quota = chain[1].data["quota"]
            adapter_input = quota if offered is None else offered
            if type(adapter_input) is not int or adapter_input != quota:
                result = "INPUT_MISMATCH"
            else:
                output = pack(adapter_input)
                if matches(output, quota, header):
                    result = m.reserve(db, public, chain, cap, lambda: m.NOW)
                else:
                    result = "OUTPUT_MISMATCH"
        except m.Denied as exc:
            result = str(exc)
    with closing(m.pilot.open_db(path)) as db:
        state, = db.execute("SELECT status FROM targets WHERE name='cell-A'").fetchone()
        ledger = db.execute("SELECT nonce,candidate,target FROM reservations").fetchall()
    reserved = result == "RESERVED"
    check(state == ("PENDING" if reserved else "VERIFIED"), "Reopened target")
    check(ledger == ([(nonce, root, "cell-A")] if reserved else []), "Reopened ledger")
    return dict(signed_max=signed, proposed_max=proposed, proposal_id=chain[1].key(),
                candidate_id=root, approved_candidate_id=approval.data["candidate"],
                approval_id=approval.key(), capability_id=token, adapter_input=adapter_input,
                output=output, result=result, reopened_state=state, reservations=len(ledger))


def run(lib=None):
    doc = archived()
    keys = actors()
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        if lib is None:
            def pack(q):
                return lookup(doc, q)
        else:
            check({k: version(k) for k in doc["packages"]} == doc["packages"], "Codec versions")
            objects = codec.setup(lib, tmp)
            def pack(q):
                return encode(objects, q)
        rows = []
        outputs = {}
        for i, (signed, proposed, offered, replacement, expected) in enumerate(cases()):
            calls = []

            def adapter(q):
                calls.append(q)
                current = pack(q)
                check(current == lookup(doc, q), "Unmodified output")
                # Model an output mix-up with a different, previously checked result.
                return current if replacement is None else outputs[replacement]

            row = trial(tmp / f"{i}.sqlite", keys, signed, proposed, offered, adapter, doc["header_sha256"])
            check(row["result"] == expected, f"Unexpected result in case {i+1}")
            encoded = expected in ("RESERVED", "OUTPUT_MISMATCH")
            issued = encoded or expected == "INPUT_MISMATCH"
            check((row["capability_id"] is not None) == issued, "Issuance")
            check((row["candidate_id"] == row["approved_candidate_id"]) == (signed == proposed),
                  "Candidate identity")
            want_input = (proposed if offered is None else offered) if issued else None
            check(row["adapter_input"] == want_input, "Adapter input")
            check(calls == ([proposed] if encoded else []), "Codec call order")
            effective = proposed if replacement is None else replacement
            check(row["output"] == (lookup(doc, effective) if encoded else None), "Output evidence")
            if expected == "RESERVED":
                outputs[proposed] = row["output"]
            row["pack_stage_calls"] = len(calls)
            row["substituted_output_max"] = replacement
            rows.append(row)
    return dict(scope="Fixed synthetic WP3 cell-A and E2SM-RC fixture. Separate ledgers, ephemeral keys and logical time.",
                event_ids="Digests of event content. Signatures and keys excluded.",
                pack_stage_calls="One per encoder invocation in codec mode or table lookup in archive mode.",
                codec_reference_sha256=CODEC_PIN, cases=len(rows),
                outcomes=dict(Counter(r["result"] for r in rows)),
                e2ap_requests=0, radio_effect="UNMEASURED", live_d4="OPEN", rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lib", type=Path, help="Run the pinned packer and decoder instead of archive lookup")
    parser.add_argument("--output", type=Path, help="New file for the deterministic report")
    args = parser.parse_args()
    print("Pinned encoder and decoder" if args.lib else "Archived codec values only. No encoder executed.")
    report = run(args.lib)
    raw = (json.dumps(report, indent=2) + "\n").encode()
    if args.output:
        with args.output.open("xb") as f:
            f.write(raw)
    check(raw == REPORT.read_bytes(), "Trace differs from reference")
    print("Cases", report["cases"], report["outcomes"])
    print("Signed | proposed | adapter input | observed output max | result | reopened reservations")
    for r in report["rows"]:
        if min(r["signed_max"], r["proposed_max"]) >= 100:
            print(r["signed_max"], r["proposed_max"], r["adapter_input"],
                  r["output"]["ratios"][1] if r["output"] else None, r["result"], r["reservations"])
    print("Exact trace match. Synthetic cases only. No E2AP request. Live D4 OPEN.")
