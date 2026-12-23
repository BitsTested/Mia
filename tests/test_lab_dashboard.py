"""Local report generation uses aggregates and cannot substitute for longitudinal trials."""
from contextlib import redirect_stderr
from html.parser import HTMLParser
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from qa.cognitive.dashboard import main, read, render, write_observation


def sample(**changes):
    return dict(checkpoint="test-a", utc="2026-12-23T12:15:24Z", scope="synthetic hosted", series="E",
                metrics={"reasoning_accuracy": 0.75, "peak_memory_mib": 1500, "gpu_percent": None}) | changes


class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.issues = []
        self.anchors = set()
        self.targets = set()

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "link", "img", "iframe", "form", "object"):
            self.issues.append(tag)
        for k, v in attrs:
            if k == "href" and v.startswith("#"):
                self.anchors.add(v[1:])
            elif k == "id":
                self.targets.add(v)
            elif k in ("href", "src") or k.startswith("on"):
                self.issues.append(k)


class DashboardTests(TestCase):
    def test_offline_markup_and_independent_metrics(self):
        output = render([sample(metrics={"memory_recall": 1, "speech_wer": 1.25,
                                          "latency_p90_s": .042, "gpu_percent": None,
                                          "cpu_percent": 28, "failures": 0, "database_bytes": 9000})])
        self.assertIn("100.00%", output)
        self.assertIn("125.00%", output)  # WER can exceed 100 percent due to insertions.
        self.assertIn("0.042 s", output)
        self.assertIn("9,000 B", output)
        self.assertIn("28%", output)
        self.assertIn('aria-label="unmeasured"', output)
        self.assertIn('class="latest">0<', output)
        self.assertIn("Unreported measures", output)
        self.assertNotIn("<svg", output)
        self.assertNotIn("composite", output.lower())

    def test_escaped_aggregate_labels_and_unrelated_fields_omitted(self):
        adversary = '<script>alert("prompt")</script><img src=x onerror="1">'
        output = render([sample(scope=adversary, checkpoint=adversary, experience=adversary,
                                prompt="private message", metrics=dict(custom_label=adversary))])
        audit = Audit()
        audit.feed(output)
        self.assertEqual(audit.issues, [])
        self.assertEqual(audit.targets, audit.anchors)
        self.assertIn("&lt;script&gt;", output)
        self.assertNotIn("private message", output)
        self.assertIn("default-src 'none'", output)

    def test_distinct_clock_and_arm_history(self):
        rows = [sample(), sample(simulated=True, elapsed_hours=24, milestone="24 hours"),
                sample(simulated=True, elapsed_hours=1), sample(series="A"), sample(scope="fixture audio")]
        output = render(rows)
        self.assertEqual(output.count("<section "), 4)
        self.assertIn("24 hours · recorded", output)
        self.assertIn("90 days · unrecorded", output)
        self.assertIn("Simulated +1 h", output)
        self.assertEqual(output.count("<svg "), 2)
        self.assertEqual(output, render(list(reversed(rows))))

    def test_changes_and_gaps(self):
        rows = [sample(experience="clean"), sample(experience="prior corrections", utc="2026-12-24T10:00:00+01:00"),
                sample(experience="prior corrections", utc="2026-12-25T09:00:00Z", checkpoint="test-b",
                       metrics={"reasoning_accuracy": None}),
                sample(experience="session 6", utc="2026-12-26T09:00:00Z", checkpoint="test-c")]
        output = render(rows[::-1])
        self.assertIn("State changed", output)
        self.assertIn("Revision changed", output)
        self.assertIn("Both changed", output)
        self.assertIn("2026-12-24T09:00:00Z", output)
        self.assertEqual(output.count("<line "), 2)  # Both trends break before the missing visit.
        self.assertNotIn("Simulated +", output)

    def test_invalid_or_ambiguous_records_fail_before_rendering(self):
        for change in (dict(utc="2026-12-23"), dict(simulated=1), dict(simulated=True),
                       dict(elapsed_hours=-1), dict(metrics=dict(url=[])), dict(metrics={}),
                       dict(metrics={"<script>": 0.5}), dict(metrics=dict(strict_accuracy=95)),
                       dict(metrics=dict(failures=1.5)), dict(metrics=dict(trials=True)),
                       dict(metrics=dict(latency_median_s=float("nan")))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                render([sample(**change)])
        with self.assertRaises(ValueError):
            render([sample(), sample(utc="2026-12-23T13:15:24+01:00")])
        with self.assertRaises(ValueError):
            render([])

    def test_revision_scope_and_clock_boundaries(self):
        paired = render([sample(), sample(series="A")])
        self.assertEqual(paired.count("<article>"), 1)
        for delta in [dict(scope="b"), dict(checkpoint="test-b"), dict(simulated=True, elapsed_hours=0)]:
            self.assertNotIn("<article>", render([sample(), sample(series="A", **delta)]))

    def test_visit_record_has_no_unrelated_fields(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "visit.json"
            write_observation(path, sample(owner_name="not public", utc="2026-12-23T20:30:00+03:00"))
            record = read(path)
            self.assertNotIn("owner_name", record)
            self.assertEqual(record["utc"], "2026-12-23T17:30:00Z")
            self.assertIn("75.00%", render([record]))
            with self.assertRaises(FileExistsError):
                write_observation(path, sample())

    def test_file_limits_and_no_overwrite(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "sample.json"
            output = Path(directory) / "lab.html"
            source.write_text('{"k":1,"k":2}', encoding="utf8")
            with self.assertRaises(ValueError):
                read(source)
            source.write_bytes(b"a"*65537)
            with self.assertRaises(ValueError):
                read(source)
            source.write_text(json.dumps(sample()), encoding="utf8")
            with patch.object(sys, "argv", ["dashboard.py", str(source), "--output", str(output)]):
                main()
                original = output.read_bytes()
                self.assertEqual(original.decode().replace("\r\n", "\n"), render([sample()]))
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    main()
                self.assertEqual(output.read_bytes(), original)
