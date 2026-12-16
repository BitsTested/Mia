"""Performance-recovery regressions. All identities and device reports are synthetic."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_acceleration import AllyRequestPolicy, CPU_FALLBACK, GIB, Z2_A, context_requirement
from mia_desktop_session import DesktopSession
from mia_diagnostics import turn_measurements
from mia_mind import LocalModel
from mia_runtime import LocalRuntime
from mia_runtime_probe import PINNED_TAG, PINNED_DIGEST
from qa.release_acceptance import controlled_update


HOST = {"device":Z2_A, "operating_system":"Windows", "logical_cpus":8}
SHORT = {"messages":[{"role":"user","content":"A short question."}], "options":{"num_predict":256}}
INVENTORY = {"models":[{"name":PINNED_TAG,"digest":PINNED_DIGEST}]}


class ManagedAllyTests(TestCase):
    def setUp(self):
        self.report = {"available_ram_bytes":8*GIB,"external_power":True,"battery_percent":75,
                       "ollama_version":"0.15.6","runtime_verified_owned":True,"runtime_trial":True,
                       "requested_vulkan":True, "owned_launch_vulkan_setting":"1",
                       "radeon_vulkan_discovered":True,"resident_models_count":0,
                       "allocation":{"placement":"not_loaded"}}
        self.policy = AllyRequestPolicy(HOST, lambda:(self.report, INVENTORY), Mock())
        self.model = LocalModel(PINNED_TAG, ordinary_prompt=True)
        self.runtime = LocalRuntime(managed_cache=Path("synthetic"), port=11771)

    def test_automatic_launch_is_specific_to_base_managed_windows_ally(self):
        for field, value in (("device","ASUS ROG Xbox Ally X"),("device",None),
                             ("operating_system","Linux"),("logical_cpus",None)):
            self.assertFalse(self.runtime.configure_ally(HOST | {field:value}, self.model, print))
        self.assertFalse(LocalRuntime().configure_ally(HOST, self.model, print))
        self.assertFalse(self.runtime.configure_ally(HOST,LocalModel("other"), print))
        self.assertTrue(self.runtime.configure_ally(HOST, self.model, print))
        self.assertTrue(self.runtime.vulkan_override)
        self.assertTrue(self.model.stream)
        self.assertIsInstance(self.model.request_policy, AllyRequestPolicy)
        self.assertFalse(self.runtime.warm_owned_async(self.model))

    def test_startup_fallback_is_bounded_and_requires_unoccupied_port(self):
        self.runtime.configure_ally(HOST, self.model, print)
        with patch.object(self.runtime,"prepare",side_effect=["unavailable","ready"]) as start, \
                patch.object(self.runtime,"port_unbound",return_value=True):
            self.assertEqual(self.runtime.start_configured(self.model,Mock()), "ready")
            self.assertFalse(self.runtime.vulkan_override)
            self.assertEqual(start.call_count,2)
        self.runtime.configure_ally(HOST, self.model, print)
        with patch.object(self.runtime,"prepare",return_value="unavailable") as start, \
                patch.object(self.runtime,"port_unbound",return_value=False):
            self.assertEqual(self.runtime.start_configured(self.model,Mock()), "unavailable")
            start.assert_called_once()

    def test_actual_payload_preserves_budget_and_configures_offload(self):
        self.runtime.configure_ally(HOST,self.model,Mock())
        self.model.runner_options = dict(CPU_FALLBACK)
        response = BytesIO(b'{"message":{"content":"Good to see you."},"done":true,"done_reason":"stop"}\n')
        with patch.object(self.runtime,"request_resources",return_value=(self.report, INVENTORY)), \
                patch.object(self.model,"_connect",return_value=response) as send:
            self.model.answer("How are you?",{"language":"en"})
            opts = json.loads(send.call_args.args[0].data)["options"]
        self.assertEqual((opts["num_gpu"],opts["num_ctx"],opts["num_thread"],opts["num_predict"]),(37,4096,2,256))
        send.assert_called_once()
        # No post-run allocation proof. Latch CPU for the next request.
        with patch.object(self.runtime,"request_resources",return_value=(self.report, INVENTORY)):
            self.assertEqual(self.model.request_policy.before_payload(opts, SHORT)["num_gpu"],0)

    def test_no_credit_for_unreleased_memory_or_ineligible_battery(self):
        for power, ram, level, layers in ((True,6,80,16),(False,7,40,16),(False,7,33,0),
                                         (True,5,100,0),(False,6,99,0),(None,10,99,0)):
            self.report.update(available_ram_bytes=ram*GIB,external_power=power,battery_percent=level)
            policy=AllyRequestPolicy(HOST,lambda:(self.report, INVENTORY),Mock())
            self.assertEqual(policy.before_payload(CPU_FALLBACK,SHORT)["num_gpu"],layers)
        self.report.update(external_power=True, available_ram_bytes=1253814272,
                           resident_models_count=1,allocation={"digest":PINNED_DIGEST,
                           "model_bytes":4105380864,"placement":"cpu","gpu_bytes":0,"context_length":8192})
        self.assertEqual(self.policy.before_payload(CPU_FALLBACK,SHORT)["num_gpu"],0)
        self.report.update(runtime_verified_owned=False)
        with self.assertRaises(ConnectionError):
            self.policy.before_payload(CPU_FALLBACK,SHORT)

    def test_residency_headroom_does_not_authorize_gpu_resize(self):
        self.policy.before_payload(CPU_FALLBACK,SHORT)
        self.report.update(runner_generation=1,offloaded_layers=37,backend="vulkan",
                           available_ram_bytes=5*GIB,resident_models_count=1,
                           allocation={"placement":"gpu","gpu_bytes":3*GIB,"model_bytes":3*GIB,
                                       "context_length":4096,"digest":PINNED_DIGEST})
        self.policy.after(True)
        self.assertEqual(self.policy.before_payload(CPU_FALLBACK,SHORT)["num_gpu"],37)
        long = SHORT | {"messages":[{"role":"user","content":"á"*2000}]}
        options = self.policy.before_payload(CPU_FALLBACK,long)
        self.assertEqual(options,CPU_FALLBACK)
        self.assertEqual(self.policy.last["fallback_reason"],"resize_needs_headroom")

    def test_no_discovery_selects_cpu_and_preserves_large_window(self):
        self.report.update(radeon_vulkan_discovered=False,available_ram_bytes=5*GIB)
        self.assertEqual(self.policy.before_payload(CPU_FALLBACK,SHORT),CPU_FALLBACK | {"num_ctx":2048})
        self.assertEqual(self.policy.last["fallback_reason"],"radeon_not_discovered")
        self.assertEqual(context_requirement({"prompt":""}),8192)
        self.assertEqual(self.policy.before_payload(CPU_FALLBACK,SHORT | {"options":{"num_predict":4096}}),CPU_FALLBACK)


class ConversationTests(TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.model=LocalModel(PINNED_TAG, ordinary_prompt=True)
        self.s=DesktopSession(Path(directory.name)/"synthetic.sqlite3",model=self.model,speech=object())
        self.addCleanup(self.s.close)
        self.s.respond("Remember that my full name is Ivy Z. Vale.",Mock())
        self.s.respond("/goal practice piano",Mock())
        self.s.respond("/calculate 3 + 5",Mock())
        self.s.mind.remember_turn("private detail","An old reply.")

    def test_greeting_uses_one_actual_adapter_call_without_private_lookup(self):
        for lang,q,reply in (("en","How are you?","Good to see you."),("es","¿Cómo estás?","Qué bueno leerte.")):
            for spoken in (False,True):
                raw=json.dumps({"message":{"content":reply},"done_reason":"stop"}).encode()
                with patch.object(self.model,"_read_chat",return_value=raw) as call, \
                        patch.object(self.s.mind,"retrieve",side_effect=AssertionError("memory scan")):
                    if spoken:
                        self.s.pending=(SimpleNamespace(text=q,language=lang),None)
                        self.s._pipeline_origin=perf_counter()
                        result=self.s.confirm(q,Mock())
                    else:
                        result=self.s.respond(q,Mock())
                self.assertEqual(result["text"],reply)
                self.assertEqual(result["language"],lang)
                self.assertEqual(self.model.last_metrics["route_reason"],"social_check_in")
                call.assert_called_once()
                content=json.loads(call.call_args.args[0].data)["messages"]
                self.assertEqual(content[-1]["content"],q)
                for token in ("private detail","Ivy","learning objective","host_device"):
                    self.assertNotIn(token,str(content))
        before=self.model.answer_calls
        for q in ("What do you want to learn?", "¿Qué quieres aprender?", "/curiosity"):
            self.assertIn("/study", self.s.respond(q,Mock())["text"])
        self.assertEqual(before,self.model.answer_calls)
        self.assertIn("Ivy Z. Vale",self.s.respond("Who am I?",Mock())["text"])

    def test_dialogue_keeps_correction_and_memory_and_omits_device_dump(self):
        self.s.mind.clear_context()
        raw=b'{"message":{"content":"Consider the shade."},"done_reason":"stop"}'
        with patch.object(self.model,"_read_chat",return_value=raw) as send:
            opener="I have a sunny patio. What could I plant?"
            self.s.respond(opener,Mock())
            self.s.respond("Correction, it only gets a little sun. Would that change your choice?",Mock())
            wire=send.call_args.args[0].data
            self.assertIn(opener.encode(),wire)
            self.assertNotIn(b"host_device",wire)
            self.assertNotIn(b"Ivy",wire)
            self.assertLess(len(wire),1800)
            self.s.respond("Remember that my workshop has a blue gate.",Mock())
            self.s.respond("What is special about my workshop?", Mock())
            self.assertIn(b"blue gate",send.call_args.args[0].data)

    def test_timeout_saves_only_safe_partial_metrics_no_turn_or_duplicate(self):
        self.s.mind.clear_context()
        self.s.configure("en",True,None)
        with patch.object(self.model,"_read_chat",side_effect=TimeoutError()) as send:
            result=self.s.respond("How are you?",Mock())
        send.assert_called_once()
        self.assertFalse(result["speak"])
        self.assertEqual(self.s.mind.session_turns,[])
        self.assertEqual(result["inference_failure"],"timeout")
        metrics=turn_measurements({}, {}, self.model.last_metrics,self.model.runner_options)
        self.assertEqual(metrics["route_reason"],"social_check_in")
        self.assertEqual(metrics["transport_stage"],"awaiting_response")
        self.assertGreater(metrics["inference"]["prompt_token_estimate"],0)
        self.assertNotIn("eval_count",metrics["inference"])
        self.assertNotIn("How are you",json.dumps(metrics))

    def test_094_kit_must_use_exact_published_digest(self):
        rev, digest, version, url=controlled_update.baseline_details(False,True)
        self.assertEqual(rev,"3420b71195d8641e48f2614b73b7011b9e91acf1")
        self.assertEqual(digest,"d84ddba7936f99c000216606b626513d7228062f5d3ee831de4da1435ded3310")
        self.assertEqual(version,"0.9.4")
        self.assertTrue(url.endswith("/v0.9.4/application.zip"))
