import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from mia_diagnostics import export, turn_measurements
from mia_mind import LocalModel
from mia_runtime import LocalRuntime
from mia_runtime_probe import PINNED_TAG
from mia_acceleration import eligible_version
from tools.install_managed_ollama import CANDIDATE_VERSION


class RuntimeTrialTests(unittest.TestCase):
    def test_external_engine_is_left_running(self):
        runtime = LocalRuntime()
        model = LocalModel(PINNED_TAG)
        with patch("mia_runtime.verify_candidate"), patch("mia_runtime._local_json", return_value={}), \
                patch.object(runtime, "close") as close:
            success, detail = runtime.select_runtime_trial(True, model, lambda _: None)
        self.assertFalse(success)
        self.assertIn("external", detail)
        close.assert_not_called()
        self.assertFalse(runtime.runtime_trial)

    def test_failed_candidate_start_restores_previous_selection(self):
        runtime = LocalRuntime()
        model = LocalModel(PINNED_TAG)
        runtime.vulkan_override = True
        options = dict(model.runner_options)
        observed = []

        def prepare(_, *, allow_unbound_timeout):
            self.assertTrue(allow_unbound_timeout)
            observed.append((runtime.runtime_trial, runtime.vulkan_override))
            return "unavailable" if runtime.runtime_trial else "ready"

        with patch("mia_runtime.verify_candidate"), patch("mia_runtime._local_json", return_value={}), \
                patch.object(runtime, "verified_owned", return_value=True), patch.object(runtime, "prepare", side_effect=prepare):
            success, detail = runtime.select_runtime_trial(True, model, lambda _: None)
        self.assertFalse(success)
        self.assertIn("restored (ready)", detail)
        self.assertEqual(observed, [(True, False), (False, True)])
        self.assertEqual(model.runner_options, options)

    def test_candidate_acceleration_needs_explicit_managed_trial(self):
        self.assertFalse(eligible_version({"ollama_version": CANDIDATE_VERSION}))
        self.assertTrue(eligible_version({"ollama_version": CANDIDATE_VERSION, "runtime_trial": True}))

    def test_owned_handoff_can_launch_after_timeout_only_if_port_is_unbound(self):
        for available in (False, True):
            with self.subTest(available=available), \
                    patch("mia_runtime.local_models", side_effect=[TimeoutError(), {PINNED_TAG}]), \
                    patch("mia_runtime.loopback_port_unbound", return_value=available), \
                    patch("mia_runtime.locate_ollama", return_value="ollama"), \
                    patch("mia_runtime.subprocess.Popen", return_value=Mock()) as launch:
                state = LocalRuntime().prepare(lambda _: None, allow_unbound_timeout=True)
                self.assertEqual(state, "ready" if available else "unavailable")
                self.assertEqual(launch.called, available)

    def test_export_excludes_inputs_and_identifiers(self):
        private = "private conversation, name and transcript"
        turn = turn_measurements({"input": private, "asr_total_ms": 800, "transcript": private},
                                 {"audio_pipeline": "coordinated", "first_audio_ready_ms": 150},
                                 {"prompt": private, "output_rejection": private, "eval_count": 15,
                                  "transport_failure": "timeout"}, {"num_thread": 4, "profile": private},
                                 (1, 128, 25))
        snapshot = {"backend": "cpu", "ollama_version": "0.15.6", "host": private,
                    "allocation": {"placement": "cpu", "cpu_bytes": 100, "path": private}}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "MIA-VERSION.txt").write_text("0.9.0\n")
            path = root / "diagnostics.json"
            export(path, root, snapshot, [turn])
            data = path.read_text()
        self.assertNotIn(private, data)
        report = json.loads(data)
        self.assertEqual(report["turns"][0]["runner_cache_sample"]["retained_tokens"], 128)
        self.assertEqual(report["turns"][0]["transport_failure"], "timeout")
        self.assertEqual(report["runtime"]["backend"], "cpu")
