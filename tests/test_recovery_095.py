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
from mia_diagnostics import turn_measurements, comparison_measurements, summarize_window
from mia_mind import LocalModel
from mia_runtime import LocalRuntime, quick_performance_benchmark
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

    def test_partial_placement_cannot_validate_full_request_or_enable_overlap(self):
        self.policy.before_payload(CPU_FALLBACK,SHORT)
        self.report.update(runner_generation=1,offloaded_layers=16,backend="vulkan",resident_models_count=1,
                           allocation={"placement":"hybrid","gpu_bytes":GIB,"model_bytes":3*GIB,
                                       "context_length":4096,"digest":PINNED_DIGEST})
        self.policy.after(True)
        self.assertFalse(self.policy.last.get("attributed_gpu"))
        self.assertFalse(self.policy.speech_overlap_allowed())
        self.assertEqual(self.policy.before_payload(CPU_FALLBACK,SHORT)["num_gpu"],0)

    def test_no_discovery_selects_cpu_and_preserves_large_window(self):
        self.report.update(radeon_vulkan_discovered=False,available_ram_bytes=5*GIB)
        self.assertEqual(self.policy.before_payload(CPU_FALLBACK,SHORT),CPU_FALLBACK | {"num_ctx":2048})
        self.assertEqual(self.policy.last["fallback_reason"],"radeon_not_discovered")
        self.assertEqual(context_requirement({"prompt":""}),8192)
        self.assertEqual(self.policy.before_payload(CPU_FALLBACK,SHORT | {"options":{"num_predict":4096}}),CPU_FALLBACK)


    def test_comparison_releases_only_owned_single_pinned_allocation(self):
        with patch("mia_runtime.build_opener") as opener, patch.object(self.runtime,"verified_owned",return_value=False) as owned, \
                patch.object(self.runtime,"runtime_json") as inventory:
            self.assertFalse(self.runtime.release_for_comparison())
            inventory.assert_not_called()
            owned.return_value = True
            for response in ({}, {"models":[{}]}, {"models":INVENTORY["models"]+[{}]}):
                inventory.return_value=response
                self.assertFalse(self.runtime.release_for_comparison())
            opener.assert_not_called()
            inventory.side_effect=[INVENTORY,{"models":[]}]
            opener.return_value.open.return_value=BytesIO(b'{"done":true,"done_reason":"unload"}')
            self.assertTrue(self.runtime.release_for_comparison())
            req=opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url,"http://127.0.0.1:11771/api/generate")
            self.assertEqual(json.loads(req.data),{"model":PINNED_TAG,"keep_alive":0,"stream":False})

    def test_no_offload_credit_for_wrong_layer_count_or_stale_runner(self):
        with patch.object(self.runtime,"verified_owned",return_value=True), \
                patch.object(self.runtime,"runtime_json",return_value=INVENTORY):
            check = self.runtime.comparison_admitted
            self.assertTrue(check(self.report,37,None))
            battery=self.report | dict(external_power=False,available_ram_bytes=7*GIB)
            self.assertTrue(check(battery,16,None))
            self.assertFalse(check(battery,37,None))
            self.assertFalse(check(battery | {"battery_percent":31},16,None))
            self.assertFalse(check(self.report | {"available_ram_bytes":7*GIB},37,None))
            self.assertFalse(check(self.report | {"radeon_vulkan_discovered":False},16,None))
            self.assertFalse(check(self.report | {"resident_models_count":None},0,None))
            warm=self.report | dict(runner_generation=6,offloaded_layers=16,total_layers=37,backend="vulkan",
                available_ram_bytes=4*GIB,resident_models_count=1,
                allocation={"digest":PINNED_DIGEST,"model_bytes":3*GIB,"gpu_bytes":GIB,"context_length":4096})
            self.assertTrue(check(warm,16,warm))
            self.assertFalse(check(warm,16,warm | dict(runner_generation=4)))
            self.assertFalse(check(warm,37,warm))

    def test_matching_cpu_partial_and_full_trials_require_actual_placement(self):
        calls=[]
        def snapshots(n):
            calls.append(n)
            if len(calls) in (1,7,13):
                return self.report
            # Full trial silently falls back to CPU. Its timing must not be counted.
            n=0 if n==37 else n
            return self.report | dict(backend="vulkan" if n else "cpu",
                       runner_generation=1,offloaded_layers=n,total_layers=37,resident_models_count=1,
                       allocation={"digest":PINNED_DIGEST,"context_length":4096,"model_bytes":3*GIB,
                                   "gpu_bytes":GIB if n else 0})
        with patch.object(self.runtime,"verified_owned",return_value=True), \
                patch.object(self.runtime,"runtime_json",return_value=INVENTORY), \
                patch.object(self.runtime,"release_for_comparison",return_value=True) as release, \
                patch.object(LocalModel,"answer",side_effect=["violet-731","azul-482","orange-629"]*3) as ask:
            results=quick_performance_benchmark(Mock(),managed_comparison=self.runtime,snapshot=snapshots)
        self.assertEqual(ask.call_count,7)
        self.assertEqual(release.call_count,3)
        self.assertEqual([r["all_quality_pass"] for r in results["results"]],[True,True,False])
        self.assertEqual([r["requested"]["num_gpu"] for r in results["results"]],[0,16,37])
        self.assertTrue(all(r["requested"]["num_ctx"]==4096 for r in results["results"]))
        results["results"][0]["trials"][0]["metrics"]["secret"]="PRIVATE"
        safe=comparison_measurements(results)
        self.assertNotIn("PRIVATE",json.dumps(safe))
        self.assertFalse(safe[2]["trials"][0]["placement_verified"])
        self.assertTrue(safe[1]["trials"][1]["placement_verified"])

    def test_failures_stay_in_attempt_wait_distribution(self):
        marker={"event":"measurement_window"}
        timeout={"pipeline":{"neural_answer_attempts":1},"transport_failure":"timeout",
                 "inference":{"wall_seconds":180.1}}
        result=summarize_window([marker,timeout])
        self.assertEqual(result["failures"],1)
        self.assertEqual(result["neural_attempt_wait_seconds"]["max"],180.1)
        self.assertEqual(result["completed"]["unknown_residency"]["count"],0)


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

    def test_new_public_subject_and_native_spanish_followup(self):
        self.s.mind.clear_context()
        self.s.configure("es",False,None)
        self.s.mind.remember_turn("I am away for three days. What about my garden?", "Check the pots.")
        raw=b'{"message":{"content":"El vapor se vuelve agua."},"done_reason":"stop"}'
        with patch.object(self.model,"_read_chat",return_value=raw) as send:
            topic = "¿Qué hace que el pan se endurezca al enfriarse?"
            self.s.respond(topic,Mock())
            wire=json.loads(send.call_args.args[0].data)
            self.assertNotIn("garden",str(wire))
            self.assertEqual(wire["messages"][-1]["content"],topic)
            followup = "¿Es mejor congelarlo o refrigerarlo?"
            self.s.respond(followup,Mock())
            messages=json.loads(send.call_args.args[0].data)["messages"]
            self.assertEqual([m["role"] for m in messages],["system","user","assistant","user"])
            self.assertEqual([m["content"] for m in messages[1:]],[topic,"El vapor se vuelve agua.",followup])
            self.assertNotIn("garden",str(messages))
            self.assertGreater(self.model.last_metrics["prompt_input_bytes"]["history"],0)

    def test_switch_retains_the_subject_but_follows_current_language(self):
        self.s.mind.clear_context()
        self.s.mind.remember_turn("¿Cómo guardo mis gafas?", "Usa un estuche.")
        raw=b'{"message":{"content":"Use the case."},"done_reason":"stop"}'
        with patch.object(self.model,"_read_chat",return_value=raw) as send:
            followup="Could I use that on a train?"
            self.s.respond(followup,Mock())
            messages=json.loads(send.call_args.args[0].data)["messages"]
            self.assertIn("Answer only in English.",messages[0]["content"])
            self.assertEqual(messages[-2]["content"],"Usa un estuche.")
            self.assertEqual(messages[-1]["content"],"Reply in English.\n"+followup)
            self.assertEqual(self.s.mind.session_turns[-1]["user"],followup)

    def test_short_phase_change_grounding_preserves_general_conditionals(self):
        from mia_output_contract import phase_change_reference
        text=phase_change_reference("¿Por qué se empaña un cristal?")
        self.assertIn("condenses into liquid droplets", text)
        self.assertNotIn("Ventilation",text)
        qualified=phase_change_reference("Can ventilation clear condensation at equal humidity?")
        self.assertIn("Equal relative humidity",qualified)
        self.assertEqual(phase_change_reference("What causes leaves to turn red?"),"")


class DiscoveryTests(TestCase):
    def test_pinned_log_separates_discovery_from_placement_without_names(self):
        from mia_gpu import EngineEvidence
        from mia_diagnostics import runtime_measurements
        reader=EngineEvidence()
        for line in (
                b'level=DEBUG source=runner.go:124 msg="evaluating which, if any, devices to filter out" initial_count=2',
                b'level=DEBUG source=runner.go:229 msg="dropping duplicate device" id=private library=Vulkan',
                b'level=INFO source=types.go:42 msg="inference compute" id=p library=Vulkan description="AMD Radeon private" type=iGPU'):
            reader.observe(line)
        sample=runtime_measurements(reader.diagnostics({},requested_vulkan=True))
        self.assertEqual(sample["devices_before_filtering"],2)
        self.assertTrue(sample["duplicate_vulkan_filtered"])
        self.assertTrue(sample["integrated_radeon_vulkan"])
        self.assertIsNone(sample["backend"])
        self.assertNotIn("private",json.dumps(sample))
        reader=EngineEvidence()
        reader.observe(b'level=DEBUG source=runner.go:124 msg="evaluating which, if any, devices to filter out" initial_count=0')
        sample=runtime_measurements(reader.diagnostics({},requested_vulkan=True))
        self.assertEqual(sample["devices_before_filtering"],0)
        self.assertFalse(sample["radeon_vulkan_discovered"])
        self.assertNotIn("discovery_runner_error",sample)
