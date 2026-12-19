"""Check archived one-step reservations and vary only the pre-request lead time."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "evidence"
LEADS = (0, 25, 50, 75, 100, 150)
MS = 1_000_000
SOURCES = {"wp2.py": "7ec320fb20aa5582f8188acdf822d525b1548401c3f9c3388ae2ad89ea49a3bb",
           "review_g1.py": "5cd706823a757c96d2aff0832e37e7662324d90d3f83544b5ca64ae605f0e774"}


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected digest for {path.name}")
    return data


checked(HERE / "compare_wp2.py", "1c6ebf16853f938478a52b3b50d476d38c67664ca998c3e8cc4a3154b52ddefc")
sys.path.insert(0, str(HERE))
import compare_wp2 as saved

check = saved.require


def expected(old, recent, gap):
    check(old in {"VERIFIED", "UNKNOWN", "DIVERGED"} and
          recent in {"VERIFIED", "UNKNOWN", "DIVERGED"}, "Unknown state")
    check(gap >= (200 + max(LEADS))*MS, "Overlap with original observation")
    return dict(masked="RESERVED",
                no_refresh="STATE_STALE" if old == "VERIFIED" else "STATE_BLOCKED",
                refresh="RESERVED" if old == recent == "VERIFIED" else "STATE_BLOCKED")


def assess(w, traces, target, request, lead):
    slots, source, ue = traces
    start = request - (200 + lead)*MS
    check(all(t[0] <= start and t[-1] >= start + 200*MS for t in (source, ue)),
          "Traffic missing around window")
    counts, peaks = map(list, zip(*w.windows(slots, start), strict=True))
    offered, received = w.rates(source, start), w.rates(ue, start)
    # Use the frozen WP2 classifier independently of the WP3 replay scorer.
    state, reason = w.decide(target, peaks, counts, offered)
    if min(received) <= 0:
        state, reason = "UNKNOWN", "missing_ue_delivery"
    bins = [list(row) for row in zip(counts, peaks, offered, received, strict=True)]
    check(len(bins) == 2, "Window length changed")
    return state, reason, bins


def audit_run(w, root, key, pairs, record, sweep):
    cap = root / "capture"
    rows = saved.rows(cap / "results.csv")
    check(len(rows) == 50 and len(pairs) == 49, "Incomplete run")
    src, sf = w.traffic(cap / "source.tsv")
    ue, uf = w.traffic(cap / "ue.tsv")
    check(sf == uf, "Different UDP flows")
    traces = w.load_slots(cap / "du.log"), src, ue
    gaps = []
    detail = []
    for i, (old, nxt, p) in enumerate(zip(rows[:-1], rows[1:], pairs, strict=True), 1):
        req, target = int(nxt["request_ns"]), int(old["maximum_pct"])
        gap = req - int(old["observation_end_ns"])
        gaps.append(gap/MS)
        where = f"{key} {i}->{i+1}"
        check((p["run"], int(p["previous"]), int(p["next"]), int(p["gap_ns"]),
               p["prior_pct"], p["next_pct"], p["frozen"]) ==
              (key, i, i+1, gap, str(target), nxt["maximum_pct"], old["verdict"]), where)
        for lead in LEADS:
            state, reason, bins = assess(w, traces, target, req, lead)
            arms = expected(old["verdict"], state, gap)
            if lead == 50:
                check((p["recent"], p["reason"], json.loads(p["bins_slots_peak_source_ue"])) ==
                      (state, reason, bins), "Refresh mismatch at " + where)
                check(all(p[k] == v for k, v in arms.items()), "Decision mismatch at " + where)
                if i in (31, 34):
                    print(where, f'{target}% to {nxt["maximum_pct"]}% | frozen',
                          old["verdict"], old["reason"], old["slot_counts"], "| recent",
                          state, reason, "|", p["refresh"])
                    print("  Before next request [-250,-150), [-150,-50) ms", bins)
            if lead == 0:
                check([b[1] for b in bins] == json.loads(nxt["prior_peaks"])
                      and min(b[0] for b in bins) >= 50, "Prior check differs at " + where)
            decision = arms["refresh"]
            detail.append(dict(run=key, previous=i, next=i+1, lead_ms=lead,
                               old=old["verdict"], recent=state, reason=reason,
                               bins_slots_peak_source_ue=json.dumps(bins), eligibility=decision,
                               changed=int(decision != p["refresh"])))
            sweep[lead].update([decision])
    for k in ("recent", "reason", "masked", "no_refresh", "refresh"):
        check(dict(Counter(p[k] for p in pairs)) == record[k], f"{key} count mismatch {k}")
    blocked = [p for p in pairs if p["refresh"] != "RESERVED"]
    check(len(blocked) == 1 and all(blocked[0][k] == str(v)
          for k, v in record["blocked_pair"].items()), "Blocked pair mismatch")
    check([round(n, 3) for n in (min(gaps), median(gaps), max(gaps))] ==
          record["gap_ms_min_median_max"], "Gap summary differs")
    return detail


def main(base, replay, output):
    report = json.loads(checked(DATA / "wp3_readback_laptop_20261219.json",
        "2adbf9111a87e89287fe4f3a1466387fd03faf6062651232885f4f120a67db13"))
    checked(HERE / "wp3_readback_replay.py", report["replay_sha256"])
    checked(replay / "readback.sha256", report["readback_manifest_sha256"])
    subprocess.run(["sha256sum", "-c", "readback.sha256"], cwd=replay, check=True)
    check((replay / "environment.txt").read_text().splitlines()[:2] ==
          [report["commit"], report["utc"]], "Replay provenance mismatch")
    pairs = saved.rows(replay / "pairs.csv")
    check(len(pairs) == 98, "Expected 98 pairs")
    one = json.loads(checked(DATA / "wp2_holdout_20261217.json",
        "7d1830672ce52b6d377107860b36d279e8e738c8e8eb69684969d1bce41970b7"))
    two = json.loads(checked(DATA / "wp2_replication_20261218.json",
        "04ce0bd64e72af0b2721fb7ea18ad4037c87c919a82ba55c697fe6edef718b1a"))
    roots = [base / "wp2-frozen-Bpzrlj", base / "wp2-radio-87OUWY/replication-2"]
    check(not output.exists() and not output.is_symlink() and all(
        d.resolve() not in output.resolve().parents for d in [replay, *roots]), "Choose a new external CSV")
    for i, (root, public) in enumerate(zip(roots, (one, two)), 1):
        saved.check_manifests(root, public)
        saved.compare(saved.rows(root / "capture/results.csv"), public, two, f"run{i}")
        for name, digest in SOURCES.items():
            checked(root / name, digest)
    print("Bin columns | populated slots, peak PRBs, source Mbps, UE Mbps")
    detail = []
    sweeps = [{lead: Counter() for lead in LEADS} for _ in roots]
    with TemporaryDirectory() as tmp:
        for name, digest in SOURCES.items():
            (Path(tmp) / name).write_bytes(checked(roots[0] / name, digest))
        sys.path.insert(0, tmp)
        import wp2 as w
        for j, root in enumerate(roots):
            key = "run" + str(j+1)
            detail.extend(audit_run(w, root, key, pairs[49*j:49*(j+1)],
                                    report["runs"][key], sweeps[j]))
    for k in ("recent", "masked", "no_refresh", "refresh"):
        check(dict(Counter(p[k] for p in pairs)) == report["total"][k], "Total mismatch " + k)
    print("Matched all 98 pairs and 294 recorded decisions at the 50 ms reference.")
    print("Lead ms | eligible run1 run2 | lost vs 50 | gained vs 50 | recent UNKNOWN | divergence flags")
    for lead in LEADS:
        group = [r for r in detail if r["lead_ms"] == lead]
        check(len(group) == 98, "Missing lead rows")
        lost = sum(r["changed"] for r in group if r["eligibility"] == "STATE_BLOCKED")
        gained = sum(r["changed"] for r in group if r["eligibility"] == "RESERVED")
        print(f"{lead:7} | {sweeps[0][lead]['RESERVED']:8}/49 {sweeps[1][lead]['RESERVED']:2}/49 |",
              lost, "|", gained, "|", sum(r["recent"] == "UNKNOWN" for r in group),
              "|", sum(r["recent"] == "DIVERGED" for r in group))
    print("Run 2 pair 31->32 | lead ms, populated slots, recent reason")
    for r in detail:
        if r["run"] == "run2" and r["previous"] == 31:
            print(r["lead_ms"], [b[0] for b in json.loads(r["bins_slots_peak_source_ue"])], r["reason"])
    w.save_csv(output, detail)
    print("Exploratory eligibility only. Zero lead is a diagnostic. Review any divergence flag separately.")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: audit_wp3_readback.py EVIDENCE_BASE ORIGINAL_REPLAY NEW_CSV")
    main(*map(Path, sys.argv[1:]))
