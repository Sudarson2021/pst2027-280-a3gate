"""Public tests of the reconstructed receipt and anonymous transport partitions."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp3_transport_review as audit


class TransportReview(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(audit.META.read_bytes())
        self.report = self.doc["report"]
        self.rows = audit.scope.receipt()

    def test_public_reference(self):
        self.assertEqual(audit.verify(), (5151, 55, 52, 2450, 0))

    def test_original_layout_and_replacement(self):
        files = audit.reconstruct(self.doc)
        with TemporaryDirectory() as name:
            folder = Path(name)
            for key, data in files.items():
                (folder / key).write_bytes(data)
            self.assertEqual(audit.verify(folder), audit.verify())
            for key, data in files.items():
                path = folder / key
                path.write_bytes(data[:-1])
                with self.assertRaises(ValueError):
                    audit.verify(folder)
                path.write_bytes(data)
            (folder / "summary.txt").unlink()
            with self.assertRaises(ValueError):
                audit.verify(folder)

    def test_rehashed_transcript(self):
        self.doc["summary"][0] += " changed"
        modified = ("\n".join(self.doc["summary"]) + "\n").encode()
        self.doc["reconstructed_entries"]["summary.txt"] = audit.digest(modified)
        with self.assertRaises(ValueError):
            audit.reconstruct(self.doc)

    def test_unevidenced_claims(self):
        self.doc["new_trials"] = 1
        with self.assertRaises(ValueError):
            audit.reconstruct(self.doc)
        self.report["writer_authority"] = "VERIFIED"
        with self.assertRaises(ValueError):
            audit.review(self.report, self.rows)

    def test_invalid_spans(self):
        for spans in ([[True, 2]], [[1, True], [2, 1]], [[2, 2]], [[1, 1]], [[1, 3]],
                      [[1, 1], [1, 1]], [[1, 0], [2, 2]], [[1, -1], [2, 3]]):
            with self.subTest(spans=spans), self.assertRaises(ValueError):
                audit.expand(dict(spans=spans, context_count=len(spans)), 2)

    def test_shift_boundary_same_total(self):
        self.report["grouping"]["ack_direction"]["spans"][:2] = [[1, 49], [2, 51]]
        with self.assertRaises(ValueError):
            audit.review(self.report, self.rows)

    def test_wrong_counts(self):
        self.report["grouping"]["request_direction"]["with_ids"]["distinct"] = 101
        with self.assertRaises(ValueError):
            audit.review(self.report, self.rows)

    def test_same_counts_reordered(self):
        self.rows[0], self.rows[50] = self.rows[50], self.rows[0]
        with self.assertRaises(ValueError):
            audit.review(self.report, self.rows)

    def test_synthetic_reuse(self):
        # Two matching ID triplets can share endpoints despite belonging to different runs.
        rows = [self.rows[0], self.rows[50]]
        self.assertEqual(audit.overlaps(rows, [1, 1])[0], (1, 1, 1, 1, 1))
        self.assertEqual(audit.overlaps(rows, [1, 2])[0], (1, 1, 1, 0, 0))
        with self.assertRaises(ValueError):
            audit.overlaps(rows, [1])


if __name__ == "__main__":
    unittest.main()
