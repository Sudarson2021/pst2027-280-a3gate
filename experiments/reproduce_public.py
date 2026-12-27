"""Offline checks for a public checkout. No Docker, E2 or private lab inputs."""
import argparse
from collections import Counter
import csv
from decimal import Decimal
from hashlib import sha256
from io import StringIO
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "evidence"


def check(condition, what):
    if not condition:
        raise ValueError(what)


def load(name):
    return json.loads((E / (name + ".json")).read_text())


def integrity():
    seen = set()
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        path = (ROOT / name).resolve()
        check(path.is_relative_to(ROOT) and path not in seen, name)
        check(sha256(path.read_bytes()).hexdigest() == digest, name)
        seen.add(path)
    check(Path(__file__).resolve() in seen, "Missing entry point")
    print("Verified", len(seen), "files against SHA256SUMS")


def series(out):
    record = load("wp1/r1_benign_20261217")
    data = record["plot_data_csv"]
    check(set(data) == {"du_grants_100ms.csv", "e2_and_effect_markers.csv",
                        "ue_payload_100ms.csv"}, "plot inputs")
    for name, contents in data.items():
        check(sha256(contents.encode()).hexdigest() == record["plot_input_sha256"][name], name)

    def bins(name, window):
        return [r for r in csv.DictReader(StringIO(data[name]))
                if Decimal(window["window_start_s"]) <= Decimal(r["start_s"])
                and Decimal(r["end_s"]) <= Decimal(window["window_end_s"])]

    check(len(record["steady_windows"]) == 4, "windows")
    for window in record["steady_windows"]:
        du = bins("du_grants_100ms.csv", window)
        ue = bins("ue_payload_100ms.csv", window)
        peak = max(int(r["peak_newtx_prbs"] or 0) for r in du)
        rate = median(Decimal(r["ue_udp_payload_mbps"]) for r in ue)
        check(len(ue) == window["ue_bins"] and peak == window["peak_new_dl_grant_prbs"]
              and rate == Decimal(window["median_ue_udp_payload_mbps"]), window["stage"])
        print(window["stage"], peak, "PRBs,", rate, "Mbit/s")
    matrix = load("wp1/r1_benign_matrix_20261217")["attempts"]
    check(Counter((r["prior_pct"], r["maximum_pct"]) for r in matrix)
          == Counter(permutations([20, 35, 50, 75, 100], 2)), "transition grid")
    check(all(r["transport"] == "ACK" and r["effect"] == "observed"
              for r in matrix), "matrix")
    print("WP1 derived data matched, including all 20 directed transitions")
    if out is not None:
        out.mkdir(exist_ok=False)
        for name, contents in data.items():
            (out / name).write_bytes(contents.encode())


def aggregates():
    one, two = load("wp2_holdout_20261217"), load("wp2_replication_20261218")
    totals = {key: sum(r["holdout"]["verdicts"][key] for r in (one, two))
              for key in ("VERIFIED", "UNKNOWN", "DIVERGED")}
    check(totals == two["combined"]["verdicts"] and sum(totals.values()) == 100, "WP2")
    print("WP2 published holdouts", totals)
    d2 = load("r1_d2_control_20261219")["runs"]
    wp3 = load("wp3_readback_laptop_20261219")["runs"]
    counts = Counter()
    for run in ("run1", "run2"):
        grid = {(i, i+1) for i in range(1, 50)}
        excluded = {(a, b) for a, b, _ in d2[run]["exclusions"]}
        b = wp3[run]["blocked_pair"]
        blocked = (b["previous"], b["next"])
        check(len(excluded) == d2[run]["outcomes"].get("UNKNOWN", 0)
              and excluded <= grid and blocked in grid
              and wp3[run]["refresh"] == {"RESERVED": 48, "STATE_BLOCKED": 1}, run)
        for pair in grid:
            label = "unknown" if pair in excluded else "qualified"
            counts[label + ("_blocked" if pair == blocked else "_reserved")] += 1
    check(dict(counts) == load("r1_d2_attribution_laptop_20261220")["counts"], "D2 overlap")
    print("D2 x WP3 from published pair exceptions", dict(sorted(counts.items())))


def python(*args, capture=False):
    return subprocess.run([sys.executable, "-IB", *args], cwd=ROOT, check=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def reports(helper):
    for name, ref in (("wp3_handoff", "wp3_handoff_20261219"),
                      ("wp3_reconcile", "wp3_reconcile_20261219"),
                      ("wp7/check_boundaries", "wp7/boundaries_20261218")):
        check(python("experiments/" + name + ".py", capture=True)
              == (E / (ref + ".json")).read_bytes(), ref)
        print("Exact synthetic report match", ref)
    with TemporaryDirectory() as tmp:
        out = Path(tmp) / "results.json"
        python("experiments/r1_d4_local.py", out)
        check(out.read_bytes() == (E / "r1_d4_local_20261220.json").read_bytes(), "D4 local")
    meta = load("r1_d4_prepack_laptop_20261220")
    entries = meta["reconstructed_manifest_entries"]
    manifest = "".join(entries[k] + "  " + k + "\n" for k in
                       ("environment.txt", "tests.txt", "report.json", "summary.txt"))
    check(sha256(manifest.encode()).hexdigest() == meta["reported_manifest_sha256"]
          and sha256((E / meta["reference"]).read_bytes()).hexdigest() == entries["report.json"],
          "D4 manifest reconstruction")
    if helper is None:
        print("Optional D4 upstream helper replay skipped. Supply --helper to run it.")
        return
    sys.path.insert(0, str(ROOT / "experiments"))
    import r1_d4_prepack as pp
    ref = load("r1_d4_prepack_20261220")
    result = pp.compare(pp.isolate(helper.read_bytes()), load("r1_d4_local_20261220")["rows"])
    check(pp.SOURCE == ref["helper_sha256"] and all(ref[k] == v for k, v in result.items()),
          "D4 helper")
    print("D4 helper matched 103 maxima and two ordering controls. No DU or encoder executed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helper", type=Path, help="pinned e2sm_rc_module.py")
    parser.add_argument("--figure-dir", type=Path, help="new directory for the three derived CSVs")
    args = parser.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    integrity()
    series(args.figure_dir)
    aggregates()
    python("-m", "unittest", "discover", "-s", "experiments", "-p", "test_*.py")
    python("experiments/wp1/test_summarise_wp1.py")
    python("experiments/wp2_frozen/replay_synthetic.py")
    reports(args.helper)
    python("experiments/r1_d4_integer.py")
    python("experiments/r1_d4_message.py")
    python("experiments/r1_d3_guard.py")
    python("experiments/r1_d3_rehearsal.py")
    python("experiments/r1_d3_session.py")
    python("experiments/r1_d3_recover.py")
    python("experiments/r1_d3_attachment.py")
    python("experiments/audit_r1_d3_rehearsal.py")
    python("experiments/r1_d3_archive_record.py")
    python("experiments/r1_control_frames.py")
    python("experiments/r1_control_fields.py")
    python("experiments/r1_paired_effects.py")
    python("experiments/wp2_pair_review.py")
    python("experiments/r1_january_review.py")
    python("experiments/r1_writer_values.py")
    python("experiments/r1_d5_guard.py")
    python("experiments/r1_d5_review.py")
    python("experiments/wp3_guard_decisions.py")
    python("experiments/wp3_guard_review.py")
    python("experiments/r1_d4_trace.py")
    python("experiments/r1_d4_trace_receipt.py")
    python("experiments/wp3_byte_handoff.py")
    python("experiments/wp3_writer_authority.py")
    python("experiments/wp3_transport_scope.py")
    python("experiments/wp3_transport_review.py")
    python("experiments/wp3_signed_link.py")
    python("experiments/wp3_receipt_recovery.py")
    python("experiments/wp3_receipt_storage.py")
    python("experiments/wp3_storage_review.py")
    python("experiments/r1_d4_writer_review.py")
    python("experiments/r1_d4_order.py")
    python("experiments/r1_d4_attribution.py")
    python("experiments/wp3_plan_adapter.py")
    print("PASS. Public offline checks complete. No private capture replay or live control.")
