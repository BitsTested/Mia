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

    def test_alternative_still_identifies_which_prior_suggestion_to_replace(self):
        self.session.mind.remember_turn("What could we play?", "Try tennis.")
        other = self.wire("Correction: only a ball is available. What could we play instead?")
        self.assertIn("Try tennis.", str(other["messages"]))
        self.assertIn("correction", other["messages"][0]["content"])

    def test_revisions_do_not_erase_the_question_or_constraints(self):
        first = "I have 20 minutes and an apple. What can I make?"
        self.wire(first)
        correction = "Actually I have no knife. What fits?"
        wire = self.wire(correction)
        self.assertIn(first, str(wire))
        self.assertEqual(wire["messages"][-1]["content"], correction)
        self.assertIn("correction", wire["messages"][0]["content"])
        self.assertEqual(self.session.mind.session_turns[-1]["user"], correction)

    def test_new_limit_keeps_correction_and_latest_proposal_without_reviving_excluded_advice(self):
        for language, query in (("en", "What if neither of us can paint?"),
                                ("es", "¿Y si ninguno puede pintar?")):
            with self.subTest(language=language):
                self.session.mind.clear_context()
                self.session.mind.remember_turn("We need a quiet activity for two with cards and paint.", "Buy new cards.")
                self.session.mind.remember_turn("Correction: only paint is available.", "Paint a map.")
                turns = self.wire(query, language)["messages"]
                self.assertIn("quiet activity for two", str(turns))
                self.assertIn("only paint is available", str(turns))
                self.assertIn("Paint a map.", str(turns))
                self.assertNotIn("Buy new cards.", str(turns))
                self.assertIn(query, turns[-1]["content"])
                self.assertIn("Buy new cards.", str(self.session.mind.session_turns))

    def test_fresh_explanation_after_unknown_person_drops_an_unrelated_refusal(self):
        for language, text in (("en", "Explain why a cork floats in water."),
                               ("es", "Explícame por qué flota un corcho en agua.")):
            with self.subTest(text=text):
                self.session.mind.clear_context()
                self.session.mind.remember_turn("Where does my cousin live?", "I cannot know the town.")
                wire = self.wire(text, language)
                self.assertNotIn("cousin", str(wire))
                self.assertNotIn("know the town", str(wire))
                self.assertEqual(wire["messages"][-1]["content"], text)

    def test_dependent_explanation_keeps_its_preceding_statement(self):
        for language, text in (("en", "Explain why the first choice needs a handle."),
                               ("es", "Explícame por qué la otra opción requiere una palanca.")):
            with self.subTest(text=text):
                self.session.mind.clear_context()
                self.session.mind.remember_turn("Which tool is best?", "Try a wrench or a lever.")
                self.assertIn("wrench", str(self.wire(text, language)))

    def test_spanish_activities_do_not_trigger_voice_configuration_evidence(self):
        for text in ("¿Y si ninguno puede leer en voz alta?", "¿Si nadie puede cantar en voz baja?"):
            with self.subTest(text=text):
                self.session.mind.clear_context()
                self.session.mind.remember_turn("Necesitamos un juego.", "Pueden cantar.")
                wire = self.wire(text, "es")
                self.assertEqual(self.model.last_metrics["route_reason"], "dialogue")
                self.assertIn(text, wire["messages"][-1]["content"])
                self.assertIn("Pueden cantar.", str(wire))
                self.assertNotIn("voice_setup_checked", str(wire))
                self.assertNotIn("host_device", str(wire))
                self.assertLess(len(json.dumps(wire)), 1400)

    def test_direct_voice_questions_and_mixed_device_conditions_stay_grounded(self):
        for text in ("¿Puedes leer en voz alta?", "¿Y si no puedo oír tu voz?",
                     "¿Y si nadie puede leer en voz alta por el micrófono?"):
            with self.subTest(text=text):
                self.session.mind.clear_context()
                self.wire(text, "es")
                self.assertNotEqual(self.model.last_metrics["route_reason"], "dialogue")

    def test_inability_without_a_closed_revision_keeps_both_suggestions(self):
        self.session.mind.remember_turn("What can we do on a rainy day?", "Try painting.")
        self.session.mind.remember_turn("Any more ideas?", "Make a collage.")
        wire = self.wire("What if we can't use glue?")
        self.assertIn("Try painting.", str(wire["messages"]))
        self.assertIn("Make a collage.", str(wire["messages"]))

    def test_referencing_earlier_choice_after_correction_preserves_it(self):
        for language, query in (("en", "What if we cannot try the first suggestion?"),
                                ("es", "¿Y si no podemos usar la opción anterior?")):
            with self.subTest(language=language):
                self.session.mind.clear_context()
                self.session.mind.remember_turn("How could we relax?", "Try slow breathing.")
                self.session.mind.remember_turn("En realidad solo tengo dos minutos.", "Descansa.")
                wire = self.wire(query, language)
                self.assertIn("Try slow breathing.", str(wire["messages"]))
                self.assertIn("Descansa.", str(wire["messages"]))

    def test_greeting_is_one_neural_call_and_never_swallows_a_second_task(self):
        self.assertNotIn("host_device", str(self.wire("How's your day going?")))
        self.assertEqual(self.model.last_metrics["route_reason"],"social_check_in")
        self.wire("How is your day going? Tell me about my workshop.")
        self.assertNotEqual(self.model.last_metrics["route_reason"],"social_check_in")


    def test_public_followup_also_reinforces_the_new_language(self):
        self.session.mind.remember_turn("¿Por qué flotan algunos barcos?", "Por el empuje del agua.")
        wire = self.wire("What if the water is saltier?")
        self.assertEqual(self.model.last_metrics["route_reason"], "standalone_followup")
        self.assertIn("empuje", wire["messages"][-2]["content"])
        self.assertEqual(wire["messages"][-1]["content"], "Reply in English.\nWhat if the water is saltier?")

    def test_shared_method_does_not_make_different_questions_the_same_topic(self):
        for item in ("a train", "a table"):
            self.session.mind.clear_context()
            old = f"Can you tell the height of {item} without seeing it?"
            self.session.mind.remember_turn(old, "Not from the information here.")
            wire = self.wire("Can you tell the width of a table without seeing it?")
            self.assertEqual("height" in str(wire), item == "a table")

    def test_impersonal_explanation_does_not_follow_into_new_request(self):
        self.session.mind.remember_turn("Why is it harder to swim against a current?", "Drag.")
        self.session.mind.remember_turn("¿Y si hay oleaje?", "Cuesta más.")
        wire = self.wire("Necesito una idea para un regalo. Tengo unas flores y un lazo.", "es")
        self.assertNotIn("swim", str(wire))
        self.assertNotIn("oleaje", str(wire))

    def test_conditional_connective_alone_does_not_reopen_a_different_subject(self):
        for old in ("¿Y si llueve en el jardín?", "How can I fix a flat tire?",
                    "What is the tallest mountain?", "¿Por qué flotan los barcos en el agua?"):
            self.session.mind.remember_turn(old, "Previous reply.")
        wire = self.wire("¿Y si el agua es salada?", "es")
        self.assertIn("barcos", str(wire))
        self.assertNotIn("jardín", str(wire))
        self.assertNotIn("mountain", str(wire))
        self.assertIn("jardín", self.session.mind.session_turns[0]['user'])

    def test_condition_reopening_older_subject_keeps_the_older_evidence(self):
        for old in ("¿Y si llueve en el jardín?", "How can I fix a flat tire?",
                    "What is the tallest mountain?", "¿Por qué flotan los barcos en el agua?"):
            self.session.mind.remember_turn(old, "Previous reply.")
        wire = self.wire("¿Y si vuelve a llover en el jardín?", "es")
        self.assertIn("jardín", wire["messages"][-1]["content"].split("Current message")[0])
        self.assertIn("llueve", str(wire))

    def test_changed_comparison_keeps_both_conditions_without_prior_conclusion(self):
        previous = "Why do small stones cool faster than large ones?"
        self.session.mind.remember_turn(previous, "An earlier estimate.")
        followup = "What if both are wrapped in cloth?"
        payload = self.wire(followup)
        self.assertIn(previous, str(payload))
        self.assertNotIn("earlier estimate", str(payload))
        self.assertEqual(payload["messages"][-1]["content"],followup)

    def test_self_contained_request_after_explanation_does_not_restore_stale_subject(self):
        opener = "I need an indoor game for two players. I've got a deck of cards and a ball."
        self.session.mind.remember_turn("Why does a compass point north?", "The magnetic field.")
        self.session.mind.remember_turn("What if the needle is stuck?", "Check friction.")
        self.assertNotIn("compass", str(self.wire(opener)))
        correction = "Actually only the cards are available. What can we play?"
        wire = "\n".join(m["content"] for m in self.wire(correction)["messages"])
        self.assertIn(opener, wire)
        self.assertIn(correction, wire)
        self.assertNotIn("compass", wire)
        self.assertNotIn("needle", wire)
        self.assertEqual(self.session.mind.session_turns[0]["user"], "Why does a compass point north?")

    def test_previous_private_limit_and_dependent_request_survive(self):
        self.session.mind.remember_turn("Why does pastry rise in an oven?", "Expanding gases.")
        self.session.mind.remember_turn("What if I have an allergy to walnuts?", "Avoid those nuts.")
        self.assertIn("walnuts", str(self.wire("I need a simple dessert. I have some nuts and fruit.")))
        self.session.mind.clear_context()
        self.session.mind.remember_turn("Why does a telescope gather light?", "The lens collects incoming light.")
        self.assertIn("telescope", str(self.wire("I want a stand for it. I have some wood.")))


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

    def test_pressure_and_power_transitions_never_credit_old_gpu_memory(self):
        # Synthetic admission only. Include the 0.9.4 diagnostic's free RAM.
        self.policy.clock = lambda: self.now
        self.now = 0
        for _ in range(25):
            for power, level, available, layers, context in (
                (True, 80, 9, 37, 4096),
                (False, 70, 8, 16, 4096),
                (False, 20, 8, 0, 4096),
                (True, 80, 1.17, 0, 2048),
                (None, 50, 8, 0, 4096),
                (True, 85, 6.2, 16, 4096),
                (False, 60, 6.2, 0, 4096),
                (True, 60, None, 0, 4096)):
                self.now += 60
                self.policy.invalidate_residency()
                self.report.update(external_power=power, battery_percent=level,
                    available_ram_bytes=int(available * GIB) if available else None)
                selected = self.request()
                self.assertEqual((selected["num_gpu"], selected["num_ctx"]), (layers, context))
                self.assertFalse(self.policy.speech_overlap_allowed(battery=True))

    def test_observation_straddling_a_process_change_is_not_owned(self):
        stale = self.runtime.owned = object()
        def change(*args, **kwargs):
            self.runtime.owned = object()
            return self.inventory
        with patch.object(self.runtime,"performance_snapshot",return_value=dict(self.report)), \
                patch.object(self.runtime,"runtime_json",side_effect=change), \
                patch.object(self.runtime,"verified_owned",return_value=True), \
                patch("mia_awareness.device_status",return_value={}):
            snapshot,_ = LocalRuntime.request_resources(self.runtime, self.model)
        self.assertIsNot(self.runtime.owned,stale)
        self.assertFalse(snapshot["runtime_verified_owned"])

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
