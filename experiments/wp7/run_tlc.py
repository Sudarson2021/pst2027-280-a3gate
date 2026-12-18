#!/usr/bin/env python3
"""Run the bounded WP7 pilot in disposable workspaces and retain full TLC output."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
JAR_HASH = "936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88"
FLAGS = ["-workers", "1", "-seed", "1", "-fp", "0", "-deadlock"]
# Full is an exhaustive safety search. Fault injections must fail a specific check.
MUTANTS = {
    "NoBinding": "P1", "NoSeparation": "P2", "NoGraph": "P3",
    "NoPolicyFence": "P1", "NoVersionFence": "P1", "NoExpiryFence": "P1",
    "NoAgeFence": "P3", "NoNonce": "P1", "NoView": "P5",
    "ForgetLedger": "Durable", "TrustAck": "Pending",
}
# These are reachability questions, excluded from the mutation denominator.
PROBES = {"BlindWindow": "NoGap", "TwoRuns": "BothNotSent", "DoubleSend": "P4"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def config(name):
    base = (HERE / "A3Gate.cfg").read_text(encoding="ascii")
    if name in MUTANTS:
        return base.replace('"Full"', f'"{name}"')
    if name == "DoubleSend":
        # Isolate P4 so P1 does not stop the search at the repeated reservation.
        return base.replace('"Full"', '"NoNonce"').split("INVARIANT")[0] + "INVARIANT P4\n"
    if name in PROBES:
        return base + "INVARIANT " + PROBES[name] + "\n"
    if name != "Full":
        raise ValueError(name)
    return base


def parse(name, log, code):
    expected = MUTANTS.get(name, PROBES.get(name))
    errors = re.findall(r"^Error: (.*)$", log, re.M)
    actions = re.findall(r"^State \d+: <(\w+) line ", log, re.M)
    if expected is None:
        ok = code == 0 and not errors and "Model checking completed. No error has been found." in log
    else:
        ok = (code == 12 and errors == [f"Invariant {expected} is violated.",
              "The behavior up to this point is:"] and actions and
              len(actions) + 1 == len(re.findall(r"^State \d+:", log, re.M)))
    counts = re.search(r"^(\d+) states generated, (\d+) distinct states found, "
                       r"(\d+) states left on queue\.", log, re.M)
    depth = re.search(r"depth of the complete state graph search is (\d+)\.", log)
    if not ok or not counts or not depth or "Finished in " not in log:
        raise RuntimeError(f"{name}: unexpected TLC output or exit {code}. See tlc-output.txt")
    generated, distinct, queued = map(int, counts.groups())
    if name == "Full" and queued != 0:
        raise RuntimeError("Incomplete Full search")
    return dict(name=name, violated=expected, generated=generated, distinct=distinct,
                queued=queued, depth=int(depth[1]), steps=len(actions) if expected else None,
                actions=actions)


def run(jar, out):
    if digest(jar) != JAR_HASH:
        raise ValueError("Unexpected TLC jar. Use the pinned release.")
    out.mkdir(exist_ok=False)
    java = subprocess.check_output(["java", "-version"], stderr=subprocess.STDOUT, text=True)
    summary = {"jar_sha256": JAR_HASH, "java": java.splitlines()[0], "inputs": {
        f: digest(HERE / f) for f in ("A3Gate.tla", "A3Gate.cfg", "run_tlc.py")},
        "flags": FLAGS, "runs": []}
    with (out / "tlc-output.txt").open("x", encoding="utf-8") as combined:
        for name in ("Full", *MUTANTS, *PROBES):
            cfg = config(name)
            with TemporaryDirectory(prefix="wp7-") as directory:
                work = Path(directory)
                shutil.copyfile(HERE / "A3Gate.tla", work / "A3Gate.tla")
                (work / "A3Gate.cfg").write_text(cfg, encoding="ascii")
                cmd = ["java", "-XX:+UseParallelGC", "-Xmx384m", "-cp", str(jar),
                       "tlc2.TLC", *FLAGS, "-config", "A3Gate.cfg", "A3Gate"]
                start = perf_counter_ns()
                result = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, timeout=180)
                wall_ms = (perf_counter_ns() - start) // 1_000_000
                combined.write(f"=== {name} ===\n{cfg}exit={result.returncode} wall_ms={wall_ms}\n")
                combined.write(result.stdout)
                combined.flush()
            row = parse(name, result.stdout, result.returncode)
            row["wall_ms"] = wall_ms
            summary["runs"].append(row)
            print(f"{name:16} {row['violated'] or 'PASS':12} "
                  f"distinct={row['distinct']:5} depth={row['depth']:2} "
                  f"steps={row['steps'] or '-'} wall_ms={wall_ms}", flush=True)
    summary["log_sha256"] = digest(out / "tlc-output.txt")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def compare(current, reference):
    for key in ("jar_sha256", "inputs", "flags"):
        if current[key] != reference[key]:
            raise ValueError(f"Changed {key}")
    def stable(report):
        return [{k: v for k, v in r.items() if k != "wall_ms"} for r in report["runs"]]
    if stable(current) != stable(reference):
        raise ValueError("TLC search or trace differed. Preserve both reports for review.")
    print("MATCH: search counts, depth, invariants and action traces. Timing excluded.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path)
    parser.add_argument("output", type=Path, help="New directory only")
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    report = run(args.jar.resolve(), args.output)
    print(f"Full search complete. {len(MUTANTS)} model variants detected, {len(PROBES)} probes witnessed.")
    if args.compare:
        compare(report, json.loads(args.compare.read_text(encoding="utf-8")))
