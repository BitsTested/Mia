from hashlib import sha256
import json
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_acceleration import AdaptiveRadeonPolicy, GIB, GPU_TRIALS, CPU_FALLBACK, Z2_A
from mia_diagnostics import turn_measurements
from mia_gpu import EngineEvidence
from mia_mind import COMPANION_STYLE, LocalModel, language_hints
from mia_runtime_probe import PINNED_TAG, PINNED_DIGEST
from mia_voice import recognition_cpu_threads, transcript_question_option
import mia_animation_084 as original
import mia_walk_1ef7 as walking


class AdaptiveTests(TestCase):
    def setUp(self):
        self.now = 1
        self.inventory = {"models": [{"name": PINNED_TAG, "digest": PINNED_DIGEST}]}
        self.report = {"runtime_verified_owned": True, "runtime_trial": True, "ollama_version": "0.15.6",
                       "radeon_vulkan_discovered": True, "owned_launch_vulkan_setting":"1",
                       "external_power": True, "battery_percent": 70, "available_ram_bytes": 9*GIB,
                       "resident_models_count": 0, "allocation": {"placement":"not_loaded"}}
        self.notify = Mock()
        self.policy = AdaptiveRadeonPolicy({"device":Z2_A},lambda:(self.report,self.inventory),self.notify,
                                          clock=lambda:self.now)

    def loaded(self, layers):
        self.report.update(backend="vulkan",runner_generation=1,offloaded_layers=layers,resident_models_count=1,
                           allocation={"digest":PINNED_DIGEST,"model_bytes":4*GIB,"gpu_bytes":3*GIB,"placement":"hybrid"})

    def test_transitions_full_hybrid_cooldown_and_cpu(self):
        self.assertEqual(self.policy.before(CPU_FALLBACK),GPU_TRIALS["gpu-first-parallel"])
        self.loaded(37)
        self.report["available_ram_bytes"]=6*GIB
        self.policy.after(True)
        self.assertTrue(self.notify.call_args.args[0]["attributed_gpu"])
        self.assertEqual(self.policy.before(CPU_FALLBACK), GPU_TRIALS["gpu-first-parallel"])
        self.assertTrue(self.policy.speech_overlap_allowed())
        self.report.update(external_power=False,available_ram_bytes=7*GIB)
        self.assertEqual(self.policy.before(CPU_FALLBACK),GPU_TRIALS["hybrid-16"])
        self.assertFalse(self.policy.speech_overlap_allowed())
        self.report["battery_percent"]=30
        self.assertEqual(self.policy.before(GPU_TRIALS["hybrid-16"]),CPU_FALLBACK)
        self.report.update(external_power=True,battery_percent=80,available_ram_bytes=10*GIB)
        self.assertEqual(self.policy.before(CPU_FALLBACK),CPU_FALLBACK)
        self.assertEqual(self.policy.last["fallback_reason"],"resource_cooldown")
        self.now += 31
        self.assertEqual(self.policy.before(CPU_FALLBACK),GPU_TRIALS["gpu-first-parallel"])

    def test_same_runner_on_different_power_cannot_inherit_full_gpu_admission(self):
        self.policy.before(CPU_FALLBACK)
        self.loaded(37)
        self.report.update(external_power=False,available_ram_bytes=6*GIB)
        self.policy.after(True)
        self.assertEqual(self.policy.before(CPU_FALLBACK),CPU_FALLBACK)

    def test_battery_voice_requires_opt_in_and_verified_resident_hybrid(self):
        self.report.update(external_power=False,available_ram_bytes=7*GIB)
        self.policy.before(CPU_FALLBACK)
        self.assertFalse(self.policy.speech_overlap_allowed(battery=True))
        self.loaded(16)
        self.policy.after(True)
        self.policy.before(CPU_FALLBACK)
        self.assertTrue(self.policy.speech_overlap_allowed(battery=True))
        self.assertFalse(self.policy.speech_overlap_allowed())
        self.report["battery_percent"]=39
        self.policy.before(CPU_FALLBACK)
        self.assertFalse(self.policy.speech_overlap_allowed(battery=True))
        self.report.update(battery_percent=70,available_ram_bytes=6*GIB)
        self.policy.before(CPU_FALLBACK)
        self.assertFalse(self.policy.speech_overlap_allowed(battery=True))

    def test_battery_hybrid_reuse_requires_actual_backend_and_keeps_cpu_reserve(self):
        self.report.update(external_power=False,available_ram_bytes=7*GIB)
        self.assertEqual(self.policy.before(CPU_FALLBACK),GPU_TRIALS["hybrid-16"])
        self.loaded(16)
        self.report["available_ram_bytes"]=5*GIB
        self.policy.after(True)
        self.assertEqual(self.policy.before(CPU_FALLBACK),GPU_TRIALS["hybrid-16"])
        self.assertFalse(self.policy.speech_overlap_allowed(battery=True))
        self.report["available_ram_bytes"]-=1
        self.assertEqual(self.policy.before(CPU_FALLBACK),CPU_FALLBACK)

    def test_unverified_execution_latches_cpu_and_external_owner_cannot_receive_requests(self):
        self.policy.before(CPU_FALLBACK)
        self.policy.after(True)
        self.assertEqual(self.policy.before(CPU_FALLBACK),CPU_FALLBACK)
        self.report["runtime_verified_owned"]=False
        with self.assertRaises(ConnectionError):
            self.policy.before(CPU_FALLBACK)

    def test_timeout_only_latches_no_retry(self):
        self.policy.before(CPU_FALLBACK)
        self.policy.after(False)
        self.assertEqual(self.notify.call_count,1)
        self.assertEqual(self.policy.before(CPU_FALLBACK),CPU_FALLBACK)
        export=turn_measurements({}, {}, {"acceleration":self.policy.last},{})
        self.assertEqual(export["effective_options"]["num_gpu"],0)
        self.assertEqual(export["selected_tier"],"cpu")


class PromptTests(TestCase):
    def test_public_correction_preserves_history_without_omitting_private_context(self):
        for language, opener, correction, private in (
            ("en", "Why do metal spoons cool faster outdoors?", "Actually, assume still air.",
             "Actually, assume my appointment was cancelled."),
            ("es", "¿Por qué se enfrían rápido las bebidas calientes?", "Corrección: supón que hay aire quieto.",
             "En realidad, supón que mi cita se canceló."),
        ):
            model = LocalModel(PINNED_TAG,standalone_prompt=True)
            context = {"language":language,"recent_session_turns":[
                {"user":opener,"mia":"Airflow can matter.","status":"unverified"}]}
            raw = b'{"message":{"content":"Airflow is absent."},"done_reason":"stop"}'
            with patch.object(model,"_read_chat",return_value=raw) as transport:
                model.answer(correction,context)
                messages = json.loads(transport.call_args.args[0].data)["messages"]
                self.assertEqual(messages[1]["content"], opener)
                self.assertEqual(messages[-1]["content"], correction)
                self.assertEqual(model.last_metrics["context_scope"],"standalone_followup")
                for q, ctx in ((private, context),
                               (correction, context|{"relevant_memories":[{"text":"private fixture"}]})):
                    model.answer(q,ctx)
                    self.assertEqual(model.last_metrics["context_scope"],"unchanged")

    def test_spanish_article_does_not_trigger_the_colloquial_agreement_gloss(self):
        self.assertEqual(language_hints("De una, vamos.")[0]["term"], "de una")
        self.assertEqual(language_hints("Vamos de una")[0]["term"], "de una")
        question = "¿Cómo funciona el aislamiento térmico de una botella?"
        self.assertEqual(language_hints(question), [])
        model = LocalModel(PINNED_TAG,standalone_prompt=True)
        with patch.object(model,"_read_chat",return_value=b'{"message":{"content":"Reduce el paso de calor."}}'):
            model.answer(question,{"language":"es"})
        self.assertEqual(model.last_metrics["context_scope"],"fresh_standalone")

    def test_bilingual_persona_prefix_stays_in_the_optional_public_route(self):
        response = b'{"message":{"content":"A simple answer."},"done_reason":"stop"}'
        for standalone in (False, True):
            model = LocalModel(PINNED_TAG,standalone_prompt=standalone)
            with patch.object(model,"_read_chat",return_value=response) as transport:
                for language, questions in (
                    ("en", ("How does a wind turbine generate electricity?", "Why do leaves turn red in autumn?")),
                    ("es", ("¿Cómo funciona el aislamiento térmico?", "¿Por qué cambia el color de las hojas?")),
                ):
                    for index, question in enumerate(questions):
                        model.answer(question,{"language":language})
                        messages = json.loads(transport.call_args.args[0].data)["messages"]
                        self.assertEqual(messages[0]["content"].startswith(COMPANION_STYLE), standalone)
                        self.assertEqual(model.last_metrics["same_static_prefix_as_previous_answer"], bool(index)
                                         if standalone else (index > 0 or language == "es"))

    def test_only_bounded_fresh_question_uses_shorter_wire_and_keeps_budget(self):
        question="How does a thermos keep a drink warm?"
        model=LocalModel(PINNED_TAG,standalone_prompt=True)
        with patch.object(model,"_read_chat",return_value=b'{"message":{"content":"It slows heat transfer."},"done_reason":"stop"}') as transport:
            contexts = [
                ({"language":"en","personality":{"traits":["curious"]}}, "fresh_standalone"),
                ({"language":"en","recent_session_turns":[{"speaker":"user","text":"my old thermos"}]}, "unchanged"),
                ({"language":"en","relevant_memories":[{"id":1,"text":"a memory"}]}, "unchanged"),
                ({"language":"en","future_evidence":{"trigger":"safe"}}, "unchanged"),
            ]
            for context, expected in contexts:
                with self.subTest(expected=expected,context=context):
                    model.answer(question,context)
                    self.assertEqual(model.last_metrics["context_scope"],expected)
                    self.assertEqual(model.last_metrics["reply_token_budget"],256)
            model.answer("¿Por qué mi nevera no enfría?",{"language":"es"})
            self.assertEqual(model.last_metrics["context_scope"],"unchanged")
            model.answer(question,{"language":"en","saved_operator_identity":{"name":"PRIVATE SYNTHETIC"}})
            payload=json.loads(transport.call_args.args[0].data)
            self.assertNotIn("PRIVATE SYNTHETIC",payload["messages"][1]["content"])
            self.assertLess(len(transport.call_args.args[0].data),1200)

    def test_public_followup_keeps_prior_exchange_and_new_evidence_uses_full_path(self):
        prior = {"user":"Why do rocks become rounded in rivers?",
                 "mia":"Water carries and tumbles the rocks.", "status":"unverified"}
        question = "What if the water moves very slowly?"
        model = LocalModel(PINNED_TAG,standalone_prompt=True)
        with patch.object(model,"_read_chat",return_value=b'{"message":{"content":"There is less abrasion."},"done_reason":"stop"}') as transport:
            context = {"language":"en","recent_session_turns":[prior]}
            model.answer(question,context)
            messages = json.loads(transport.call_args.args[0].data)["messages"]
            self.assertEqual(messages[1:],[{"role":"user","content":prior["user"]},
                                           {"role":"assistant","content":prior["mia"]},
                                           {"role":"user","content":question}])
            self.assertEqual(model.last_metrics["context_scope"],"standalone_followup")
            earlier_followup = dict(prior,user=question,mia="Less force can mean fewer collisions.")
            model.answer("What if it flows faster after rain?",context|{"recent_session_turns":[prior,earlier_followup]})
            messages = json.loads(transport.call_args.args[0].data)["messages"]
            self.assertEqual(messages[4],{"role":"assistant","content":earlier_followup["mia"]})
            self.assertEqual(model.last_metrics["context_scope"],"standalone_followup")
            for changes in ({"relevant_memories":[{"id":1,"text":"Water test results"}]},
                            {"recent_session_turns":[prior,prior]},
                            {"recent_session_turns":[prior,earlier_followup,earlier_followup]},
                            {"recent_session_turns":[dict(prior,status="operator_statement")]}):
                model.answer(question,context|changes)
                self.assertEqual(model.last_metrics["context_scope"],"unchanged")
            model.answer("What if my appointment is earlier?",context)
            self.assertEqual(model.last_metrics["context_scope"],"unchanged")
            longer = [prior,earlier_followup,dict(earlier_followup,user="What if that happens twice?")]
            model.answer(question,context|{"recent_session_turns":longer,"_complete_public_window":True})
            request=json.loads(transport.call_args.args[0].data)
            self.assertEqual(len(request["messages"]),8)
            self.assertEqual(model.last_metrics["context_scope"],"standalone_followup")
            model.answer("What if my appointment is earlier?",context|{"recent_session_turns":longer,
                                                                     "_complete_public_window":True})
            request=json.loads(transport.call_args.args[0].data)
            self.assertNotIn("_complete_public_window",request["messages"][-1]["content"])
            self.assertEqual(model.last_metrics["context_scope"],"unchanged")

    def test_enum_flash_is_runner_request_evidence(self):
        log=EngineEvidence()
        log.observe(b'source=runner.go:1284 msg=load request="{Operation:commit FlashAttention:Enabled KvCacheType:q8_0 NumThreads:2}"\n')
        log.observe(b'source=server.go:1388 msg="llama runner started in 1.25 seconds"\n')
        result=log.diagnostics({"placement":"cpu"},single_resident=True)
        self.assertTrue(result["runner_flash_attention"])
        self.assertEqual(result["runner_kv_cache_type"],"q8_0")
        self.assertIsNone(result["flash_attention"])


class WalkingTests(TestCase):
    def test_verified_gait_has_even_strides_and_no_standing_reset(self):
        self.assertIsNone(walking.load_verified(b"Changed base bytes"))
        _, clips = walking.load_verified(original.ASSET.read_bytes())
        metadata = json.loads(walking.INDEX.read_text(encoding="utf-8"))
        self.assertEqual(metadata["source_sha256"], original.ATLAS_SHA256)
        additions = []
        for name, clip in clips.items():
            with self.subTest(direction=name):
                self.assertEqual(len(clip["frames"]) % 2, 0)
                self.assertEqual(len(clip["frames"]), len(clip["ms"]))
                self.assertEqual(len(clip["frames"]), len(clip["prior_poses"]))
                middle = len(clip["ms"]) // 2
                self.assertEqual(sum(clip["ms"][:middle]), 600)
                self.assertEqual(sum(clip["ms"][middle:]), 600)
                self.assertNotIn(["original", 0], clip["frames"])
                approved_poses = [index for kind, index in clip["frames"] if kind == "original"]
                self.assertTrue(all(0 < index < len(original.SLOTS[name]) for index in approved_poses))
                if name == "down":
                    self.assertEqual(clip["prior_poses"][0], [1])
                    self.assertEqual(clip["prior_poses"][middle], [12])
                    self.assertFalse(any(11 in pose[:2] for pose in clip["prior_poses"]))
                additions.extend(index for kind, index in clip["frames"] if kind == "addition")
        self.assertEqual(sorted(additions), list(range(metadata["cells"])))
        self.assertEqual(len(set(metadata["rgba_sha256"])), metadata["cells"])


    def test_director_approved_rear_map_timing_and_pixels_are_preserved(self):
        _, clips = walking.load_verified(original.ASSET.read_bytes())
        current = json.loads(walking.INDEX.read_bytes())
        reference = json.loads(walking.INDEX.with_name("gym-walk-continuous.json").read_bytes())
        self.assertEqual(clips["up"], reference["clips"]["up"])
        for kind, index in clips["up"]["frames"]:
            if kind == "addition":
                self.assertEqual(current["rgba_sha256"][index], reference["rgba_sha256"][index])
        for direction in ("down", "left", "right"):
            self.assertEqual(clips[direction]["ms"], reference["clips"][direction]["ms"])


    def test_grounded_candidate_updates_only_the_three_failed_clips(self):
        _, clips = walking.load_verified(original.ASSET.read_bytes())
        current = json.loads(walking.INDEX.read_bytes())
        prior = json.loads(walking.INDEX.with_name("gym-walk-targeted.json").read_bytes())
        self.assertEqual(clips, prior["clips"])
        for direction in ("down", "left", "right"):
            for kind, slot in clips[direction]["frames"]:
                self.assertEqual(kind, "addition")
                self.assertNotEqual(current["rgba_sha256"][slot], prior["rgba_sha256"][slot])


    def test_front_revision_preserves_other_frames_and_cadence(self):
        current = json.loads(walking.INDEX.with_name("gym-walk-front.json").read_bytes())
        clips = current["clips"]
        prior_bytes = walking.INDEX.with_name("gym-walk-grounded.json").read_bytes()
        prior = json.loads(prior_bytes)
        self.assertEqual(clips, prior["clips"])
        self.assertEqual(current["front_motion"]["grounded_index_sha256"],
                         sha256(prior_bytes).hexdigest())

        changed = {index for index, (before, after) in
                   enumerate(zip(prior["rgba_sha256"], current["rgba_sha256"], strict=True))
                   if before != after}
        self.assertEqual(changed, {slot for kind, slot in clips["down"]["frames"]
                                   if kind == "addition"})

        bob = current["front_motion"]["bob_per_step_px"]
        self.assertEqual(len(bob), 10)
        self.assertEqual((min(bob), max(bob)), (-1, 1))
        self.assertEqual(bob[0], 0)
        self.assertLess(bob.index(1), bob.index(-1))
        self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(bob, bob[1:] + bob[:1])))

    def test_limb_revision_limits_changes_to_front_and_side_cells(self):
        current = json.loads(walking.INDEX.with_name("gym-walk-limbs.json").read_bytes())
        clips = current["clips"]
        prior_bytes = walking.INDEX.with_name("gym-walk-front.json").read_bytes()
        prior = json.loads(prior_bytes)
        self.assertEqual(clips, prior["clips"])
        self.assertEqual(current["limb_revision_parent"], sha256(prior_bytes).hexdigest())
        self.assertEqual(current["front_motion"], prior["front_motion"])
        allowed = {slot for direction in ("down", "left", "right")
                   for kind, slot in clips[direction]["frames"] if kind == "addition"}
        before, after = prior["rgba_sha256"], current["rgba_sha256"]
        self.assertEqual({slot for slot, hashes in enumerate(zip(before, after, strict=True))
                          if hashes[0] != hashes[1]}, allowed)

    def test_walk_cleanup_preserves_all_pose_sequences_and_rear_pixels(self):
        current = json.loads(walking.INDEX.with_name("gym-walk-cleaned.json").read_bytes())
        clips = current["clips"]
        prior_bytes = walking.INDEX.with_name("gym-walk-limbs.json").read_bytes()
        prior = json.loads(prior_bytes)
        self.assertEqual(clips, prior["clips"])
        self.assertEqual(current["cleanup_parent"], sha256(prior_bytes).hexdigest())
        for direction, clip in clips.items():
            changed = [slot for kind, slot in clip["frames"] if kind == "addition"
                       and current["rgba_sha256"][slot] != prior["rgba_sha256"][slot]]
            self.assertEqual(bool(changed), direction != "up")

    def test_steady_front_arm_keeps_approved_side_and_rear_frames(self):
        _, clips = walking.load_verified(original.ASSET.read_bytes())
        current = json.loads(walking.INDEX.read_bytes())
        prior_bytes = walking.INDEX.with_name("gym-walk-cleaned.json").read_bytes()
        prior = json.loads(prior_bytes)
        self.assertEqual(clips, prior["clips"])
        self.assertEqual(current["steady_arm_parent"], sha256(prior_bytes).hexdigest())
        before, after = prior["rgba_sha256"], current["rgba_sha256"]
        changed = {slot for slot, (old, new) in enumerate(zip(before, after, strict=True))
                   if old != new}
        front = {slot for kind, slot in clips["down"]["frames"] if kind == "addition"}
        self.assertTrue(changed)
        self.assertLessEqual(changed, front)


class TranscriptChoicesTests(TestCase):
    def test_split_spanish_question_is_only_an_alternate_and_preserves_content(self):
        split = "¿Cómo funciona? El aislamiento de un termo de 2 litros."
        self.assertEqual(transcript_question_option(split,"es"),
                         "¿Cómo funciona el aislamiento de un termo de 2 litros?")
        self.assertIsNone(transcript_question_option(split,"en"))
        for original in ("¿Cómo funciona? No me acuerdo.",
                         "¿Cómo funciona? El termo se cayó. Llama a Marta.",
                         "¿Cómo funciona? ¿El termo de Marta?"):
            self.assertIsNone(transcript_question_option(original,"es"))

    def test_question_option_preserves_words_and_does_not_change_declarative_answers(self):
        observed="Porque una botella pierde 25 mililitros durante la prueba."
        self.assertEqual(transcript_question_option(observed,"es"),
                         "¿Por qué una botella pierde 25 mililitros durante la prueba?")
        self.assertIsNone(transcript_question_option(observed,"en"))
        self.assertIsNone(transcript_question_option("Lo hice porque tenía tiempo.","es"))
        self.assertIsNone(transcript_question_option("Porque me dijeron que esperara.","es"))


class RecognitionBudgetTests(TestCase):
    def test_hosted_quota_limits_threads_and_preserves_windows_default(self):
        with (patch("mia_voice.sys.platform","linux"),
              patch("mia_voice.os.sched_getaffinity",return_value=set(range(12)),create=True),
              patch("mia_voice.Path.read_text",return_value="200000 100000")):
            self.assertEqual(recognition_cpu_threads(),2)
        with patch("mia_voice.sys.platform","win32"):
            self.assertEqual(recognition_cpu_threads(),4)
