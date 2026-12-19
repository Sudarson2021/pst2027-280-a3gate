"""Graph regression checks, independent sample review and prior laptop reconciliation."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
DATA = HERE.parent/"evidence/wp8"
sys.path.insert(0, str(HERE))
import wp8_graph as graph
import test_wp8_local_timing as prior


def check_local(folder):
    report = json.loads((DATA/"local_laptop_20261219.json").read_text())
    manifest = folder/"local-timing.sha256"
    graph.require(sha256(manifest.read_bytes()).hexdigest() == report["manifest_sha256"],
                  "Original laptop manifest differs")
    subprocess.run(["sha256sum", "-c", manifest.name], cwd=folder, check=True)
    graph.require((folder/"commit.txt").read_text().splitlines() ==
                  [report["source_commit"], "Evidence filesystem "+report["filesystem"]], "Source")
    run = folder/"run"
    timing = json.loads((run/"timing.json").read_text())
    prior.verify(run, timing, "samples.csv")
    for field in ("environment", "nearest_rank_ns", "totals_ge_ms", "reopened_rows"):
        graph.require(timing[field] == report[field], "Laptop differs at " + field)
    rate = 1000*1e9/timing["batch_elapsed_ns"]
    graph.require(f"{rate:.3f}" == f'{report["serial_receipts_per_s"]:.3f}', "Receipt rate")
    print("Matched laptop manifest, 1,000 samples, summary and throughput.")


def review(folder):
    info = json.loads((folder/"graph.json").read_text())
    samples = folder/"graph.csv"
    graph.require(sha256(samples.read_bytes()).hexdigest() == info["samples_sha256"], "CSV digest")
    env = info["environment"]
    graph.require(env["script_sha256"] == sha256((HERE/"wp8_graph.py").read_bytes()).hexdigest(),
                  "Graph script digest")
    graph.require((env["warmup"], env["measured"], env["pool_per_size"]) == (20, 1000, 5),
                  "Unexpected plan")
    fields = ["encode_hash_ns", "verify_ns", "graph10_ns", "graph100_ns", "graph1000_ns"]
    with samples.open(newline="") as f:
        reader = csv.DictReader(f)
        graph.require(reader.fieldnames == ["trial","replica","first_size",*fields], "Columns")
        rows = [{k:int(v) for k,v in r.items()} for r in reader]
    graph.require(len(rows) == 1000, "Missing graph samples")
    for i, row in enumerate(rows):
        graph.require((row["trial"],row["replica"],row["first_size"]) ==
                      (i+1,i%5,(10,100,1000)[i%3]), "Order")
    for field in fields:
        times = sorted(r[field] for r in rows)
        ranks = dict(p50=times[499],p95=times[949],p99=times[989],max=times[999])
        graph.require(times[0] > 0 and ranks == info["nearest_rank_ns"][field], field)
    print("Verified 5,000 timings, size order, input rotation, ranks and maximums.")


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.keys = {name: graph.Ed25519PrivateKey.generate() for name in set(graph.ROLES.values())}
        self.public = {k:v.public_key() for k,v in self.keys.items()}
        self.events, self.run, self.quota, self.final = graph.generate(self.keys, 10, 0)

    def validate(self):
        return graph.validate(self.public, self.events, self.run, self.quota, 10)

    def change(self, i, **fields):
        body = dict(self.events[i][0], **fields)
        self.events[i] = body, self.keys[body["actor"]].sign(graph.commitment(body))

    def test_all_nodes_verified(self):
        for n in graph.SIZES:
            events, run, q, final = graph.generate(self.keys, n, 2)
            self.assertEqual(graph.validate(self.public, events, run, q, n), final)
            self.assertEqual(len(events), n)
            self.assertEqual(sum(len(b["parents"]) for b,_ in events), n)

    def test_truncation(self):
        self.events.pop()
        with self.assertRaisesRegex(ValueError, "scope"):
            self.validate()

    def test_last_signature(self):
        self.events[-1] = self.events[-1][0], bytes(64)
        with self.assertRaisesRegex(ValueError, "signature"):
            self.validate()

    def test_missing_claim_parent(self):
        self.change(6, parents=self.events[6][0]["parents"][:-1])
        with self.assertRaisesRegex(ValueError, "parents"):
            self.validate()

    def test_wrong_scope(self):
        self.change(0, run="other")
        with self.assertRaisesRegex(ValueError, "scope"):
            self.validate()

    def test_role(self):
        self.change(-1, actor="planner")
        with self.assertRaisesRegex(ValueError, "role"):
            self.validate()

    def test_false_claim(self):
        self.change(1, value=40)
        with self.assertRaisesRegex(ValueError, "claim"):
            self.validate()

    def test_objection(self):
        self.change(7, value=1)
        with self.assertRaisesRegex(ValueError, "objection"):
            self.validate()

    def test_wrong_action(self):
        self.change(-1, value=75)
        with self.assertRaisesRegex(ValueError, "action"):
            self.validate()

    def test_age(self):
        for tick in (899, 1001):
            self.change(0, tick=tick)
            with self.assertRaisesRegex(ValueError, "age"):
                self.validate()

    def test_bool_index(self):
        self.change(0, seq=False)
        with self.assertRaisesRegex(ValueError, "type"):
            self.validate()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] in ("--local","--review"):
        (check_local if sys.argv[1] == "--local" else review)(Path(sys.argv[2]))
    else:
        unittest.main()
