"""Verify synthetic gate assignments and worker receipts without an E2 sender."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import select
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wp3_byte_handoff as h
import wp3_signed_writer as sw
import wp3_transport_review as transport

check, m, w = h.check, h.m, h.writer
ARCHIVE = h.d4.E / "wp3_signed_link_20261227"
NAMES = ("damaged_assignment", "other_worker", "other_quota", "other_bundle",
         "assigned_other_run", "original", "repeat")
EXPECTED = ("GATE", "WRITER", "FRAME", "FRAME", "CANDIDATE", "RECORDED", "ALREADY_RECORDED")


def previous():
    doc = json.loads((h.d4.E / "wp3_transport_review_laptop_20261227.json").read_bytes())
    check(doc["receipt"] == transport.META.name and
          doc["original_manifest_sha256"] == transport.PIN and
          doc["original_files_matched"] == 4 and doc["tests_passed"] == 9 and
          doc["context_groupings_reproduced"] == 4 and doc["controls"] == 102 and
          doc["new_radio_trials"] == 0 and doc["writer_authority"] == "UNVERIFIED" and
          doc["live_d4"] == doc["G2"] == "OPEN", "Laptop transport scope")
    fields = ("unordered_comparisons", "same_ids", "same_ids_and_digests",
              "same_endpoints", "same_endpoints_and_ids")
    check(tuple(doc[k] for k in fields) == transport.verify(), "Transport counts")


def assign(gate, worker, raw):
    job = sw.assignment(raw, worker)
    sig = gate.sign(sw.signed_input("writer-assignment-v1", job))
    return {"assignment": job, "signature": sig.hex()}


def verify_proof(public, q, pair, proof):
    """Rebuild the exact framed input from the expected vector and the five signed events."""
    check(set(proof) == {"bundle", "ticket", "receipt_signature"}, "Proof fields")
    chain, token = h.handoff.decode(proof["bundle"])
    candidate, cmd = m.validate(public, chain, sw.TICK)
    cap = m.verify(public, token, "capability")
    check(cmd["quota"] == q and cmd["target"] == "cell-A" and cmd["run"] == "run-A" and
          cmd["version"] == 1 and cap["nonce"] == f"local-{q}", "Expected transaction")
    check(cap["candidate"] == candidate and cap["approval"] == chain[3].key() and
          cap["issued"] <= sw.TICK < cap["expires"] <= cap["issued"] + m.TTL, "Capability")
    events = (*chain, token)
    check(proof["bundle"] == h.handoff.encode(events), "Bundle encoding")
    ticket = proof["ticket"]
    check(set(ticket) == {"assignment", "signature"}, "Ticket fields")
    job = ticket["assignment"]
    check(sw.authentic(public["gate"], "writer-assignment-v1", job, ticket["signature"]),
          "Gate signature")
    worker = sw.Ed25519PublicKey.from_public_bytes(bytes.fromhex(job["worker"]))
    identity = sw.key_id(worker)
    check(identity not in {sw.key_id(k) for k in public.values()}, "Role reuse")
    check(job == sw.assignment(w.frame(events, *pair), identity), "Assigned frame")
    check(sw.authentic(worker, "writer-receipt-v1", sw.statement(ticket),
                       proof["receipt_signature"]), "Receipt signature")
    return identity


def execute(folder, actors, q, pair, other):
    keys, public = actors
    h.initialize(folder, public)
    events = h.issue(actors, q, nonce=f"local-{q}")
    with closing(m.pilot.open_db(folder/"state.db")) as db:
        check(h.reserve(db, public, events, q, pair) == "RESERVED", "Reservation")
    before = h.snapshot(folder)
    check(before[-1] == [] and before[2] == [("cell-A", f"local-{q}")] and
          before[3] == [(f"local-{q}", events[-1].key(), *pair)], "Committed owner and bytes")
    raw = w.frame(events, *pair)
    alternate = w.frame(h.issue(actors, q, run="run-B", nonce=f"local-{q}"), *pair)
    with subprocess.Popen([sys.executable, "-IB", str(HERE/"wp3_signed_writer.py"),
                           "--local-fixture"], cwd=folder, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env={"LC_ALL": "C"}, close_fds=True) as child:
        try:
            check(select.select([child.stdout], [], [], 15)[0], "Worker startup")
            worker = child.stdout.readline().strip().decode("ascii")
            check(len(worker) == 64, "Worker key")
            ticket = assign(keys["gate"], worker, raw)
            different = sw.key_id(sw.Ed25519PrivateKey.generate().public_key())
            damaged = dict(ticket, signature="00"*64)
            jobs = [(damaged, raw), (assign(keys["gate"], different, raw), raw),
                    (ticket, w.frame(events, *other)), (ticket, alternate),
                    (assign(keys["gate"], worker, alternate), alternate),
                    (ticket, raw), (ticket, raw)]
            batch = json.dumps([(t, r.hex()) for t, r in jobs]).encode()
            out, err = child.communicate(batch, timeout=20)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
        check(child.returncode == 0 and not err, "Worker execution")
    results = [json.loads(line) for line in out.splitlines()]
    check(tuple(r for r, _ in results) == EXPECTED, "Unexpected worker result")
    check(all((s is not None) == (r == "RECORDED") for r, s in results), "Signature count")
    after = h.snapshot(folder)
    check(before[:-1] == after[:-1] and after[-1] == [h.expected_receipt(events, pair)],
          "Reopened state and receipt")
    proof = dict(bundle=h.handoff.encode(events), ticket=ticket,
                 receipt_signature=results[-2][1])
    check(verify_proof(public, q, pair, proof) == worker, "Worker key")
    return proof, [r for r, _ in results]


def summary(rows):
    return dict(scope="Synthetic local recording with disposable keys and logical time.",
                columns=["quota", *NAMES], rows=rows,
                counts=dict(Counter(r for row in rows for r in row[1:])),
                reopened_receipts=len(rows), e2_requests=0, live_writer="UNVERIFIED",
                live_d4="OPEN", G2="OPEN")


def run(destination):
    check(not destination.exists(), "Output already exists")
    actors = h.d4.actors()
    pairs = h.vectors()
    proofs, rows = [], []
    with TemporaryDirectory() as tmp:
        for i, q in enumerate(h.QUOTAS):
            other = h.QUOTAS[(i+1) % len(h.QUOTAS)]
            proof, results = execute(Path(tmp)/str(q), actors, q, pairs[q], pairs[other])
            proofs.append(proof)
            rows.append([q, *results])
    registry = {actor: sw.key_id(key) for actor, key in actors[1].items()}
    destination.mkdir(mode=0o700)
    for name, data in (("public_keys", registry), ("proofs", proofs), ("results", summary(rows))):
        with (destination/(name+".json")).open("x") as f:
            print(json.dumps(data, indent=2), file=f)
    return audit(destination)


def audit(folder):
    def read(name):
        return json.loads((folder/(name+".json")).read_bytes(), object_pairs_hook=h.handoff.unique)
    keys = read("public_keys")
    check(set(keys) == set(h.handoff.ACTORS) and len(set(keys.values())) == 5, "Actor registry")
    public = {n: sw.Ed25519PublicKey.from_public_bytes(bytes.fromhex(v)) for n,v in keys.items()}
    check(all(sw.key_id(public[n]) == v for n,v in keys.items()), "Key format")
    pairs = h.vectors()
    identities = [verify_proof(public, q, pairs[q], p)
                  for q,p in zip(h.QUOTAS, read("proofs"), strict=True)]
    check(len(set(identities)) == 5, "Expected five disposable worker keys")
    result = read("results")
    expected = summary([[q, *EXPECTED] for q in h.QUOTAS])
    check(json.dumps(result, sort_keys=True) == json.dumps(expected, sort_keys=True), "Outcome report")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    option = parser.add_mutually_exclusive_group()
    option.add_argument("--output", type=Path, help="Run anew in a new directory")
    option.add_argument("--verify", type=Path, help="Verify saved synthetic proofs only")
    args = parser.parse_args()
    previous()
    baseline = audit(ARCHIVE)
    if args.verify:
        result = audit(args.verify)
    elif args.output:
        result = run(args.output)
    else:
        with TemporaryDirectory() as tmp:
            result = run(Path(tmp)/"link")
    check(result == baseline, "Reference comparison")
    print("Transport review counts matched. Five synthetic signed receipts verified.")
    print("Saved proof check" if args.verify else "Fresh local run", result["counts"])
    print("Reference outcomes matched. No E2 requests. Live writer UNVERIFIED. G2 OPEN.")
