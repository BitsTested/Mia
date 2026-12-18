"""Replay redacted 0.9.5 decisions. No recording or user transcript is available."""
import json
import hashlib
import sys
import tempfile
from types import SimpleNamespace
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_acceleration import (AllyRequestPolicy, CPU_FALLBACK, GIB, Z2_A, context_requirement,
                              compact_hybrid_admitted)
from mia_diagnostics import comparison_measurements
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel
from mia_runtime import LocalRuntime, quick_performance_benchmark
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
import mia_voice
import mia_neural_voice as neural


HOST = dict(device=Z2_A, operating_system="Windows", logical_cpus=8)
INVENTORY = {"models": [dict(name=PINNED_TAG, digest=PINNED_DIGEST)]}


def sample(resident=False):
    return dict(ollama_version="0.15.6", runtime_trial=True, runtime_verified_owned=True,
                requested_vulkan=True, owned_launch_vulkan_setting="1", external_power=False,
                battery_percent=66 if resident else 67, os_visible_ram_bytes=10413916160,
                available_ram_bytes=1875775488 if resident else 4047654912,
                available_commit_bytes=11078361088 if resident else 15128346624,
                radeon_vulkan_discovered=True, integrated_radeon_vulkan=True, devices_before_filtering=1,
                engine_cpu_slots=8, resident_models_count=int(resident), runner_generation=1 if resident else None,
                backend="cpu" if resident else None, runner_threads=4, runner_batch=512, offloaded_layers=0,
                total_layers=37, allocation=dict(placement="cpu", digest=PINNED_DIGEST,
                    context_length=2048, model_bytes=3193119744, gpu_bytes=0) if resident else {"placement":"not_loaded"})


class ControlledAllocation(TestCase):
    def test_floor_includes_the_whole_model_and_unchanged_reserves(self):
        for power, minimum, commit in [(True, 45*GIB//8, 6*GIB), (False, 53*GIB//8, 7*GIB)]:
            cold = sample() | dict(external_power=power, available_ram_bytes=minimum, available_commit_bytes=commit)
            self.assertTrue(compact_hybrid_admitted(cold, small_comparison=True))
            self.assertFalse(compact_hybrid_admitted(cold))
            for bad in (dict(available_ram_bytes=minimum-1), dict(available_commit_bytes=commit-1),
                        dict(devices_before_filtering=2), dict(software_vulkan=True),
                        dict(integrated_radeon_vulkan=False), dict(requested_vulkan=False),
                        dict(external_power=False, battery_percent=34), dict(resident_models_count=1)):
                self.assertFalse(compact_hybrid_admitted(cold | bad, small_comparison=True))
        self.assertFalse(compact_hybrid_admitted(sample(), small_comparison=True))
        self.assertFalse(compact_hybrid_admitted(sample(True), reuse=True, small_comparison=True))

    def compare(self, before, *, change=None):
        runtime = LocalRuntime(managed_cache=Path("fixture"), port=11771)
        def snap(n):
            if snap.count in (0, 6):
                snap.count += 1
                return before
            snap.count += 1
            allocation = dict(digest=PINNED_DIGEST, placement="hybrid" if n else "cpu",
                              context_length=2048, model_bytes=3162449920, gpu_bytes=337867776 if n else 0)
            return before | dict(resident_models_count=1, runner_generation=3, runner_batch=128,
                                 backend="vulkan" if n else "cpu", offloaded_layers=n,
                                 allocation=allocation) | ((change or {}) if n else {})
        snap.count = 0
        with patch.object(runtime, "verified_owned", return_value=True), \
                patch.object(runtime, "runtime_json", return_value=INVENTORY), \
                patch.object(runtime, "release_for_comparison", return_value=True), \
                patch.object(LocalModel, "answer", side_effect=["violet-731", "azul-482", "orange-629"]*2) as calls:
            report = quick_performance_benchmark(Mock(), managed_comparison=runtime, snapshot=snap)
        return report, calls.call_count

    def test_redacted_pressure_cpu_only_and_safe_matched_arms(self):
        blocked, count = self.compare(sample())
        self.assertEqual(count, 3)
        self.assertEqual([r["requested"]["num_gpu"] for r in blocked["results"]], [0])
        before = sample() | dict(available_ram_bytes=53*GIB//8)
        safe, count = self.compare(before)
        self.assertEqual(count, 6)
        self.assertEqual([r["preset"] for r in comparison_measurements(safe)], ["cpu-4", "hybrid-4"])
        self.assertEqual([r["requested"] for r in safe["results"]],
                         [dict(num_ctx=2048, num_batch=128, num_thread=4, num_gpu=n) for n in (0,4)])
        for change in (dict(runner_batch=512), dict(available_ram_bytes=3*GIB), dict(backend="cpu"),
                       dict(software_vulkan=True), dict(external_power=True), dict(offloaded_layers=0)):
            failed, count = self.compare(before, change=change)
            self.assertEqual(count, 4)
            self.assertFalse(failed["results"][1]["all_quality_pass"])


class SpeechRecovery(TestCase):
    def test_sequential_retry_is_distinct_from_overlap_and_binds_verification(self):
        renderer = neural.WarmVoiceRenderer()
        renderer.engine = "Dora"
        renderer.process = renderer.verified_process = Mock()
        renderer.process.poll.return_value = None
        with patch.object(neural.sys, "platform", "win32"), \
                patch.object(renderer, "render", return_value=SimpleNamespace(returncode=3)) as render:
            neural.prepare_neural("Second sentence.", "Dora", "en", renderer=renderer, warm_only=True)
            self.assertTrue(render.call_args.kwargs["warm_only"])
            neural.prepare_neural("Second sentence.", "Dora", "en", renderer=renderer)
            self.assertFalse(render.call_args.kwargs.get("warm_only"))
            self.assertTrue(render.call_args.kwargs["require_verified"])
        renderer.process.poll.return_value = 1
        with patch.object(neural.subprocess, "Popen") as spawn:
            self.assertNotEqual(renderer.render("Retry.", "Dora", "en", require_verified=True).returncode, 0)
            spawn.assert_not_called()

    def test_detector_and_segment_script_disagree_no_review_or_personal_memory(self):
        speech = Mock(last_record_metrics={}, last_decode_metrics={})
        speech.transcribe.return_value = mia_voice.Transcript("อยู่", "es", .22)
        with tempfile.TemporaryDirectory() as home:
            ui = DesktopSession(Path(home)/"script.db", model=object(), speech=speech)
            try:
                with self.assertRaisesRegex(ValueError, "No supported speech"):
                    ui.listen(Mock())
                self.assertIsNone(ui.pending)
                self.assertFalse(ui.mind.session_turns)
                self.assertEqual(speech.transcribe.call_count, 1)
                self.assertIn("asr_total_ms", ui.pipeline_timings)
            finally:
                ui.close()
        for text in ("¿Qué pasó?", "Hello 王", "21"):
            self.assertTrue(mia_voice.supported_transcript(mia_voice.Transcript(text, "es", .5)))

    def test_unsupported_autodetect_uses_current_clip_once_and_still_needs_review(self):
        for target, opposite, phrase in (("es", "en", "No quiero."), ("en", "es", "No thanks.")):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as home:
                audio = object()
                speech = mia_voice.LocalSpeech()
                speech.model = Mock()
                speech.record = Mock(return_value=audio)
                def fail_if_decoded():
                    raise AssertionError("unsupported language should not be decoded")
                    yield
                detected = SimpleNamespace(language="ja", language_probability=.36,
                                           all_language_probs=[("ja",.36),(target,.27),(opposite,.08)])
                retry = SimpleNamespace(language=target, language_probability=1.0)
                speech.model.transcribe.side_effect = [
                    (fail_if_decoded(), detected), ([SimpleNamespace(text=phrase)], retry)]
                ui = DesktopSession(Path(home)/"voice.db", model=object(), speech=speech)
                try:
                    ui.mind.language = opposite
                    review = ui.listen(Mock())
                    self.assertEqual(speech.model.transcribe.call_count, 2)
                    self.assertEqual(speech.model.transcribe.call_args.kwargs["language"], target)
                    self.assertEqual(review["language_probability"], 0.0)
                    self.assertEqual(review["original"], phrase)
                    self.assertTrue(review["recognition_retry"])
                    self.assertFalse(ui.mind.session_turns)
                    self.assertIsNotNone(ui.pending)
                    self.assertEqual(ui.mind.language, opposite)
                finally:
                    ui.close()

    def test_weak_missing_or_corrupt_scores_retain_existing_retry(self):
        for scores in (None, [], [("en",.4)], [("es",.3), ("en",.24)],
                       [("es",.09), ("en",.01)], [("es",float("nan")),("en",.3)],
                       [("en",.1),("en",.2),("es",.6)], [("en",.5),("es",False)]):
            self.assertIsNone(mia_voice._supported_retry_language(scores))

    def test_cold_dora_never_receives_text_or_becomes_warm_on_failed_integrity(self):
        with tempfile.TemporaryDirectory() as home:
            folder = Path(home)
            name = "dummy.onnx"
            (folder/name).write_bytes(b"bad")
            (folder/"Dora.ready").touch()
            child = Mock()
            child.poll.return_value = None
            renderer = neural.WarmVoiceRenderer()
            with patch.object(neural, "BASE", folder), patch.object(neural, "env_python", return_value=Path(sys.executable)), \
                    patch.object(neural, "ASSETS", {"Dora": ((name, ""),)}), \
                    patch.object(neural, "ASSET_INTEGRITY", {name: (3,hashlib.sha256(b"yes").hexdigest())}), \
                    patch.object(neural.sys, "platform", "win32"), \
                    patch.object(neural.subprocess, "Popen", return_value=child) as spawn:
                self.assertIsNone(neural.prepare_neural("Hello.", "Dora", "en", renderer=renderer))
                spawn.assert_called_once()
                child.stdin.write.assert_not_called()
                child.terminate.assert_called_once()
                self.assertFalse(renderer.is_warm("Dora"))
                self.assertIsNone(renderer.process)

    def test_microphone_filter_matches_previous_polyphase_onset_and_tail(self):
        try:
            import numpy as np
            from scipy.signal import resample_poly
        except ImportError:
            self.skipTest("Optional microphone stack unavailable")
        from math import gcd
        for rate in (8000, 16000, 32000, 44100, 48000, 96000, 192000):
            with self.subTest(rate=rate):
                signal = np.random.default_rng(71).uniform(-.95,.95,rate//2+7).astype(np.float32)
                signal[0], signal[-1] = .92, -.78
                factor = gcd(rate,16000)
                expected = resample_poly(signal,16000//factor,rate//factor)
                observed = mia_voice._microphone_16k(signal,rate)
                self.assertEqual(observed.dtype, np.float32)
                np.testing.assert_allclose(observed, expected, atol=1e-6, rtol=0)


class PhysicalTurn(TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.model = LocalModel(PINNED_TAG, ordinary_prompt=True, stream=True)
        self.model.runner_options = dict(CPU_FALLBACK)
        self.session = DesktopSession(Path(home.name)/"sample.db", model=self.model, speech=object())
        self.addCleanup(self.session.close)
        for record in ("My full name is Izzy S. Jones.", "My favorite music is jazz.",
                       "My favorite color is red.", "My favorite book is the Odyssey.",
                       "My workshop has a copper roof.", "I have a blue bike.", "I have a cat named Vega."):
            self.session.respond("/remember "+record, Mock())
        self.session.respond("/goal grow a vegetable garden", Mock())
        self.report = sample()
        self.model.request_policy = AllyRequestPolicy(HOST, lambda:(self.report, INVENTORY), Mock())

    def send(self, text, lang="en"):
        def receive(request, timeout):
            self.assertEqual(timeout, 180)
            self.report = sample(True)
            return BytesIO(b'{"message":{"content":"One unverified reply."},"done":true,"done_reason":"stop"}\n')
        with patch.object(self.model, "_connect", side_effect=receive) as request:
            self.session.respond(text, Mock(), voice_language=lang)
        request.assert_called_once()
        return json.loads(request.call_args.args[0].data)

    def test_incidental_matches_do_not_expand_two_turn_runner(self):
        for lang, second in (("en", "Could you help me choose a color for a poster about a music festival?"),
                             ("es", "¿Me ayudas a elegir un libro para leer en el tren este fin de semana?"),
                             ("en", "Why does the sky turn red just before sunset?"),
                             ("en", "What name do people give a group of bees?"),
                             ("en", "How do you keep a cat calm during a thunderstorm?"),
                             ("en", "Can you help me find a good book for my little sister?"),
                             ("en", "Do you have any ideas for my next book?"),
                             ("en", "Do you know a good way to teach a child how to tell time?"),
                             ("en", "What hobbies would you enjoy most in your free time?"),
                             ("es", "Pana, ¿me das una idea para pintar un mural?")):
            with self.subTest(second=second):
                self.session.mind.clear_context()
                self.report = sample()
                first = self.send("I like quiet places.")
                wire = self.send(second, lang)
                self.assertEqual(first["options"], wire["options"])
                self.assertEqual(wire["options"]["num_ctx"], 2048)
                self.assertEqual(wire["options"]["num_predict"], 256)
                self.assertEqual(wire["options"]["num_gpu"], 0)
                self.assertLessEqual(context_requirement(wire), 2048)
                self.assertIn(second, str(wire))
                for leaked in ("Izzy", "jazz", "Odyssey", "host_device", "calendar", "vegetable garden",
                               "blue bike", "Vega", "saved_operator_identity", "storage", "favorite color"):
                    self.assertNotIn(leaked, str(wire))
        self.assertIn("red", self.session.respond("What is my favorite color?", Mock())["text"])

    def test_general_topics_are_not_observation_requests(self):
        self.session.respond("/remember I work in a library.", Mock())
        for q in ("How does human memory work?", "How can I improve my memory for exams?",
                  "What music would help me get some work done?",
                  "How do I choose a battery for my car?", "Can you tell me a story about a computer?",
                  "Tell me the difference between time and space.", "How can I help a friend today?",
                  "¿Cómo funciona la memoria humana?", "¿Qué puedo cocinar hoy con frijoles?",
                  "¿Cómo le enseño a mi hija a leer un reloj?"):
            with self.subTest(q=q):
                self.session.mind.clear_context()
                self.session.mind.remember_turn("I like quiet places.", "What do you enjoy about them?")
                self.report = sample(True)
                wire = self.send(q, "es" if q.startswith("¿") else "en")
                for item in ("library", "host_device", "model_status", "local_time", "calendar", "Izzy"):
                    self.assertNotIn(item, str(wire))
                self.assertEqual(wire["options"]["num_ctx"], 2048)
        for q, field in (("How much memory is available?", "host_device"),
                         ("Do I have enough memory to run a game?", "host_device"),
                         ("¿Tengo suficiente memoria para abrir un juego?", "host_device"),
                         ("Where do I work?", "library"),
                         ("What time is it here?", "local_time"),
                         ("¿Cuánta batería me queda?", "host_device")):
            with self.subTest(q=q):
                self.session.mind.clear_context()
                wire = str(self.send(q, "es" if q.startswith("¿") else "en"))
                self.assertIn(field, wire)
                self.assertNotIn("blue bike", wire)
                self.assertNotIn("Vega", wire)

    def test_empty_evidence_followup_reuses_native_dialogue_with_full_budget(self):
        self.session.respond("/remember I work in a library.", Mock())
        for lang, start, question in (("en", "I want to learn new things.", "How does human memory work?"),
                                      ("es", "Quiero aprender cosas nuevas.", "¿Cómo funciona la memoria humana?")):
            with self.subTest(lang=lang):
                self.session.mind.clear_context()
                self.report = sample()
                first = self.send(start, lang)
                second = self.send(question, lang)
                self.assertEqual(first["messages"][0], second["messages"][0])
                self.assertEqual([m["role"] for m in second["messages"]], ["system","user","assistant","user"])
                self.assertEqual(second["messages"][1]["content"], start)
                self.assertEqual(second["messages"][-1]["content"], question)
                self.assertEqual(second["options"]["num_predict"], 256)
                self.assertEqual(second["options"]["num_ctx"], 2048)

    def test_explicit_evidence_and_local_observations_survive(self):
        self.assertIn("copper roof", str(self.send("How could I repair my workshop?")))
        self.session.mind.clear_context()
        device = self.send("How much battery is left?")
        self.assertIn("host_device", str(device))
        self.assertNotIn("Izzy", str(device))
        self.assertNotIn("character_identity", str(device))
        self.session.mind.clear_context()
        personal = self.send("Do you still remember my name?")
        self.assertIn("Izzy", str(personal))
        self.assertNotIn("host_device", str(personal))
        self.session.mind.clear_context()
        self.assertIn("curious", str(self.send("Tell me about your personality.")))
        self.session.mind.clear_context()
        self.assertNotIn("Izzy", str(self.send("Tell me about your name and how you got it.")))
        self.session.mind.clear_context()
        self.assertIn("Vega", str(self.send("How can I help my cat Vega during storms?")))
        self.session.mind.clear_context()
        naming = str(self.send("Can you suggest a new name for my cat?"))
        self.assertNotIn("Izzy", naming)
        self.assertIn("Vega", naming)
        for lang, question in (("en", "Can you read this aloud?"), ("es", "¿Puedes leer en voz alta?")):
            self.session.mind.clear_context()
            self.assertIn("voice_setup_checked", str(self.send(question, lang)))

    def test_explicit_long_content_and_output_budget_still_fit(self):
        for text in ("a"*2200, "é"*2400):
            wire = self.send(text)
            self.assertIn(text, str(wire))
            self.assertEqual(wire["options"]["num_ctx"], 8192)
            self.assertEqual(wire["options"]["num_predict"], 512)
