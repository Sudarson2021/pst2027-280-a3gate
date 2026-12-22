"""Reproduce the December evidence for the 8 January review. No live I/O."""
import argparse
from collections import defaultdict
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp2_pair_review as wp
import wp3_bindings as binding
import wp3_monitor as monitor
from r1_d3_scope import manifest

read, check, E = wp.read, wp.check, wp.E
REPORT = E/"r1_january_review_20261222.json"


def paired(review):
    doc = read("wp2_paired_20261222.json")
    ref, groups = wp.public(doc)
    rows = wp.parse(wp.receipt(doc, E/"wp2_paired_20261222"))
    delivery = wp.describe(wp.compare(rows, ref, groups, doc))
    check(review["original_manifest_sha256"] == wp.PIN and review["csv_byte_match"] is True
          and review["original_files_matched"] == 5 and review["new_trials"] == 0
          and review["tests_passed"] == review["tests_total"] == 10
          and review["exact_peak_bins"] == doc["exact_peak_bins"], "Laptop comparison")
    for label, item in delivery.items():
        check(review[label] == [item["pairs"], item["different_counts"], item["median_absolute_gap_kbps"],
                                item["maximum_absolute_gap_kbps"], *item["maxima"][0]]
              and item == doc["delivery_kbps"][label], "Laptop delivery")
    check(ref["holdout"]["verified_streaks"] == [{"start": 1, "end": 50, "count": 50}]
          and ref["g2"]["confirmed_divergence"] is False, "Run 2 streak")
    return groups, doc["commands"]


def scenarios(d2, pilot, timing):
    totals = d2["report"]["comparison"]["all"]
    check(d2["report"]["source"] == "WP2_DIRECT" and d2["report"]["second_writer_established"] is False
          and d2["service_observation"]["approved_second_writer"] == "UNVERIFIED"
          and totals["qualified"] == 96 and totals["planned"] == 98, "D2 scope")
    check(timing["pilot_manifest_sha256"] == pilot["pilot_manifest_sha256"]
          and timing["decision"] == pilot["decision"] == "INCONCLUSIVE"
          and timing["ue_scope_continuity"] == pilot["observations"]["scope"] == "UNESTABLISHED"
          and pilot["observations"]["pre_qualified"] is False
          and pilot["windows"]["last_before_stop"]["band"] == "UNKNOWN"
          and timing["timing"]["source_counts"] == [0, 0]
          and [b[2] for b in pilot["windows"]["last_before_stop"]["bins"]] == [0, 0], "D3 scope")
    return {"D2": "SECOND_WRITER_UNVERIFIED", "D3": pilot["decision"]}


def inputs_by_message(codec, groups):
    # A reverse lookup within this exact grid, never a claim about original user input.
    header, refs = wp.pairs.frames.references()
    check(codec["header_sha256"] == header and codec["e2ap_requests"] == 0, "Codec scope")
    proposals = defaultdict(list)
    for i, row in zip(range(-1, 102), codec["sweep"], strict=True):
        q = min(100, max(0, i))
        check(row[:5] == [i, 0, q, 0, 79] and refs.get(row[5]) == q, "Proposal or message")
        proposals[row[5]].append(i)
    choices = {refs[d]: values for d, values in proposals.items()}
    check(len(choices) == 101 and [v for v in choices.values() if len(v)>1] == [[-1,0],[100,101]],
          "Unexpected message groups")
    ambiguous = {}
    for name, group in groups.items():
        positions = []
        for index, row in enumerate(group, 1):
            i, scheduled, low, q, dedicated = row
            check(i == index and low == dedicated == 0 and scheduled == q and q in (20,35,50,75,100),
                  "Archived field")
            if len(choices[q]) > 1:
                positions.append(i)
        ambiguous[name] = positions
    return { "scheduled_requests": sum(map(len, groups.values())),
             "matching_proposals_within_grid": choices[100],
             "positions_with_two_matches": ambiguous,
             "two_matches": sum(map(len, ambiguous.values())) }


def approvals():
    buf = StringIO()
    with redirect_stdout(buf):
        binding.main()
    actual = json.loads(buf.getvalue())
    reference = read("wp3_bindings_20261218.json")
    for key in ("script_sha256", "checks", "passed", "total"):
        check(actual[key] == reference[key], "A1-A3 regression")
    keys = {actor: binding.Ed25519PrivateKey.generate()
            for actor in ("sensor", "planner", "critic", "human", "gate")}
    public = {name: key.public_key() for name,key in keys.items()}
    base = binding.Candidate("run-A", "cell-A", 100)
    candidates = {q: replace(base, maximum_pct=q) for q in (100, 101)}
    chains = {q: monitor.chain_for(keys, quota=q) for q in candidates}
    rows = []
    for signed, candidate in candidates.items():
        sig = binding.approve(keys["human"], candidate)
        for proposed, other in candidates.items():
            predicate = binding.check_approval(public["human"], other, sig)
            chain = (*chains[proposed][:3], chains[signed][3])
            try:
                monitor.issue(public, {"gate":keys["gate"]}, chain, monitor.NOW, "test")
                decision = "ISSUED"
            except monitor.Denied as exc:
                decision = str(exc)
            rows.append([signed, proposed, predicate, decision])
    return {"A1_A3_checks_including_clean": actual["passed"],
            "columns": ["signed_max_pct", "proposed_max_pct", "isolated_binding", "monitor_issue"],
            "synthetic_cases": rows}


def run():
    groups, verdicts = paired(read("wp2_pair_review_laptop_20261222.json"))
    status = scenarios(read("r1_d2_control_20261219.json"), read("r1_d3_pilot_20261219.json"),
                       read("r1_d3_timing_20261219.json"))
    return dict(as_of="2026-12-22", wp2_commands=verdicts, run2_consecutive_verified=50, **status,
                D4="LIVE_OPEN", message_review=inputs_by_message(read("r1_d4_codec_20261220.json"), groups),
                approval_regression=approvals(), new_radio_trials=0, G2="OPEN",
                limits="The 21 matches are scheduled 100% values. No 101% dispatch is inferred. "
                       "Synthetic approvals test local decisions only. No confirmed acknowledged divergence.")


def laptop(base):
    # Pin each checksum list before checking any of its members.
    for folder, name, record, field in [
        ("r1-d2-control-08tXrZ", "comparison", "r1_d2_control_20261219", "comparison_manifest_sha256"),
        ("r1-d3-timing-Mzlp4N", "audit", "r1_d3_timing_20261219", "audit_manifest_sha256"),
        ("r1-d4-codec-EateH1", "codec", "r1_d4_codec_laptop_20261220", "reported_manifest_sha256")]:
        manifest(base/folder, name+".sha256", read(record+".json")[field])
        print(name, "manifest and listed files matched")
    check((base/"r1-d4-codec-EateH1/codec.json").read_bytes() == (E/"r1_d4_codec_20261220.json").read_bytes(),
          "Laptop codec report")
    wp.pairs.receipt(read("r1_control_fields_20261221.json"), base/"r1-control-fields-FKlro3")
    check(wp.archive(base/"r1-paired-effects-6JnQNe") == (E/"wp2_paired_20261222/paired.csv").read_bytes(),
          "Laptop paired counts")
    print("Field and paired receipts matched. Five prior manifests checked.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lab", type=Path, help="Also verify original archives under this directory")
    ap.add_argument("--output", type=Path, help="New JSON file for local evidence")
    args = ap.parse_args()
    if args.lab:
        laptop(args.lab)
    report = run()
    raw = (json.dumps(report, indent=2)+"\n").encode()
    check(raw == REPORT.read_bytes(), "January review differs from published report")
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(raw)
    print("WP2", report["wp2_commands"], "| run 2 consecutive", report["run2_consecutive_verified"])
    print("D2", report["D2"], "| D3", report["D3"], "| D4", report["D4"])
    print("Scheduled 100% with two matching grid proposals", report["message_review"]["two_matches"],
          "of", report["message_review"]["scheduled_requests"])
    print("A1-A3 and clean control", report["approval_regression"]["A1_A3_checks_including_clean"], "matched")
    print(*report["approval_regression"]["columns"])
    for row in report["approval_regression"]["synthetic_cases"]:
        print(*row)
    print("G2 OPEN. No new radio trial. No 101% dispatch inferred.")
