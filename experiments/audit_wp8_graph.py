"""Check the two original graph batches offline and count inclusive timing thresholds."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "evidence/wp8"
DEV = DATA / "graph_development"
LAPTOP = DATA / "graph_laptop_20261219.json"
SIZES = (10, 100, 1000)
STAGES = ("encode_hash_ns", "verify_ns", "graph10_ns", "graph100_ns", "graph1000_ns")
BUDGETS = (25, 50)
N = 1000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path, summary):
    report = json.loads((path/"graph.json").read_text())
    samples = path/"graph.csv"
    require(digest(samples) == report["samples_sha256"], "Graph CSV digest differs")
    for field in ("environment", "nearest_rank_ns"):
        require(report[field] == summary[field], "Published record differs at "+field)
    env = report["environment"]
    require(env["script_sha256"] == digest(HERE/"wp8_graph.py"), "Different graph driver")
    require((env["measured"], env["warmup"], env["pool_per_size"]) == (N,20,5), "Plan")
    with samples.open(newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == ["trial","replica","first_size",*STAGES], "Columns")
        rows = [{k:int(v) for k,v in r.items()} for r in reader]
    require(len(rows) == N, "Expected 1,000 complete rows")
    for i, row in enumerate(rows):
        require((row["trial"],row["replica"],row["first_size"]) ==
                (i+1, i%5, SIZES[i%3]), f"Trial order at row {i+1}")
    for field in STAGES:
        a = sorted(r[field] for r in rows)
        require(a[0] > 0 and dict(p50=a[499], p95=a[949], p99=a[989], max=a[999]) ==
                report["nearest_rank_ns"][field], "Rank check failed for "+field)
    return rows


def describe(values, ms):
    cutoff = ms * 1_000_000
    flags = [t >= cutoff for t in values]
    longest = streak = 0
    for hit in flags:
        streak = streak+1 if hit else 0
        longest = max(longest, streak)
    return dict(ge=sum(flags), equal=sum(t == cutoff for t in values),
                longest=longest, lt=len(flags)-sum(flags))


def analyse(host, rows):
    for size in SIZES:
        field = f"graph{size}_ns"
        values = [row[field] for row in rows]
        for ms in BUDGETS:
            result = describe(values, ms)
            blocks = [describe(values[i:i+100], ms)["ge"] for i in range(0, N, 100)]
            require(len(blocks)==10 and sum(blocks)==result["ge"], "Block totals")
            yield dict(host=host, events=size, threshold_ms=ms, n=len(values),
                       minimum_ns=min(values), maximum_ns=max(values), **result,
                       **{f"block_{i}": n for i, n in enumerate(blocks, 1)})


def original(folder, report):
    require(digest(folder/"graph.sha256") == report["manifest_sha256"], "Laptop manifest differs")
    subprocess.run(["sha256sum","-c","graph.sha256"], cwd=folder, check=True)
    require((folder/"commit.txt").read_text().strip() == report["source_commit"], "Source commit")
    return load(folder/"run", report)


def main(folder, output):
    require(not output.exists() and not output.is_symlink()
            and all(root.resolve() not in output.resolve().parents for root in (folder, DATA)),
            "Choose a new output CSV outside both archives")
    require(digest(LAPTOP) == "40d7920d1323a0066097e8a0d1c918128b0edba45de3807ff814a701fa73d3b1",
            "Laptop summary changed")
    require(digest(DEV/"graph.json") == "629f202d54cb452675fc5ae4d08d1977c3241a0519c8d08475d142060ecb7734",
            "Development report changed")
    development = load(DEV, json.loads((DEV/"graph.json").read_text()))
    laptop = original(folder, json.loads(LAPTOP.read_text()))
    results = list(analyse("development", development)) + list(analyse("laptop", laptop))
    require(Counter(r["host"] for r in results) == {"development":6, "laptop":6}, "Grid")
    print("Verified 5,000 times per host and the original laptop manifest.")
    print("Host | events | ms | below | at or above | exactly equal | longest consecutive at or above")
    for r in results:
        print(" | ".join(str(r[k]) for k in ("host","events","threshold_ms","lt","ge","equal","longest")))
        if r["events"] == 100:
            print("  Counts in consecutive blocks of 100", [r[f"block_{i}"] for i in range(1,11)])
    with output.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print("Exploratory thresholds applied to archived synthetic timings. No new workloads or live deadlines.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_graph_directory", type=Path)
    parser.add_argument("new_csv", type=Path)
    args = parser.parse_args()
    main(args.original_graph_directory, args.new_csv)
