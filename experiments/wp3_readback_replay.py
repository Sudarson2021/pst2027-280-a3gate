#!/usr/bin/env python3
"""Exploratory one-step replay. Reads the two private WP2 runs, never sends traffic."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PINS = {"wp3_paired.py": "649566332e6369cba5317a59510f7bcb32075bdc3b2962c7d41418ca31b8332e",
        "compare_wp2.py": "1c6ebf16853f938478a52b3b50d476d38c67664ca998c3e8cc4a3154b52ddefc",
        "wp2_sensitivity.py": "36babb02012fb4ef95179b7303dddd3ba42eacd8fbede2fefd095e381c175369"}
REVIEWERS = {"wp2.py": "7ec320fb20aa5582f8188acdf822d525b1548401c3f9c3388ae2ad89ea49a3bb",
             "review_g1.py": "5cd706823a757c96d2aff0832e37e7662324d90d3f83544b5ca64ae605f0e774"}
MS = 1_000_000
LEASE = 200 * MS
ARMS = ("masked", "no_refresh", "refresh")


def verify(root, pins):
    for name, digest in pins.items():
        if sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected source: " + name)


verify(HERE, PINS)
sys.path.insert(0, str(HERE))
import wp2_sensitivity as sweep
import wp3_paired as paired

saved, m = sweep.saved, paired.m
check = saved.require


def views(old, recent, elapsed):
    """Return status and age of supporting state at the simulated decision."""
    check(elapsed >= 250 * MS, "Overlapping observation intervals")
    check({old, recent} <= {"VERIFIED", "UNKNOWN", "DIVERGED"}, "Invalid status")
    # A new match cannot clear a prior unresolved state without separate recovery.
    updated = recent if old == "VERIFIED" else old
    return {"masked": ("VERIFIED", 0), "no_refresh": (old, elapsed),
            "refresh": (updated, 50 * MS)}


def decisions(folder, ident, quota, inputs, keys, public):
    chain = m.chain_for(keys, run=ident, quota=quota)
    outputs = {}
    for arm in ARMS:
        status, age = inputs[arm]
        # Fresh synthetic proposal at tick 1000 in each independent database.
        # Encode an already expired lease at the boundary, never renew from the ACK.
        remaining = max(0, (LEASE - age) // MS)
        x = paired.Input(chain, ident, b"", ident, status=status, until=1000+remaining)
        verdict = paired.monitor(folder / f"{ident}-{arm}.db", x, public,
                                 {"gate": keys["gate"]}, arm == "masked")
        expected = ("STATE_BLOCKED" if status != "VERIFIED" else
                    "STATE_STALE" if age >= LEASE else "RESERVED")
        check(verdict == "reserve/" + expected, f"Unexpected {arm} decision at {ident}: {verdict}")
        outputs[arm] = verdict.split("/")[1]
    return outputs


def observe(w, slots, source, ue, start, target):
    end = start + 2*w.BIN
    check(all(t[0] <= start and t[-1] >= end for t in (source, ue)), "Unbracketed interval")
    bins = [(*b, supply, received) for b, supply, received in zip(
        w.windows(slots, start), w.rates(source, start), w.rates(ue, start), strict=True)]
    state, why = sweep.classify(target, w.REFERENCE[target], bins, 1)
    return bins, state, why


def run(w, root, key, public_record, pair, scratch, keys, public):
    cap = root / "capture"
    rows = saved.rows(cap / "results.csv")
    saved.compare(rows, public_record, pair, key)
    slots = w.load_slots(cap / "du.log")
    source, sf = w.traffic(cap / "source.tsv")
    ue, uf = w.traffic(cap / "ue.tsv")
    check(sf == uf, "Traffic flows differ")
    for r in rows:
        req, ack = int(r["request_ns"]), int(r["ack_ns"])
        check(int(r["observation_end_ns"]) <= req + 1000*MS, "Deadline mismatch")
        prior = w.windows(slots, req - 2*w.BIN)
        peaks = [peak for _, peak in prior]
        check(peaks == json.loads(r["prior_peaks"]) and min(n for n, _ in prior) >= 50
              and w.matched(peaks, int(r["prior_pct"])), "Prior mismatch")
        bins, state, why = observe(w, slots, source, ue, ack + w.GUARD, int(r["maximum_pct"]))
        for j, col in enumerate(("slot_counts", "peaks", "offered_mbps", "ue_mbps")):
            check([b[j] for b in bins] == json.loads(r[col]), "Frozen bin mismatch: " + col)
        check((state, why) == (r["verdict"], r["reason"]), "Frozen verdict mismatch")
    print(key, "| 50/50 frozen reviews reproduced")
    result = []
    for prior, nxt in zip(rows, rows[1:]):
        request = int(nxt["request_ns"])
        gap = request - int(prior["observation_end_ns"])
        check(gap >= 250*MS, "Refresh overlaps original window")
        # Only the next timestamp and planned target are used from the second row.
        bins, recent, reason = observe(w, slots, source, ue, request - 250*MS,
                                       int(prior["maximum_pct"]))
        ident = key + "-" + prior["attempt_id"]
        inputs = views(prior["verdict"], recent, gap)
        outcomes = decisions(scratch, ident, int(nxt["maximum_pct"]), inputs, keys, public)
        result.append(dict(run=key, previous=int(prior["attempt_id"]), next=int(nxt["attempt_id"]),
                           prior_pct=prior["maximum_pct"], next_pct=nxt["maximum_pct"],
                           gap_ns=gap, frozen=prior["verdict"], recent=recent, reason=reason,
                           bins_slots_peak_source_ue=json.dumps(bins), **outcomes))
    check(len(result) == 49, "Incomplete replay")
    gaps = [r["gap_ns"]/MS for r in result]
    print(f"{key} | gap ms min/median/max {min(gaps):.3f}/{median(gaps):.3f}/{max(gaps):.3f}")
    for field in ("recent", "reason", *ARMS):
        print(key, field, dict(Counter(r[field] for r in result)))
    for r in result:
        if r["refresh"] != "RESERVED":
            print(key, str(r["previous"])+"->"+str(r["next"]), "| prior", r["frozen"],
                  "| recent", r["recent"], r["reason"], "|", r["refresh"])
    return result


def main(one, two, output):
    roots = [Path(x).resolve() for x in (one, two)]
    out = Path(output)
    check(not out.exists() and not out.is_symlink() and all(
        root not in out.resolve().parents for root in roots), "Choose a new external CSV")
    pair = json.loads((saved.EVIDENCE / "wp2_replication_20261218.json").read_text())
    records = [json.loads((saved.EVIDENCE / pair["first_holdout"]).read_text()), pair]
    for root, record in zip(roots, records):
        saved.check_manifests(root, record)
        verify(root, REVIEWERS)
    # Import only the two verified source files, with no private import directory.
    with TemporaryDirectory(prefix="wp3-readback-") as tmp:
        scratch = Path(tmp)
        for name in REVIEWERS:
            (scratch / name).write_bytes((roots[0] / name).read_bytes())
        verify(scratch, REVIEWERS)
        sys.path.insert(0, str(scratch))
        import wp2 as w
        check(w.BIN == 100*MS and w.GUARD == 50*MS, "Unexpected timing")
        keys = {name: m.pilot.binding.Ed25519PrivateKey.generate()
                for name in ("sensor", "planner", "critic", "human", "gate")}
        public = {a: k.public_key() for a, k in keys.items()}
        data = []
        for i, (root, record) in enumerate(zip(roots, records), 1):
            data.extend(run(w, root, f"run{i}", record, pair, scratch, keys, public))
    with out.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    print("98 within-run pairs, 294 independent database initialisations.")
    print("Exploratory offline reservation decisions only. No live dispatch or divergence claim.")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: wp3_readback_replay.py RUN1 RUN2 NEW_CSV")
    main(*sys.argv[1:])
