import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_d4_local as d4


class LocalQuota(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = d4.run()
        cls.rows = {row["case"]:row for row in cls.report["rows"]}

    def test_grid(self):
        self.assertEqual(len(self.rows), self.report["cases"])
        self.assertEqual(len(self.rows), 113)
        self.assertEqual([self.rows[f"pct_{i}"]["quota"] for i in range(101)], list(range(101)))
        self.assertEqual(self.report["results"], {"POLICY":98, "SCHEMA":10, "RESERVED":5})

    def test_boundary_reasons(self):
        for name, reason in (("below_zero","SCHEMA"), ("pct_0","POLICY"), ("pct_19","POLICY"),
                             ("pct_20","RESERVED"), ("pct_21","POLICY"), ("pct_99","POLICY"),
                             ("pct_100","RESERVED"), ("above_hundred","POLICY"),
                             ("integer_last","POLICY"), ("integer_limit","SCHEMA")):
            self.assertEqual(self.rows[name]["result"], reason)

    def test_no_coercion(self):
        for name in ("true","false","string","float","fraction","null","array","object"):
            row = self.rows[name]
            self.assertEqual((row["stage"],row["result"]), ("issue","SCHEMA"))

    def test_reopened_ledger(self):
        for row in self.rows.values():
            reserved = row["case"] in {"pct_20","pct_35","pct_50","pct_75","pct_100"}
            self.assertEqual(row["reservations"], int(reserved))
            self.assertEqual(row["reopened_target"], "PENDING" if reserved else "VERIFIED")

    def test_detect_incorrect_state(self):
        with patch.object(d4.monitor, "reserve", return_value="RESERVED"):
            with self.assertRaisesRegex(ValueError, "state matched=False"):
                d4.run()

    def test_reference(self):
        path = Path(__file__).resolve().parents[1]/"evidence"/"r1_d4_local_20261220.json"
        self.assertEqual(json.dumps(self.report, sort_keys=True),
                         json.dumps(json.loads(path.read_text()), sort_keys=True))


if __name__ == "__main__":
    unittest.main()
