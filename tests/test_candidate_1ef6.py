import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mia_diagnostics import export, measurement_window, turn_measurements
from mia_mind import LocalModel
from mia_runtime_probe import PINNED_TAG
from mia_physics import qualitative_physics


class PhysicsTests(unittest.TestCase):
    def test_fixed_input_and_fixed_load_have_different_consequences(self):
        fixed_input = "How does pressure change in an ideal hydraulic press if the output area doubles? The applied force and the input area are fixed."
        fixed_load = "¿Cómo cambian el esfuerzo y la carrera en un gato hidráulico ideal si reducimos el área de salida? La carga, la altura y el área de entrada son constantes."
        self.assertIn("pressure stays the same and the output force doubles", qualitative_physics(fixed_input, "en"))
        self.assertIn("esfuerzo de entrada aumenta y la carrera de entrada disminuye", qualitative_physics(fixed_load, "es"))

    def test_deformation_and_gauge_reference_are_conditional(self):
        check = "Can the wall of a flexible sealed gas vessel collapse when its gas cools and outside pressure falls?"
        rigid = "What happens to the gauge in a rigid sealed air vessel if room pressure rises at fixed temperature?"
        self.assertIn("do not determine", qualitative_physics(check, "en"))
        self.assertIn("If the gauge uses the outside pressure", qualitative_physics(rigid, "en"))

    def test_flotation_compares_weights_and_keeps_the_assumption(self):
        check = "¿Cómo cambia el calado de una barcaza que flota si retiramos parte de su carga?"
        self.assertIn("Si sigue flotando libremente", qualitative_physics(check, "es"))
        self.assertIn("El peso del agua desplazada iguala el peso total", qualitative_physics(check, "es"))

    def test_unbounded_and_structured_requests_keep_normal_routing(self):
        for check in (
            "What happens inside an ideal hydraulic press if output area doubles?",
            "What happens in an ideal hydraulic press if output area doubles and the input area also changes?",
            "What happens in a rigid sealed gas vessel when it cools? Return JSON.",
            "Why does my tank release gas when it heats?",
            "How does pressure change in a flexible sealed air vessel that cools?",
            "How much cargo can a raft carry before it floods?",
        ):
            with self.subTest(check=check):
                self.assertIsNone(qualitative_physics(check, "en"))

    def test_spanish_budget_only_changes_with_the_optional_physics_reference(self):
        with patch("mia_mind.build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"message":{"content":"Respuesta de prueba."}}'
            for guard, language, question, capacity in (
                (True, "es", "¿Cómo cambia la presión en un sistema hidráulico ideal al mantener fija el área del pistón de entrada y aumentar el empuje aplicado?", 384),
                (False, "es", "¿Cómo cambia la presión en un sistema hidráulico ideal al mantener fija el área del pistón de entrada y aumentar el empuje aplicado?", 256),
                (True, "en", "How does pressure change in a hydraulic jack?", 256),
                (True, "es", "¿Cómo puedo cuidar mi jardín?", 256),
            ):
                with self.subTest(guard=guard, language=language, question=question):
                    model = LocalModel(PINNED_TAG, scoped_prompt=True, reusable_prefix=True, reasoning_guard=guard)
                    model.answer(question, {"language": language})
                    request = json.loads(opener.return_value.open.call_args.args[0].data)
                    self.assertEqual(request["options"]["num_predict"], capacity)


class DiagnosticWindowTests(unittest.TestCase):
    def test_window_exports_visible_audio_and_residency_without_input_details(self):
        model = {"wall_seconds": 1.2, "eval_tokens_per_second": 5.0,
                 "acceleration": {"requested_options": {"num_gpu": 37}, "effective_options": {"num_gpu": 0},
                                  "fallback_reason": "undocked_or_power_unknown", "sampled_runner_backend": "cpu",
                                  "allocation_after": {"cpu_bytes": 1400, "gpu_bytes": 0, "user_path": "private"}}}
        pipeline = {"neural_answer_attempts": 1, "worker_complete_from_input_ms": 1400}
        cold = turn_measurements(pipeline, {"first_audio_ready_ms": 1300}, model, {}, runner_after=2)
        warm = turn_measurements(pipeline, {}, model, {}, runner_before=2, runner_after=2)
        unknown = turn_measurements(pipeline, {}, model, {})
        cancelled = turn_measurements(pipeline, {}, model, {}, invalidated=True)
        failed = turn_measurements(dict(pipeline, speech_failed=True), {}, model, {})
        local = turn_measurements({"neural_answer_attempts": 0}, {}, {}, {})
        voice = turn_measurements({"input": "voice", "asr_total_ms": 85}, {}, {}, {})
        events = [measurement_window({}, {}, 1), cold, measurement_window({}, {}, 2),
                  dict(cold, _turn_started_at=5), warm, unknown, cancelled, failed, local, voice]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "MIA-VERSION.txt").write_text("0.9.2\n")
            path = root / "diagnostics.json"
            export(path, root, {}, events, {5: 1350})
            data = path.read_text()
        self.assertNotIn("_turn_started_at", data)
        self.assertNotIn("private", data)
        report = json.loads(data)
        start = report["latest_measurement_window"]
        self.assertEqual(start["start"]["number"], 2)
        self.assertEqual(start["cancellations"], 1)
        self.assertEqual(start["failures"], 1)
        self.assertEqual(start["transcription_ms"]["median"], 85)
        self.assertTrue(all(row["count"] == 1 for row in start["completed"].values()))
        self.assertEqual(start["completed"]["runner_started"]["first_visible_reply_ms"]["p95"], 1350)
        self.assertEqual(report["turns"][3]["requested_options"]["num_gpu"], 37)
        self.assertEqual(report["turns"][3]["effective_options"]["num_gpu"], 0)
        self.assertEqual(report["turns"][3]["post_request_sample"]["backend"], "cpu")
