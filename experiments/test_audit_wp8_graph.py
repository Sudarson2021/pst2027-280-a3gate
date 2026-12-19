"""Regression checks with synthetic cutoffs and the original development batch."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_wp8_graph as a


class AuditTests(unittest.TestCase):
    def test_inclusive_boundary(self):
        for ms in a.BUDGETS:
            t = ms*1_000_000
            self.assertEqual(a.describe([t-1,t,t+1,t-1,t], ms),
                             dict(ge=3,equal=2,longest=2,lt=2))

    def test_cross_block_run(self):
        rows = [{"graph%s_ns"%n: (51 if 98<=i<102 else 20)*1_000_000
                 for n in a.SIZES} for i in range(1000)]
        for r in a.analyse("fixture", rows):
            self.assertEqual([r[k] for k in ("ge","longest","block_1","block_2")],[4,4,2,2])

    def test_development(self):
        rows = a.load(a.DEV, json.loads((a.DEV/"graph.json").read_text()))
        res = list(a.analyse("development", rows))
        self.assertEqual([r["ge"] for r in res], [0,0,5,0,1000,1000])
        self.assertTrue(all(r["ge"]+r["lt"]==1000 for r in res))

    def test_reject_changed_order_and_ranks(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            report = json.loads((a.DEV/"graph.json").read_text())
            csv = (a.DEV/"graph.csv").read_text()
            for data, expected in [(csv.replace("\n1,0,10,", "\n2,0,10,",1), "Trial order"),
                                   ("\n".join(csv.splitlines()[:-1]), "complete rows"),
                                   (csv, "Rank check")]:
                (path/"graph.csv").write_text(data)
                report["samples_sha256"] = sha256(data.encode()).hexdigest()
                if expected == "Rank check":
                    report["nearest_rank_ns"]["graph100_ns"]["p99"] += 1
                (path/"graph.json").write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, expected):
                    a.load(path, report)

    def test_preserve_existing_output(self):
        with TemporaryDirectory() as tmp:
            csv = Path(tmp)/"result.csv"
            csv.write_text("prior")
            with self.assertRaisesRegex(ValueError,"new output"):
                a.main(Path(tmp), csv)
            self.assertEqual(csv.read_text(),"prior")


if __name__ == "__main__":
    unittest.main()
