"""Check the published D4 laptop transcript and trace without a codec or private inputs."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "evidence"
META = E / "r1_d4_trace_laptop_20261222.json"
TRACE = E / "r1_d4_trace_20261222.json"
PIN = "1ec898764b093d17794d0476d781524959308826be96464b0bee4b0d93fcc06c"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def reconstruct(meta, raw):
    names = meta["test_names"]
    check(meta["tests_passed"] == meta["tests_total"] == len(names) == 7, "Test count")
    check(meta["reference"] == TRACE.name and meta["reference_byte_match"] is True, "Reference")
    check(meta["mode"] == meta["summary_lines"][0] == "Pinned encoder and decoder", "Mode")
    env = (f"{meta['commit']}\n{meta['utc']}\nPython {meta['python']} SQLite {meta['sqlite']}\n"
           f"cryptography {meta['cryptography']}\n")
    env += "".join(f"{pkg} {meta['packages'][pkg]}\n" for pkg in ("asn1tools", "bitstruct", "pyparsing"))
    tests = "".join(f"{n} (__main__.Trace.{n}) ... ok\n" for n in names)
    tests += f"\n{'-'*70}\nRan {len(names)} tests in {meta['test_seconds']:.3f}s\n\nOK\n"
    files = {"environment.txt": env.encode(), "tests.txt": tests.encode(), "trace.json": raw,
             "summary.txt": ("\n".join(meta["summary_lines"]) + "\n").encode()}
    entries = {k: sha256(v).hexdigest() for k, v in files.items()}
    check(entries == meta["reconstructed_entries"], "Reconstructed file digests")
    listing = "".join(f"{v}  {k}\n" for k, v in entries.items()).encode()
    check(sha256(listing).hexdigest() == meta["reported_manifest_sha256"] == PIN, "Manifest")
    return {**files, "trace.sha256": listing}


def compare(meta, report):
    rows = report["rows"]
    check(meta["cases"] == report["cases"] == len(rows) == 46, "Case count")
    check(Counter(r["result"] for r in rows) == report["outcomes"] == meta["outcomes"], "Outcomes")
    check(sum(r["pack_stage_calls"] for r in rows) == meta["pack_stage_calls"] == 10, "Pack calls")
    check(sum(r["reservations"] for r in rows) == meta["reopened_reservations"] == 5, "Reservations")
    check(report["e2ap_requests"] == meta["e2ap_requests"] == 0
          and report["live_d4"] == meta["live_d4"] == meta["G2"] == "OPEN"
          and report["radio_effect"] == meta["radio_effect"] == "UNMEASURED", "Scope")
    # Compare each substituted record with the clean row for the same candidate.
    clean = {r["proposed_max"]: r for r in rows if r["result"] == "RESERVED"}
    check(set(clean) == {20, 35, 50, 75, 100}, "Allowed maxima")
    fields = ("proposal_id", "candidate_id", "approved_candidate_id", "approval_id", "capability_id")
    for r in rows:
        if r["result"] not in ("INPUT_MISMATCH", "OUTPUT_MISMATCH"):
            continue
        control = clean[r["proposed_max"]]
        check(all(r[k] == control[k] for k in fields), "Different approval content")
        check((control["reservations"], control["reopened_state"]) == (1, "PENDING")
              and (r["reservations"], r["reopened_state"]) == (0, "VERIFIED"), "Ledger")
        if r["result"] == "INPUT_MISMATCH":
            check((r["proposed_max"], r["adapter_input"], r["pack_stage_calls"], r["output"])
                  == (100, 101, 0, None), "Input stop")
        else:
            check(r["output"] == clean[r["substituted_output_max"]]["output"]
                  and r["output"] != control["output"], "Substituted output")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Original 22 December laptop output directory")
    args = parser.parse_args()
    meta, raw = json.loads(META.read_bytes()), TRACE.read_bytes()
    files = reconstruct(meta, raw)
    compare(meta, json.loads(raw))
    print("Reconstructed four entries and matched the reported manifest", PIN)
    if args.archive:
        for name, expected in files.items():
            check((args.archive / name).read_bytes() == expected, name)
        print("Supplied directory matched the manifest and all four files.")
    print("46 synthetic cases on two hosts. Six substitutions matched their controls on approval content.")
    print("Receipt check only. No encoder or radio access. Live D4 and G2 remain open.")
