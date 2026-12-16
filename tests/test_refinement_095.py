"""The 0.9.5 regression reproductions use disposable local data only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
import json

from mia_acceleration import (CPU_FALLBACK, GIB, Z2_A,
                              verified_vulkan_generation)
from mia_desktop_session import DesktopSession
from mia_gpu import EngineEvidence
from mia_mind import AnswerCancelled, LocalModel
from mia_runtime import LocalRuntime
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG


class ProfileContext(TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.model = LocalModel(PINNED_TAG, ordinary_prompt=True)
        self.session = DesktopSession(Path(home.name)/'test.db', model=self.model, speech=object())
        self.addCleanup(self.session.close)
        for entry in ('my full name is Mina T. Cole', 'my favorite color is green',
                      'my workshop has a blue door'):
            self.session.respond('Remember that ' + entry + '.', Mock())

    def wire(self, text, lang="en"):
        self.session.configure(lang, False, None)
        raw = b'{"message":{"content":"An unverified suggestion."},"done_reason":"stop"}'
        with patch.object(self.model, "_read_chat", return_value=raw) as chat:
            self.session.respond(text, Mock())
            chat.assert_called_once()
            return json.loads(chat.call_args.args[0].data)

    def test_unrelated_preference_no_longer_dispatches_the_profile_dump(self):
        self.session.mind.remember_turn("Why does a kite rise?", "Lifting force.")
        for text in ("Can you tell the color of a bicycle without seeing it?",
                     "Could anyone identify the colour of an umbrella without a photo?"):
            wire = self.wire(text)
            self.assertEqual(wire['options']['num_predict'], 256)
            self.assertEqual(wire['messages'][-1]['content'], text)
            self.assertLess(len(json.dumps(wire)), 1300)
            for leak in ("green", "Mina", "host_device", "kite"):
                self.assertNotIn(leak, str(wire))
        self.assertIn("green", self.session.respond("What is my favorite color?", Mock())["text"])

    def test_operator_testimony_retained_but_previous_guess_is_not_evidence(self):
        self.session.mind.remember_turn("My teacher is Nori.", "Their name might be Yuri.")
        wire = self.wire("¿Cómo se llama mi profesora?", "es")
        self.assertIn("Nori", str(wire))
        self.assertNotIn("Yuri", str(wire))
        self.assertIn("blue door", str(self.wire("What can you tell me about my workshop?")))

    def test_revisions_do_not_erase_the_question_or_constraints(self):
        first = "I have 20 minutes and an apple. What can I make?"
        self.wire(first)
        correction = "Actually I have no knife. What fits?"
        wire = self.wire(correction)
        self.assertIn(first, str(wire))
        self.assertEqual(wire["messages"][-1]["content"], correction)
        self.assertIn("correction", wire["messages"][0]["content"])
        self.assertEqual(self.session.mind.session_turns[-1]["user"], correction)

    def test_greeting_is_one_neural_call_and_never_swallows_a_second_task(self):
        self.assertNotIn("host_device", str(self.wire("How's your day going?")))
        self.assertEqual(self.model.last_metrics["route_reason"],"social_check_in")
        self.wire("How is your day going? Tell me about my workshop.")
        self.assertNotEqual(self.model.last_metrics["route_reason"],"social_check_in")


class ManagedRuntime(TestCase):
    def setUp(self):
        self.host = dict(device=Z2_A, operating_system="Windows", logical_cpus=8)
        self.inventory = {"models":[{"name":PINNED_TAG, "digest":PINNED_DIGEST}]}
        self.report = dict(runtime_verified_owned=True, runtime_trial=True,
            ollama_version="0.15.6", external_power=True, battery_percent=80,
            available_ram_bytes=9*GIB, radeon_vulkan_discovered=True, requested_vulkan=True,
            owned_launch_vulkan_setting="1", resident_models_count=0, allocation={"placement":"not_loaded"})
        self.runtime = LocalRuntime(managed_cache=Path("fixture"), port=11641)
        self.model = LocalModel(PINNED_TAG, ordinary_prompt=True)
        self.runtime.configure_ally(self.host,self.model,Mock())
        self.policy = self.model.request_policy
        self.model.runner_options = dict(CPU_FALLBACK)
        self.runtime.request_resources = lambda model: (dict(self.report), self.inventory)

    def request(self,size=48):
        return self.policy.before_payload(CPU_FALLBACK, {
            "messages":[{"role":"user","content":"x"*size}],"options":{"num_predict":256}})

    def test_cancelled_turn_does_not_quarantine_healthy_engine_or_retry(self):
        with patch.object(self.model,"_connect",side_effect=AnswerCancelled()) as send:
            with self.assertRaises(AnswerCancelled):
                self.model.answer("How are you?", {"language":"en"})
            send.assert_called_once()
        self.assertEqual(self.model.last_transport_failure,"cancelled")
        self.assertFalse(self.policy.speech_overlap_allowed())
        self.assertEqual(self.request()["num_gpu"],37)
        self.policy.after(False)
        self.assertEqual(self.request()["num_gpu"],0)

    def test_stable_runner_does_not_alternate_contexts_under_mixed_workload(self):
        self.report.update(resident_models_count=1, backend="cpu", offloaded_layers=0,
            runner_threads=4, radeon_vulkan_discovered=False,
            allocation=dict(placement="cpu",digest=PINNED_DIGEST,context_length=8192))
        self.assertEqual({self.request(n)["num_ctx"] for n in (40,5500)*50}, {8192})
        self.report["external_power"] = False
        self.assertEqual(self.request()["num_ctx"],4096)
        self.report.update(external_power=True, available_ram_bytes=3*GIB)
        self.assertEqual(self.request()["num_ctx"],4096)
        self.assertEqual(self.request(5100)["num_ctx"],8192)

    def test_restart_cannot_reuse_same_generation_from_the_previous_process(self):
        self.assertEqual(self.request()["num_gpu"],37)
        self.report.update(resident_models_count=1,backend="vulkan",runner_generation=1,
            offloaded_layers=37,allocation=dict(placement="gpu",context_length=4096,digest=PINNED_DIGEST,
            gpu_bytes=3*GIB,model_bytes=3*GIB))
        self.policy.after(True)
        self.report.update(available_ram_bytes=5*GIB)
        self.assertEqual(self.request()["num_gpu"],37)
        with patch.object(self.runtime,"prepare",return_value="ready"):
            self.runtime.start_configured(self.model,Mock())
        self.assertEqual(self.request()["num_gpu"],0)

    def test_missing_model_blocks_dispatch_without_a_permanent_quarantine(self):
        from mia_mind import RuntimeNotReady
        self.model.ensure_runtime = lambda: "missing_model"
        with patch.object(self.model, "_connect") as send:
            with self.assertRaises(RuntimeNotReady):
                self.model.answer("How are you?", {"language":"en"})
            send.assert_not_called()
        self.assertEqual(self.request()["num_gpu"],37)
        self.model.ensure_runtime = lambda: "ready"
        with patch.object(self.model, "_connect", side_effect=TimeoutError()), \
                patch.object(self.policy, "notify") as notify:
            with self.assertRaises(TimeoutError):
                self.model.answer("How are you?", {"language":"en"})
            notify.assert_called_once()
        self.assertEqual(self.request()["num_gpu"],0)

    def test_requested_and_discovered_are_independent_requirements(self):
        for field in ("requested_vulkan", "radeon_vulkan_discovered"):
            self.report[field] = False
            self.assertEqual(self.request()["num_gpu"],0)
            self.report[field] = True

    def test_mixed_vulkan_vendors_do_not_prove_radeon_execution(self):
        reader = EngineEvidence()
        for device in (b"AMD Radeon",b"Other"):
            reader.observe(b'level=INFO source=types.go:42 msg="inference compute" library=Vulkan description="' + device + b'"')
        sample = reader.diagnostics({})
        self.assertTrue(sample["ambiguous_vulkan_devices"])
        self.report.update(ambiguous_vulkan_devices=True, resident_models_count=1,
            backend="vulkan",runner_generation=9,offloaded_layers=37,allocation=dict(
                digest=PINNED_DIGEST,context_length=4096,placement="gpu",gpu_bytes=3*GIB,model_bytes=3*GIB))
        self.assertIsNone(verified_vulkan_generation(self.report))
        self.assertEqual(self.request()["num_gpu"],0)

class WalkingCadence(TestCase):
    def test_short_stall_and_sleep_wake_never_compress_the_next_pose(self):
        from types import SimpleNamespace
        from mia_sprite import WalkingSprite
        for direction, interval in (("left",60), ("right",60), ("down",60), ("up",70)):
            for stall in (0, .004, .017, 30):
                root = Mock()
                sprite = SimpleNamespace(
                    cycle=SimpleNamespace(direction=direction, phase=0), tick=Mock(),
                    root=root, art=SimpleNamespace(walk_1ef7_clips={direction:{"ms":[interval]}}),
                    _walk_deadline=10.0)
                with patch('mia_sprite.monotonic',return_value=10.0+stall):
                    WalkingSprite.schedule_frame(sprite)
                delay = root.after.call_args.args[0]
                self.assertGreaterEqual(delay,interval*.92)
                self.assertLessEqual(delay,interval+1)
                if stall>1:
                    self.assertGreaterEqual(delay, interval)
                self.assertEqual(sprite.cycle.phase,0)
