"""Offline negative controls for the release report. No inference in this test."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qa.experience.legacy_report import report
from qa.experience.native_replay import replay

RECORDS = Path("docs/roadmaps/evidence/096-experience")


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        # Synthetic metadata and an R2 copy exercise the file format only.
        self.grades = {}
        for source in (RECORDS/"legacy").glob("legacy-*/*.jsonl"):
            folder = self.root/source.parent.name
            folder.mkdir(exist_ok=True)
            for arm in ([source.stem, "candidate"] if source.stem == "R2" else [source.stem]):
                prefix, *turns, stop = map(json.loads, source.read_bytes().splitlines())
                prefix.update(arm=arm, harness="synthetic", run_id="test", attempt="1")
                if arm == "candidate":
                    prefix["source"] = "synthetic"
                for turn in turns:
                    self.grades[f'{arm}/{prefix["group"]}/{turn["index"]}'] = "partial"
                (folder/(arm+".jsonl")).write_text(
                    "".join(json.dumps(x)+"\n" for x in (prefix, *turns, stop)), encoding="utf8")
        self.path = self.root/"legacy-0/candidate.jsonl"

    def test_exact_original_and_replay(self):
        previous = RECORDS/"legacy"
        grades = json.loads((previous/"legacy-grades.json").read_bytes())
        self.assertEqual(json.loads(json.dumps(report(previous, grades))),
                         json.loads((previous/"legacy-summary.json").read_bytes()))
        self.assertEqual(json.loads(json.dumps(replay(RECORDS))), json.loads((RECORDS/"native-pair/results.json").read_bytes()))

    def test_no_implicit_candidate(self):
        for f in self.root.glob("*/candidate.jsonl"):
            f.unlink()
        with self.assertRaisesRegex(ValueError, "arms"):
            report(self.root)

    def test_stale_marks_and_incomplete_answer(self):
        panel = report(self.root)
        marks = dict(panel_sha256=panel["panel_sha256"], grades=self.grades)
        result = report(self.root, marks)
        self.assertEqual(set(result["within_host"]), {"0", "1"})
        self.assertEqual(result["within_host"]["0"]["R2"]["ordinary"]["median_pct"], 0)
        rows = list(map(json.loads, self.path.read_bytes().splitlines()))
        rows[1]["turn"] = "output_rejected"
        self.path.write_text("".join(json.dumps(x)+"\n" for x in rows), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "stale grades"):
            report(self.root, marks)
        updated = report(self.root)["within_host"]
        self.assertNotIn("median_pct", updated["0"]["R2"]["ordinary"])
        self.assertEqual(updated["0"]["R2"]["all"]["incomplete"], ["candidate/0/1"])
        self.assertEqual(updated["1"]["R2"]["all"]["median_pct"], 0)

    def test_workflow_failure(self):
        (self.path.parent/"failures.txt").write_text("synthetic")
        with self.assertRaisesRegex(ValueError, "failed arm"):
            report(self.root)

    def test_missing_workflow_identity(self):
        self.path.write_bytes(self.path.read_bytes().replace(b'"attempt": "1"', b'"attempt": null'))
        with self.assertRaisesRegex(ValueError, "workflow"):
            report(self.root)


if __name__ == "__main__":
    unittest.main()
