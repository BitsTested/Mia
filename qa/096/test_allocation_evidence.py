"""Exercise the isolated QA command, including the Windows evidence-loss failure."""
from contextlib import redirect_stdout
from importlib import import_module
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG

probe = import_module("qa.094.cpu_profiles")


class AllocationEvidence(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.report = Path(folder.name) / "result.json"
        self.log = Path(folder.name) / "log"
        self.log.touch()
        self.calls = []
        self.loaded = False

    def run_probe(self, *, fail_status=False, fail_request=False, control=False):
        def sample(endpoint, port):
            if endpoint == "version":
                return {"version": "0.15.6"}
            if endpoint == "tags":
                return {"models": [{"name": PINNED_TAG, "digest": PINNED_DIGEST}]}
            self.assertEqual(endpoint, "ps")
            if self.loaded and self.calls[-1] == 8 and fail_status:
                raise TimeoutError("no status")
            return {"models": [{"name": PINNED_TAG, "size": 123, "size_vram": 0}] if self.loaded else []}

        def dispatch(request, timeout):
            body = json.loads(request.data)
            self.loaded = "options" in body
            if self.loaded:
                self.assertEqual(timeout, 45)
                self.calls.append(body["options"].get("num_thread"))
                if self.calls[-1] == 8 and fail_request:
                    raise TimeoutError("no inference")
            return BytesIO(b'{"done":true, "eval_count":1}')

        argv = ["probe", str(Path(__file__).resolve().parents[2]), str(self.report),
                "--port", "19365", "--log", str(self.log), "--allocation"]
        if control:
            argv.append("--control-only")
        with (patch.object(sys, "argv", argv), patch.object(sys, "path", sys.path.copy()),
              patch("mia_runtime._local_json", side_effect=sample),
              patch.object(probe, "build_opener") as opener, redirect_stdout(StringIO())):
            opener.return_value.open.side_effect = dispatch
            probe.main()

    def test_preserves_generator_outcome_and_fails_if_status_read_times_out(self):
        for failed, outcome in ((False, "completed"), (True, "timed_out")):
            with self.subTest(outcome=outcome):
                self.calls.clear()
                with self.assertRaises(TimeoutError):
                    self.run_probe(fail_status=True, fail_request=failed)
                data = json.loads(self.report.read_text())["profiles"]
                self.assertEqual(len(data), 6)
                self.assertEqual(data[-1]["name"], "cpu8-8192")
                self.assertTrue(all(len(p["turns"]) == 2 for p in data[:-1]))
                self.assertEqual(len(self.calls), 11)
                self.assertEqual(self.calls.count(8), 1)
                turn, = data[-1]["turns"]
                self.assertEqual(turn["outcome"], outcome)
                self.assertEqual(turn["status_error"], "TimeoutError")
                self.assertEqual(turn["after"], {"placement": "unknown"})
                self.assertGreaterEqual(turn["wall_seconds"], 0)

    def test_healthy_allocation_does_not_lose_any_control_or_repeat_turns(self):
        self.run_probe()
        data = json.loads(self.report.read_text())["profiles"]
        self.assertEqual([p["name"] for p in data], [
            "cpu4-8192", "cpu-auto-8192", "cpu4-4096", "cpu4-2048", "cpu4-batch256", "cpu8-8192"])
        self.assertEqual(len(self.calls), 12)
        for p in data:
            self.assertEqual([r["trial"] for r in p["turns"]], ["cold", "warm"])
            self.assertTrue(all(r["after"]["placement"] == "cpu" for r in p["turns"]))

    def test_control_only_never_runs_the_stress_arm(self):
        self.run_probe(control=True)
        self.assertEqual(self.calls, [4, 4])
