"""Public evidence checks, synthetic policy tests and a temporary lab layout."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r1_january_review as review


class January(unittest.TestCase):
    def setUp(self):
        self.receipt = review.read("wp2_pair_review_laptop_20261222.json")
        self.codec = review.read("r1_d4_codec_20261220.json")
        self.groups = review.read("control_fields_reconstructed/fields.json")["groups"]

    def test_replay(self):
        self.assertEqual(review.run(), json.loads(review.REPORT.read_bytes()))

    def test_maximum_and_median(self):
        for key in ("all", "both_verified"):
            with self.subTest(key=key):
                self.receipt[key][2] += 1
                with self.assertRaisesRegex(ValueError, "Laptop delivery"):
                    review.paired(self.receipt)
                self.receipt[key][2] -= 1

    def test_no_extra_trial(self):
        self.receipt["new_trials"] = 1
        with self.assertRaisesRegex(ValueError, "Laptop comparison"):
            review.paired(self.receipt)

    def test_positions(self):
        result = review.inputs_by_message(self.codec, self.groups)
        slots = [3, 6, 8, 15, 17, 28, 30, 34, 39, 50]
        self.assertEqual(result["positions_with_two_matches"], dict(run1=slots, run2=slots, pilot=[2]))
        self.assertEqual(result["matching_proposals_within_grid"], [100, 101])
        self.assertEqual((result["two_matches"], result["scheduled_requests"]), (21, 102))

    def test_message_change_preserves_length(self):
        self.codec["sweep"][-1][-1] = self.codec["sweep"][-3][-1]
        with self.assertRaisesRegex(ValueError, "Proposal or message"):
            review.inputs_by_message(self.codec, self.groups)

    def test_missing_proposal(self):
        self.codec["sweep"].pop()
        with self.assertRaises(ValueError):
            review.inputs_by_message(self.codec, self.groups)

    def test_changed_decoded_quota(self):
        self.groups["pilot"][1][3] = 20
        with self.assertRaisesRegex(ValueError, "Archived field"):
            review.inputs_by_message(self.codec, self.groups)

    def test_policy_and_binding(self):
        self.assertEqual(review.approvals()["synthetic_cases"], [
            [100, 100, "ACCEPT", "ISSUED"], [100, 101, "REJECT", "POLICY"],
            [101, 100, "REJECT", "APPROVAL_BINDING"], [101, 101, "ACCEPT", "POLICY"]])

    def test_scenario_scope(self):
        d2 = review.read("r1_d2_control_20261219.json")
        d3 = review.read("r1_d3_pilot_20261219.json")
        timing = review.read("r1_d3_timing_20261219.json")
        d2["report"]["second_writer_established"] = True
        with self.assertRaisesRegex(ValueError, "D2 scope"):
            review.scenarios(d2, d3, timing)
        d2["report"]["second_writer_established"] = False
        timing["timing"]["source_counts"] = [365, 365]
        with self.assertRaisesRegex(ValueError, "D3 scope"):
            review.scenarios(d2, d3, timing)

    def test_local_files_and_replacement(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            base = Path(tmp)
            shutil.copytree(review.E/"wp2_paired_20261222", base/"r1-paired-effects-6JnQNe")
            shutil.copytree(review.E/"control_fields_reconstructed", base/"r1-control-fields-FKlro3")
            docs = {}
            for folder, name, record, field in [
                ("r1-d2-control-08tXrZ", "comparison", "r1_d2_control_20261219", "comparison_manifest_sha256"),
                ("r1-d3-timing-Mzlp4N", "audit", "r1_d3_timing_20261219", "audit_manifest_sha256"),
                ("r1-d4-codec-EateH1", "codec", "r1_d4_codec_laptop_20261220", "reported_manifest_sha256")]:
                path = base/folder
                path.mkdir()
                contents = (review.E/"r1_d4_codec_20261220.json").read_bytes() if name == "codec" else b"{}"
                (path/(name+".json")).write_bytes(contents)
                listing = f"{sha256(contents).hexdigest()}  {name}.json\n".encode()
                (path/(name+".sha256")).write_bytes(listing)
                docs[record+".json"] = {field: sha256(listing).hexdigest()}
            read = review.read
            with patch.object(review, "read", lambda name: docs[name] if name in docs else read(name)):
                review.laptop(base)
                (base/"r1-d3-timing-Mzlp4N/audit.sha256").write_text("replaced")
                with self.assertRaisesRegex((ValueError, RuntimeError), "Unexpected audit"):
                    review.laptop(base)


if __name__ == "__main__":
    unittest.main()
