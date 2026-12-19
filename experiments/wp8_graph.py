"""Offline timing for one synthetic signed evidence DAG family. No network or storage sink."""
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import sys
from time import get_clock_info, perf_counter_ns

import cryptography
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

SIZES = (10, 100, 1000)
QUOTAS = (20, 35, 50, 75, 100)
WARMUP, COUNT = 20, 1000
DOMAIN = b"A3Gate/wp8/synthetic-dag/v1\0"
ROLES = {"obs": "sensor", "claim": "planner", "proposal": "planner",
         "critique": "critic", "decision": "gate", "approval": "human"}
FIELDS = ("encode_hash_ns", "verify_ns", "graph10_ns", "graph100_ns", "graph1000_ns")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def commitment(body):
    # Only fixed ASCII field names, printable ASCII strings, arrays and small integers.
    data = json.dumps(body, ensure_ascii=True, separators=(",", ":"), sort_keys=True,
                      allow_nan=False).encode("ascii")
    return sha256(DOMAIN + data).digest()


def plan(n):
    require(n in SIZES, "size")
    k = (n - 4) // 2
    for i in range(k):
        yield "obs", ()
        yield "claim", (2*i,)
    yield "proposal", range(1, 2*k, 2)
    yield "critique", (n-4,)
    yield "decision", (n-4, n-3)
    yield "approval", (n-2,)


def generate(keys, size, replica):
    events, hashes = [], []
    run = f"g{size:04}-{replica}"
    quota = QUOTAS[replica]
    for i, (kind, parents) in enumerate(plan(size)):
        actor = ROLES[kind]
        value = 30 + (i//2 + replica) % 11 if kind in ("obs", "claim") else quota
        if kind == "critique":
            value = 0
        body = dict(seq=i, run=run, target="lab", kind=kind, actor=actor,
                    tick=970, value=value, parents=[hashes[j] for j in parents])
        h = commitment(body)
        events.append((body, keys[actor].sign(h)))
        hashes.append(h.hex())
    return events, run, quota, hashes[-1]


def validate(public, events, run, quota, size):
    require(len(events) == size and type(quota) is int and quota in QUOTAS, "scope")
    hashes = []
    for i, ((body, sig), (kind, parents)) in enumerate(zip(events, plan(size), strict=True)):
        require(type(body) is dict and body.keys() ==
                {"seq", "run", "target", "kind", "actor", "tick", "value", "parents"}, "schema")
        require(all(type(body[x]) is int for x in ("seq", "tick", "value"))
                and body["seq"] == i and body["kind"] == kind, "type")
        require(body["run"] == run and body["target"] == "lab", "scope")
        require(body["actor"] == ROLES[kind], "role")
        require(0 <= 1000-body["tick"] <= 100, "age")
        require(body["parents"] == [hashes[j] for j in parents], "parents")
        v = body["value"]
        if kind == "obs":
            require(0 <= v <= 100, "range")
        elif kind == "claim":
            require(v == events[i-1][0]["value"], "claim")
        elif kind == "critique":
            require(v == 0, "objection")
        else:
            require(v == quota, "action")
        h = commitment(body)
        try:
            public[body["actor"]].verify(sig, h)
        except InvalidSignature:
            raise ValueError("signature") from None
        hashes.append(h.hex())
    return hashes[-1]


def summarize(rows):
    out = {}
    for field in FIELDS:
        seq = sorted(row[field] for row in rows)
        require(len(seq) == COUNT and seq[0] > 0, "samples")
        out[field] = {name: seq[(COUNT*p+99)//100-1]
                      for name, p in (("p50", 50), ("p95", 95), ("p99", 99), ("max", 100))}
    return out


def bench(path):
    require(path.is_dir() and not any(path.iterdir()), "Choose an empty output directory")
    keys = {name: Ed25519PrivateKey.generate() for name in sorted(set(ROLES.values()))}
    public = {name: key.public_key() for name, key in keys.items()}
    registry = [k.public_key().public_bytes_raw() for k in keys.values()]
    require(len(set(registry)) == len(keys), "principal overlap")
    graphs = {n: [generate(keys, n, r) for r in range(5)] for n in SIZES}
    probes = []
    for events, _, _, _ in graphs[10]:
        body, sig = events[0]
        probes.append((body, sig, commitment(body)))
    meta = dict(utc=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
                cryptography=cryptography.__version__, kernel=platform.release(),
                arch=platform.machine(), available_cpus=len(os.sched_getaffinity(0)),
                cpu=next((s.split(":",1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                          if s.startswith("model name")), "unavailable"),
                clock=get_clock_info("perf_counter").implementation,
                warmup=WARMUP, measured=COUNT, pool_per_size=len(QUOTAS),
                script_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    print("=== WP8 GRAPH TIMING ===", flush=True)
    print(json.dumps(meta, sort_keys=True), flush=True)
    rows = []
    with (path/"graph.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=("trial", "replica", "first_size", *FIELDS),
                                lineterminator="\n")
        writer.writeheader()
        for trial in range(-WARMUP, COUNT):
            r = trial % 5
            first = trial % 3
            body, sig, digest = probes[r]
            t = perf_counter_ns()
            observed = commitment(body)
            enc = perf_counter_ns()-t
            require(observed == digest, "commitment")
            t = perf_counter_ns()
            public["sensor"].verify(sig, digest)
            ver = perf_counter_ns()-t
            row = dict(trial=trial+1, replica=r, first_size=SIZES[first],
                       encode_hash_ns=enc, verify_ns=ver)
            for n in SIZES[first:]+SIZES[:first]:
                events, run, quota, expected = graphs[n][r]
                t = perf_counter_ns()
                actual = validate(public, events, run, quota, n)
                row[f"graph{n}_ns"] = perf_counter_ns()-t
                require(actual == expected, "final commitment")
            if trial >= 0:
                rows.append(row)
                writer.writerow(row)
                if len(rows) % 100 == 0:
                    f.flush()
                    print(f"{len(rows)}/{COUNT} passes per size", flush=True)
    summary = summarize(rows)
    result = dict(environment=meta, nearest_rank_ns=summary,
                  samples_sha256=sha256((path/"graph.csv").read_bytes()).hexdigest())
    with (path/"graph.json").open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print("Stage | n | p50 p95 p99 max (ms)")
    for field, rank in summary.items():
        print(field[:-3], COUNT, *[f"{x/1e6:.6f}" for x in rank.values()])
    print("Synthetic in-memory graphs. Each pass rechecks every signature. Fixed logical time.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: wp8_graph.py EMPTY_DIR")
    bench(Path(sys.argv[1]))
