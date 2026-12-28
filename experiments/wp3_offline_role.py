"""Synthetic WP3-A/B rehearsal. Only temporary SQLite writes and supervised local pipes.

Trust the launcher, its registry, plan and initial source selection. The role issuer
is a distinct test key held by the launcher. No OS isolation or deployment claim.
"""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import select
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wp3_plan_adapter as plan

h, m, sw, rec, check = plan.h, plan.m, plan.sw, plan.rec, plan.check
DOMAIN = "offline-recorder-role-v1"
SOURCES = ("wp3_offline_role", "wp3_plan_adapter", "wp3_monitor", "wp3_byte_handoff",
           "wp3_byte_writer", "wp3_signed_writer", "wp3_receipt_recovery", "wp3_handoff")
# Last field says whether a reservation should survive the trial.
CASES = {
    "approved": ("RECORDED", True),
    "above_limit": ("POLICY", False),
    "wrong_approval": ("APPROVAL_BINDING", False),
    "wrong_slot": ("PLAN_MISMATCH", False),
    "missing_role": ("ROLE_MISSING", False),
    "foreign_issuer": ("ROLE_SIGNATURE", False),
    "wrong_writer": ("ROLE_SCOPE", False),
    "wrong_revision": ("ROLE_SCOPE", False),
    "role_changed_after_reserve": ("ROLE_SCOPE", True),
    "changed_header": ("HEADER", True),
    "changed_message": ("MESSAGE", True),
    "interrupted_record": ("INTERRUPTED", True),
}


def revision():
    files = {name: sha256((HERE / (name + ".py")).read_bytes()).hexdigest() for name in SOURCES}
    return m.digest("offline-source-set-v1", files)


def scope(worker, rev, events):
    cmd = events[1].data
    return dict(role="RECORD_ONLY", worker=worker, source=rev, run=cmd["run"],
                target=cmd["target"], version=cmd["version"], candidate=m.root(*events[:3]),
                approval=events[3].key(), capability=events[4].key(), nonce=events[4].data["nonce"])


def designate(key, data):
    return dict(scope=data, signature=key.sign(sw.signed_input(DOMAIN, data)).hex())


def require_role(issuer, role, expected, public):
    m.require(type(role) is dict and set(role) == {"scope", "signature"}, "ROLE_MISSING")
    m.require(sw.authentic(issuer, DOMAIN, role["scope"], role["signature"]), "ROLE_SIGNATURE")
    m.require(sw.signed_input(DOMAIN, role["scope"]) == sw.signed_input(DOMAIN, expected), "ROLE_SCOPE")
    identities = [sw.key_id(k) for k in [issuer, *public.values()]] + [expected["worker"]]
    m.require(len(set(identities)) == len(identities), "ROLE_REUSE")


def pub(value):
    return sw.Ed25519PublicKey.from_public_bytes(bytes.fromhex(value))


def worker(root):
    # The launcher's argument selects the trust root independently of the job.
    public = {n: pub(v) for n, v in json.loads(Path("registry.json").read_bytes()).items()}
    signer = sw.Ed25519PrivateKey.generate()
    identity = sw.key_id(signer.public_key())
    rev = revision()
    print(identity, flush=True)
    data = sys.stdin.buffer.read(65536)
    if not data:
        return
    role, ticket, encoded, interrupt = json.loads(data, object_pairs_hook=h.handoff.unique)
    raw = bytes.fromhex(encoded)
    chain, cap, _, _ = h.writer.parse(raw)
    expected = scope(identity, rev, (*chain, cap))

    def stage(db, nonce):
        require_role(root, role, expected, public)
        rec.stage(db, nonce, signer, ticket)
        if interrupt:
            raise m.Denied("INTERRUPTED")

    with closing(m.pilot.open_db("state.db")) as db:
        try:
            require_role(root, role, expected, public)
            result = sw.record_assigned(db, public, signer, ticket, raw, stage=stage)
            if result == "RECORDED":
                again = sw.record_assigned(db, public, signer, ticket, raw, stage=stage)
                check(again == "ALREADY_RECORDED", "Replay")
        except m.Denied as exc:
            result = str(exc)
        check(not db.in_transaction, "Unfinished recording")
        print(result, flush=True)


def trial(folder, actors, issuer, rev, quota, pair, case):
    keys, public = actors
    run = f"synthetic-{quota}-{case}-slot1"
    signed = 35 if quota == 20 else 20
    approved = m.chain_for(keys, run=run, quota=signed if case == "wrong_approval" else quota)
    proposed = 101 if case == "above_limit" else quota
    chain = (*m.chain_for(keys, run=run, quota=proposed)[:3], approved[3])
    dest = m.root(*approved[:3])
    if case == "wrong_slot":
        dest = m.root(*m.chain_for(keys, run=run+"-other", quota=quota)[:3])
    h.initialize(folder, public)
    path = folder / "state.db"
    with closing(m.pilot.open_db(path)) as db:
        db.execute("CREATE TABLE local_proof(nonce TEXT PRIMARY KEY NOT NULL, signature TEXT NOT NULL)")
        plan.install(db, dest)
    row = dict(signed_chain=h.handoff.encode(approved), offered_chain=h.handoff.encode(chain),
               planned=dest, case=case, run=run, proposal=chain[1].key(), proposed=proposed,
               approved=approved[1].data["quota"], approval=chain[3].key(), effective=None,
               reservation=None, proof=None, e2_response=None, independent_readback=None)
    try:
        token = m.issue(public, {"gate": keys["gate"]}, chain, m.NOW, run+"-nonce")
        events = (*chain, token)
        row["bundle"] = h.handoff.encode(events)
        with subprocess.Popen([sys.executable, "-IB", str(Path(__file__).resolve()),
                               "--worker", sw.key_id(issuer.public_key())], cwd=folder,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={"LC_ALL": "C"}) as proc:
            try:
                check(select.select([proc.stdout], [], [], 15)[0], "Worker startup")
                identity = sw.key_id(pub(proc.stdout.readline().strip().decode("ascii")))
                expected = scope(identity, rev, events)
                offered = dict(expected)
                if case == "wrong_writer":
                    offered["worker"] = sw.key_id(sw.Ed25519PrivateKey.generate().public_key())
                if case == "wrong_revision":
                    offered["source"] = "0"*64
                key = sw.Ed25519PrivateKey.generate() if case == "foreign_issuer" else issuer
                role = None if case == "missing_role" else designate(key, offered)
                row["role"] = role
                require_role(issuer.public_key(), role, expected, public)
                with closing(m.pilot.open_db(path)) as db:
                    check(h.reserve(db, public, events, proposed, pair) == "RESERVED", "Reserve")
                # Reopen before releasing any frame to the child.
                wanted = h.expected_receipt(events, pair)
                _, ledger, owners, bound, receipts = h.snapshot(folder)
                check(ledger == [(wanted[0], dest, "cell-A")] and owners == [("cell-A", wanted[0])]
                      and bound == [(wanted[0], token.key(), *pair)] and not receipts, "Reservation")
                row["reservation"] = expected
                row["reserved_digests"] = h.writer.fingerprints(*pair)
                if case == "role_changed_after_reserve":
                    role = designate(issuer, dict(expected, source="0"*64))
                header, body = pair
                if case == "changed_header":
                    header = bytes([header[0] ^ 1]) + header[1:]
                if case == "changed_message":
                    body = h.d4.message.fixed_bytes(signed)
                raw = h.writer.frame(events, header, body)
                ticket = rec.link.assign(keys["gate"], identity, raw)
                row.update(writer_role=role, ticket=ticket,
                           offered_digests=h.writer.fingerprints(header, body))
                job = [role, ticket, raw.hex(), case == "interrupted_record"]
                reply, _ = proc.communicate(json.dumps(job).encode(), timeout=15)
                check(proc.returncode == 0, "Worker exit")
                result = reply.decode().strip()
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
    except m.Denied as exc:
        result = str(exc)
    except sqlite3.IntegrityError as exc:
        if str(exc) != "PLAN_MISMATCH":
            raise
        result = str(exc)
    targets, ledger, owners, bound, receipts = h.snapshot(folder)
    status = {r[0]: r[1] for r in targets}["cell-A"]
    reason, reserved = CASES[case]
    check(result == reason and reserved == (row["reservation"] is not None), "Outcome "+case)
    check(status == ("PENDING" if reserved else "VERIFIED"), "Target")
    check(len(ledger) == len(owners) == len(bound) == int(reserved), "Ledger")
    with closing(m.pilot.open_db(path)) as db:
        if result == "RECORDED":
            require_role(issuer.public_key(), role, expected, public)
            evidence, proof = rec.recover(db, public, events, pair, ticket)
            check(evidence == "RECORD_AND_PROOF" and row["offered_digests"] == row["reserved_digests"],
                  "Reopened receipt")
            row.update(proof=proof, effective=receipts[0][7], replay="ALREADY_RECORDED")
        else:
            check(not receipts and not db.execute("SELECT * FROM local_proof").fetchall(), "Residue")
    return dict(row, result=result, state=status)


def run():
    actors = h.d4.actors()
    issuer = sw.Ed25519PrivateKey.generate()
    rev = revision()
    with TemporaryDirectory() as scratch:
        rows = [trial(Path(scratch)/f"{q}-{case}", actors, issuer, rev, q, pair, case)
                for q, pair in h.vectors().items() for case in CASES]
    return dict(scope="Synthetic local recorder only", source=rev, issuer=sw.key_id(issuer.public_key()),
                registry={k: sw.key_id(v) for k, v in actors[1].items()}, rows=rows,
                deployed_writer="UNVERIFIED", live_D4="OPEN", G2="OPEN", e2_requests=0)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(pub(sys.argv[2]))
    elif len(sys.argv) == 1:
        print(json.dumps(run(), indent=2))
    else:
        raise SystemExit("Run without arguments for an offline rehearsal")
