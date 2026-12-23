"""One-cell offline experiment linking a signed candidate to exact writer input bytes."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1_d4_trace as d4
import wp3_byte_writer as writer

m, handoff, check = writer.m, writer.handoff, d4.check
REPORT = d4.E / "wp3_byte_handoff_20261222.json"
# Constant synthetic Format 1 header, checked against the earlier codec archive.
HEADER = bytes.fromhex("0100000102000005")
QUOTAS = d4.ALLOWED


def vectors(lib=None):
    doc = d4.archived()
    check(len(HEADER) == doc["header_bytes"] and sha256(HEADER).hexdigest() == doc["header_sha256"],
          "Fixed header")
    fixed = {q: (HEADER, d4.message.fixed_bytes(q)) for q in QUOTAS}
    for q, (_, body) in fixed.items():
        row = d4.lookup(doc, q)
        check((len(body), sha256(body).hexdigest()) == (row["message_bytes"], row["message_sha256"]),
              "Fixed message")
    if lib is None:
        return fixed
    check({k: version(k) for k in doc["packages"]} == doc["packages"], "Codec versions")
    with TemporaryDirectory() as tmp:
        objects = d4.codec.setup(lib, Path(tmp))
        actual = {}
        for q in QUOTAS:
            h, b, ratios = d4.codec.exercise(*objects, [0, q, 0])
            check(ratios == [0, q, 0] and (h, b) == fixed[q], "Encoder disagrees")
            actual[q] = h, b
        return actual


def initialize(folder, public):
    folder.mkdir(mode=0o700)
    registry = {a: key.public_bytes(handoff.Encoding.Raw, handoff.PublicFormat.Raw).hex()
                for a, key in public.items()}
    reg = folder / "registry.json"
    reg.write_text(json.dumps(registry))
    reg.chmod(0o400)
    handoff.f.initialize(folder / "state.db")
    with closing(m.pilot.open_db(folder / "state.db")) as db:
        # The connection that reserves supplies the approved values. A missing
        # function aborts the INSERT, including owner creation and state change.
        db.executescript("""
            CREATE TABLE approved_bytes(nonce TEXT PRIMARY KEY, token_id TEXT NOT NULL,
                header BLOB NOT NULL, body BLOB NOT NULL);
            CREATE TRIGGER bind_bytes AFTER INSERT ON reservations BEGIN
                INSERT INTO approved_bytes VALUES
                    (NEW.nonce, approved_token(), approved_header(), approved_body());
            END;
            CREATE TABLE byte_receipt(nonce TEXT PRIMARY KEY, target TEXT, version INTEGER,
                policy TEXT, candidate TEXT, approval TEXT, token_id TEXT, quota INTEGER,
                header BLOB NOT NULL, body BLOB NOT NULL);
        """)


def issue(actors, q, *, run="run-A", nonce="trace", target="cell-A", tick=1000):
    keys, public = actors
    chain = m.chain_for(keys, run=run, target=target, quota=q)
    return chain + (m.issue(public, {"gate": keys["gate"]}, chain, tick, nonce),)


def reserve(db, public, events, adapter_input, pair):
    chain, token = events[:-1], events[-1]
    _, cmd = m.validate(public, chain, m.NOW)
    m.require(cmd["target"] == "cell-A", "SCOPE")
    m.require(type(adapter_input) is int and adapter_input == cmd["quota"], "INPUT_MISMATCH")
    header, body = pair
    m.require(type(header) is bytes and header == HEADER, "HEADER")
    m.require(type(body) is bytes and body == d4.message.fixed_bytes(cmd["quota"]), "MESSAGE")
    db.create_function("approved_token", 0, token.key)
    db.create_function("approved_header", 0, lambda: header)
    db.create_function("approved_body", 0, lambda: body)
    try:
        return m.reserve(db, public, chain, token, lambda: m.NOW)
    finally:
        for name in ("approved_token", "approved_header", "approved_body"):
            db.create_function(name, 0, None)


def invoke(folder, raw, tick=1001):
    child = subprocess.run([sys.executable, "-IB", str(HERE/"wp3_byte_writer.py"),
                            "--fixture-worker", str(tick)], input=raw, cwd=folder,
                           env={"LC_ALL": "C"}, close_fds=True, capture_output=True,
                           timeout=20, check=True)
    return json.loads(child.stdout)


def snapshot(folder):
    with closing(m.pilot.open_db(folder/"state.db")) as db:
        check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity")
        return [db.execute(f"SELECT * FROM {name} ORDER BY 1").fetchall()
                for name in ("targets", "reservations", "owner", "approved_bytes", "byte_receipt")]


def expected_receipt(events, pair):
    cmd, cap = events[1].data, events[-1]
    return (cap.data["nonce"], cmd["target"], cmd["version"], cmd["policy"],
            m.root(*events[:3]), events[3].key(), cap.key(), cmd["quota"], *pair)


def prepare(folder, actors, q, pair):
    public = actors[1]
    initialize(folder, public)
    events = issue(actors, q)
    with closing(m.pilot.open_db(folder/"state.db")) as db:
        check(reserve(db, public, events, q, pair) == "RESERVED", "Reservation")
    wanted = expected_receipt(events, pair)
    state = snapshot(folder)
    check(state == [[("cell-A", "PENDING", 1, m.POLICY, 1200),
                     ("cell-B", "VERIFIED", 1, m.POLICY, 1200)],
                    [("trace", wanted[4], "cell-A")], [("cell-A", "trace")],
                    [("trace", wanted[6], *pair)], []], "Reservation after reopen")
    return events


def run(lib=None):
    pairs = vectors(lib)
    actors = d4.actors()
    rows, receipts = [], []
    trace = d4.REPORT.read_bytes()
    check(sha256(trace).hexdigest() == "7cc9d59d49e7f2def68f331d4dcba7c72d82726f381278a17c60c641a798748f",
          "D4 trace")
    controls = {r["proposed_max"]: r for r in json.loads(trace)["rows"] if r["result"] == "RESERVED"}
    check(set(controls) == set(QUOTAS), "D4 controls")
    with TemporaryDirectory(prefix="wp3-bytes-") as tmp:
        root = Path(tmp)
        for q, original in pairs.items():
            folder = root / str(q)
            events = prepare(folder, actors, q, original)
            h, b = original
            wanted = expected_receipt(events, original)

            def attempt(name, expect, bundle=events, pair=original, tick=1001, suffix=b""):
                before = snapshot(folder)
                raw = writer.frame(bundle, *pair) + suffix
                out = invoke(folder, raw, tick)
                check(out["result"] == expect, (q, name, out))
                check(out["received"] == (None if suffix else writer.fingerprints(*pair)), "Received bytes")
                after = snapshot(folder)
                if expect == "RECORDED":
                    check(not before[-1], "Receipt already existed")
                    before[-1] = [wanted]
                check(after == before, (q, name, "unexpected database change"))
                rows.append([q, name, out["result"], len(after[-1]), out["received"]])

            for other in QUOTAS:
                if other != q:
                    attempt(f"message_{other}", "MESSAGE", pair=pairs[other])
            attempt("header_bit", "HEADER", pair=(h[:-1]+bytes([h[-1]^1]), b))
            attempt("other_run_same_bytes", "CANDIDATE", issue(actors, q, run="run-B"))
            if q == 100:
                attempt("short_message", "MESSAGE", pair=(h, b[:-1]))
                attempt("trailing_byte", "FORMAT", suffix=b"\x00")
                attempt("other_target", "SCOPE", issue(actors, q, target="cell-B"))
                attempt("other_nonce", "OWNER", issue(actors, q, nonce="N2"))
                attempt("reissued_token", "CAPABILITY", issue(actors, q, tick=1001))
                bad = replace(events[3], signature=bytes(64))
                attempt("damaged_approval", "SIGNATURE", (*events[:3], bad, events[-1]))
            attempt("clean", "RECORDED")
            attempt("replay", "ALREADY_RECORDED")
            # Compare the reopened receipt with the five public D4 controls.
            # Keys are new. Event content IDs identify inputs, not a live transaction.
            receipt, = snapshot(folder)[-1]
            source = controls[q]
            check(receipt[4:7] == tuple(source[k] for k in
                  ("candidate_id", "approval_id", "capability_id")), "D4 identities")
            hashes = writer.fingerprints(*receipt[-2:])
            check(hashes == [source["output"][k] for k in ("header_sha256", "message_sha256")],
                  "D4 digests")
            receipts.append(dict(zip(("nonce", "target", "version", "policy", "candidate_id",
                                      "approval_id", "capability_id", "quota", "header_sha256",
                                      "message_sha256"), (*receipt[:-2], *hashes), strict=True)))

        # These cases use distinct reservations. The expiry probe cannot rewind time.
        for label, col, value, tick, reason in (
                ("expired", None, None, 1050, "CAP_TIME"),
                ("advanced_version", "version", 2, 1001, "VERSION"),
                ("advanced_policy", "policy", "v2", 1001, "VERSION"),
                ("expired_lease", "valid_until", 1001, 1001, "LEASE"),
                ("uncertain", "status", "UNKNOWN", 1001, "STATE")):
            folder = root / label
            events = prepare(folder, actors, 20, pairs[20])
            if col:
                with closing(m.pilot.open_db(folder/"state.db")) as db:
                    db.execute(f"UPDATE targets SET {col}=? WHERE name='cell-A'", (value,))
            before = snapshot(folder)
            out = invoke(folder, writer.frame(events, *pairs[20]), tick)
            check(out == dict(result=reason, received=writer.fingerprints(*pairs[20]))
                  and snapshot(folder) == before, label)
            rows.append([20, label, reason, 0, out["received"]])

        folder = root / "competing"
        events = prepare(folder, actors, 20, pairs[20])
        wire = writer.frame(events, *pairs[20])
        before = snapshot(folder)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda _: invoke(folder, wire), range(2)))
        statuses = sorted(reply["result"] for reply in replies)
        before[-1] = [expected_receipt(events, pairs[20])]
        check(statuses == ["ALREADY_RECORDED", "RECORDED"] and snapshot(folder) == before
              and all(r["received"] == writer.fingerprints(*pairs[20]) for r in replies), "Duplicate workers")

    return dict(scope="Synthetic recording-only handoff, same user, trusted SQLite and registry, logical ticks",
                codec_reference_sha256=d4.CODEC_PIN, e2ap_requests=0, radio_effect="UNMEASURED",
                d4_trace_sha256=sha256(trace).hexdigest(), reopened_clean_receipts=receipts,
                sequential_attempts=len(rows), outcomes=dict(Counter(r[2] for r in rows)),
                columns=["approved_pct", "case", "result", "receipts_after", "received_sha256_header_body"],
                rows=rows, concurrent_pair=dict(approved_pct=20, results=statuses, reopened_receipts=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lib", type=Path, help="Pinned upstream xApps/python/lib")
    parser.add_argument("--output", type=Path, help="New JSON file, never overwritten")
    args = parser.parse_args()
    print("Pinned encoder and decoder" if args.lib else "Fixed public byte reconstruction")
    result = run(args.lib)
    data = (json.dumps(result, indent=2) + "\n").encode()
    if args.output:
        with args.output.open("xb") as f:
            f.write(data)
    check(data == REPORT.read_bytes(), "Reference mismatch")
    print("D4 content IDs and both byte digests matched for", [r["quota"] for r in result["reopened_clean_receipts"]])
    print("Sequential attempts", result["sequential_attempts"], result["outcomes"])
    print("Separate two-worker check", result["concurrent_pair"])
    print("Exact report match. Local receipts only. No E2AP or radio. Live D4 and G2 OPEN.")
