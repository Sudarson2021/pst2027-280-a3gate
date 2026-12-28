"""Recheck a saved synthetic run. Trust the original file pin and test launcher.
Signatures bind the five positive traces. Negative outcomes use fixture assertions.
"""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_offline_role as a

m, h, sw, check = a.m, a.h, a.sw, a.check


def chain_from(value, public):
    nodes = json.loads(value, object_pairs_hook=h.handoff.unique)
    check(len(nodes) == 4, "Chain length")
    chain = tuple(m.Event(k, actor, data, bytes.fromhex(sig)) for k, actor, data, sig in nodes)
    for node, kind in zip(chain, ("observation", "proposal", "critique", "approval")):
        m.verify(public, node, kind)
    check(h.handoff.encode(chain) == value, "Chain encoding")
    return chain


def audit(doc):
    check(doc["scope"] == "Synthetic local recorder only" and doc["source"] == a.revision()
          and doc["deployed_writer"] == "UNVERIFIED" and doc["e2_requests"] == 0
          and doc["live_D4"] == doc["G2"] == "OPEN", "Scope or source")
    issuer = a.pub(doc["issuer"])
    public = {n: a.pub(v) for n, v in doc["registry"].items()}
    check(set(public) == set(h.handoff.ACTORS), "Registry")
    counts, seen = Counter(), set()
    vectors = h.vectors()
    grid = [(q, case) for q in vectors for case in a.CASES]
    for (q, case), row in zip(grid, doc["rows"], strict=True):
        result, reserved = a.CASES[case]
        run = f"synthetic-{q}-{case}-slot1"
        check((row["run"], row["case"], row["result"]) == (run, case, result)
              and row["state"] == ("PENDING" if reserved else "VERIFIED")
              and (row["reservation"] is not None) == reserved
              and row["e2_response"] is row["independent_readback"] is None, "Trial scope")
        approved = chain_from(row["signed_chain"], public)
        offered = chain_from(row["offered_chain"], public)
        dest, cmd = m.validate(public, approved, sw.TICK)
        other = 35 if q == 20 else 20
        check(cmd["quota"] == row["approved"] == (other if case == "wrong_approval" else q)
              and cmd["run"] == offered[1].data["run"] == run
              and offered[1].data["quota"] == row["proposed"] == (101 if case == "above_limit" else q)
              and row["approval"] == approved[3].key() == offered[3].key()
              and row["proposal"] == offered[1].key()
              and (row["planned"] == dest) == (case != "wrong_slot"), "Proposal and approval")
        counts[result] += 1
        try:
            m.validate(public, offered, sw.TICK)
        except m.Denied as exc:
            check(str(exc) == result and "bundle" not in row and row["proof"] is row["effective"] is None,
                  "Rejected chain")
            continue
        chain, cap = h.handoff.decode(row["bundle"])
        events = (*chain, cap)
        data = m.verify(public, cap, "capability")
        check(tuple(chain) == approved == offered and data["candidate"] == dest
              and data["approval"] == row["approval"] and data["nonce"] == run+"-nonce"
              and data["issued"] <= sw.TICK < data["expires"] <= data["issued"] + m.TTL,
              "Capability")
        if result != "RECORDED":
            check(row["proof"] is row["effective"] is None, "Unexpected proof or output")
        if not reserved:
            check("ticket" not in row, "Unexpected handoff")
            role = row["role"]
            if case == "missing_role":
                check(role is None, "Unexpected designation")
            else:
                data = role["scope"]
                signed = sw.authentic(issuer, a.DOMAIN, data, role["signature"])
                check(signed == (case != "foreign_issuer"), "Role signer")
                check(data == a.scope(data["worker"], "0"*64 if case == "wrong_revision"
                                      else doc["source"], events), "Offered role")
            continue
        job = row["ticket"]["assignment"]
        identity = job["worker"]
        expected = a.scope(identity, doc["source"], events)
        a.require_role(issuer, row["role"], expected, public)
        check(identity not in seen and row["reservation"] == expected, "Reservation or worker reuse")
        seen.add(identity)
        if case == "role_changed_after_reserve":
            check(row["writer_role"]["scope"] == dict(expected, source="0"*64)
                  and sw.authentic(issuer, a.DOMAIN, row["writer_role"]["scope"],
                                   row["writer_role"]["signature"]), "Changed role")
        else:
            check(row["writer_role"] == row["role"], "Role continuity")
        head, body = vectors[q]
        if case == "changed_header":
            head = bytes([head[0] ^ 1]) + head[1:]
        if case == "changed_message":
            body = vectors[other][1]
        raw = h.writer.frame(events, head, body)
        check(row["reserved_digests"] == h.writer.fingerprints(*vectors[q])
              and row["offered_digests"] == h.writer.fingerprints(head, body)
              and job == sw.assignment(raw, identity)
              and sw.authentic(public["gate"], "writer-assignment-v1", job, row["ticket"]["signature"]),
              "Assigned bytes")
        if result == "RECORDED":
            check(row["effective"] == q and row["replay"] == "ALREADY_RECORDED"
                  and sw.authentic(a.pub(identity), a.rec.DOMAIN, a.rec.prepared(row["ticket"]),
                                   row["proof"]), "Receipt")
    return counts


if __name__ == "__main__":
    report = json.loads(Path(sys.argv[1]).read_bytes(), object_pairs_hook=h.handoff.unique)
    counts = audit(report)
    print("Source set SHA256", report["source"])
    print("Synthetic trials", sum(counts.values()))
    for result, count in sorted(counts.items()):
        print(result, count)
    print("Reopened proofs verified", counts["RECORDED"])
    print("Recorded commands remain PENDING. No E2 dispatch or read-back.")
    print("Live writer UNVERIFIED. Live D4 and G2 OPEN.")
