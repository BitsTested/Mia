"""Z2 A control and allocation tests. Host, clocks and runner logs are fixtures."""
from io import BytesIO
import importlib.machinery
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_acceleration import (AllyRequestPolicy, CPU_FALLBACK, GIB, Z2_A,
                              compact_hybrid_admitted, verified_vulkan_generation)
from mia_diagnostics import runtime_measurements, turn_measurements
from mia_gpu import EngineEvidence
from mia_mind import LocalModel, reported_inference_failure
from mia_runtime import LocalRuntime, quick_performance_benchmark
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG


HOST = dict(device=Z2_A, operating_system="Windows", logical_cpus=8)
INVENTORY = {"models": [dict(name=PINNED_TAG, digest=PINNED_DIGEST)]}
SHORT = {"messages": [{"role": "user", "content": "¿Cómo estás?"}], "options": {"num_predict": 256}}
COMPACT = dict(num_gpu=16, num_thread=4, num_ctx=2048, num_batch=512)


def cold():
    return dict(ollama_version="0.15.6", runtime_trial=True, runtime_verified_owned=True,
                requested_vulkan=True, owned_launch_vulkan_setting="1",
                external_power=True, battery_percent=70, available_ram_bytes=23*GIB//4,
                available_commit_bytes=6*GIB, devices_before_filtering=1,
                radeon_vulkan_discovered=True, integrated_radeon_vulkan=True,
                resident_models_count=0, allocation={"placement": "not_loaded"})


def loaded(report, layers=16):
    return report | dict(
        backend="vulkan" if layers else "cpu", offloaded_layers=layers, total_layers=37,
        runner_generation=2, runner_batch=512, runner_threads=4, resident_models_count=1,
        allocation=dict(digest=PINNED_DIGEST, placement="hybrid" if layers else "cpu",
                        context_length=2048, model_bytes=3294162432, gpu_bytes=1283297792 if layers else 0))


class AllyDispatchTests(TestCase):
    def setUp(self):
        self.runtime = LocalRuntime(managed_cache=Path("fixture"), port=11771)
        self.model = LocalModel(PINNED_TAG, ordinary_prompt=True, api_port=11771)
        self.report = cold()
        self.runtime.request_resources = lambda model: (dict(self.report), INVENTORY)
        self.assertTrue(self.runtime.configure_ally(HOST, self.model, Mock()))
        self.policy = self.model.request_policy

    def request(self, payload=SHORT):
        return self.policy.before_payload(CPU_FALLBACK, payload)

    def test_short_admission_checks_both_budgets_and_never_counts_a_cpu_model(self):
        for power, floor, commit in ((True, 23*GIB//4, 6*GIB), (False, 27*GIB//4, 7*GIB)):
            for ram_delta, commit_delta, layers in ((0, 0, 16), (-1, 0, 0), (0, -1, 0)):
                self.report.update(external_power=power, available_ram_bytes=floor+ram_delta,
                                   available_commit_bytes=commit+commit_delta)
                p = AllyRequestPolicy(HOST, lambda:(self.report, INVENTORY), Mock())
                self.assertEqual(p.before_payload(CPU_FALLBACK, SHORT)["num_gpu"], layers)
        self.report = loaded(cold(), 0)
        self.assertEqual(self.request()["num_gpu"], 0)
        self.report["available_ram_bytes"] = 1253814272
        self.assertEqual(self.request()["num_gpu"], 0)

    def test_reject_missing_ambiguous_software_and_ineligible_observations(self):
        for changes in (dict(integrated_radeon_vulkan=False), dict(requested_vulkan=False),
                        dict(available_commit_bytes=None), dict(available_ram_bytes=None),
                        dict(devices_before_filtering=2), dict(software_vulkan=True),
                        dict(ambiguous_vulkan_devices=True), dict(radeon_vulkan_discovered=False),
                        dict(external_power=None), dict(owned_launch_vulkan_setting="0"),
                        dict(external_power=False, available_ram_bytes=7*GIB, battery_percent=34)):
            self.report = cold() | changes
            self.assertEqual(self.request()["num_gpu"], 0, changes)
        self.report = cold() | dict(runtime_verified_owned=False)
        with self.assertRaises(ConnectionError):
            self.request()

    def test_actual_chat_options_and_identity_do_not_shrink_answer_allowance(self):
        self.model.runner_options = dict(CPU_FALLBACK)
        def respond(request, timeout):
            self.report = loaded(self.report)
            return BytesIO(b'{"message":{"content":"Hola."},"done":true,"done_reason":"stop"}\n')
        with patch.object(self.model, "_connect", side_effect=respond) as send:
            self.model.answer("¿Cómo estás?", {"language": "es"})
        wire = json.loads(send.call_args.args[0].data)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(wire["model"], PINNED_TAG)
        self.assertEqual(wire["options"]["num_predict"], 256)
        self.assertEqual({k:wire["options"][k] for k in COMPACT}, COMPACT)
        data = turn_measurements({}, {}, self.model.last_metrics, {})
        self.assertTrue(data["resource_samples"]["compact_hybrid"])
        self.assertTrue(data["resource_samples"]["attributed_gpu"])
        self.assertEqual(data["post_request_sample"]["offloaded_layers"], 16)
        self.assertNotIn("estás", json.dumps(data, ensure_ascii=False))

    def test_long_request_cannot_spend_the_compact_budget(self):
        for payload in (SHORT | {"options": {"num_predict": 2048}},
                        SHORT | {"messages": [{"role":"user", "content":"é"*2400}]}, {}):
            self.assertEqual(self.request(payload)["num_gpu"], 0)
        self.assertEqual(self.request({})["num_ctx"], 8192)

    def test_same_verified_small_runner_can_stay_warm_without_a_resize(self):
        self.assertEqual(self.request(), COMPACT)
        self.report = loaded(self.report)
        self.policy.after(True)
        self.report.update(available_ram_bytes=5*GIB//2, available_commit_bytes=5*GIB//2)
        for _ in range(40):
            self.assertEqual(self.request(), COMPACT)
            self.assertFalse(self.policy.speech_overlap_allowed())
            self.policy.after(True)
        larger = self.request(SHORT | {"options": {"num_predict": 2500}})
        self.assertEqual(larger["num_ctx"], 4096)
        self.assertEqual(larger["num_gpu"], 0)

    def test_never_reuse_after_restart_reallocation_or_power_transition(self):
        for changes in (dict(external_power=False), dict(runner_generation=4),
                        dict(runner_threads=8), dict(runner_batch=1024),
                        dict(available_commit_bytes=1), dict(available_ram_bytes=5*GIB//2-1),
                        dict(allocation=loaded(cold())["allocation"] | dict(model_bytes=4*GIB)),
                        dict(total_layers=38)):
            report = cold()
            p = AllyRequestPolicy(HOST, lambda:(report, INVENTORY), Mock())
            self.assertEqual(p.before_payload(CPU_FALLBACK, SHORT), COMPACT)
            report = loaded(report) | dict(available_ram_bytes=3*GIB)
            p.after(True)
            report.update(changes)
            self.assertEqual(p.before_payload(CPU_FALLBACK, SHORT)["num_gpu"], 0, changes)

    def test_invalidated_or_failed_allocation_cannot_be_reused(self):
        self.assertEqual(self.request(), COMPACT)
        self.report = loaded(self.report)
        self.policy.after(True)
        self.policy.interrupted()
        self.report["available_ram_bytes"] = 3*GIB
        self.assertEqual(self.request()["num_gpu"], 0)
        self.assertNotIn("attributed_gpu",self.policy.last)

    def test_cpu_fallback_respects_the_owned_process_affinity(self):
        self.report.update(radeon_vulkan_discovered=False)
        for slots, threads in ((8,4),(4,4),(3,2),(2,2),(1,1),(None,4),(False,4)):
            self.report.update(engine_cpu_slots=slots)
            self.assertEqual(self.request(), dict(num_ctx=2048, num_thread=threads, num_gpu=0))
        self.report = cold()
        self.assertEqual(self.request(),COMPACT)

    def test_cpu_timeout_can_only_rearm_after_a_verified_replacement(self):
        self.report.update(available_ram_bytes=GIB)
        self.assertEqual(self.request()["num_gpu"], 0)
        self.policy.after(False)
        proc = self.runtime.owned = Mock()
        proc.poll.return_value = None
        self.runtime.evidence=Mock()
        self.runtime.evidence.listening.return_value=True
        self.runtime.launched_vulkan="1"
        self.runtime.health_after_failure("timeout")
        self.report=cold()
        with patch.object(self.runtime, "prepare", return_value="ready"):
            self.runtime.start_configured(self.model, Mock())
        self.assertTrue(self.policy._quarantined)
        def ready(_progress):
            self.runtime.owned = Mock()
            self.runtime.owned.poll.return_value=None
            self.runtime._timed_out_owned=None
            return "ready"
        with patch.object(self.runtime, "prepare", side_effect=ready):
            self.runtime.start_configured(self.model, Mock())
        self.assertEqual(self.request(), COMPACT)
        self.policy.after(False)  # This time the GPU failed.
        self.assertEqual(self.request()["num_gpu"], 0)
        self.policy.after(False)
        self.policy.recover_cpu_failure()
        self.assertEqual(self.request()["num_gpu"], 0)

    def test_verified_process_exposes_only_cpu_slot_count(self):
        import subprocess
        import sys
        from mia_runtime import engine_cpu_slots
        with subprocess.Popen([sys.executable,"-c","import time;time.sleep(30)"]) as child:
            try:
                if sys.platform in ("win32","linux"):
                    self.assertGreater(engine_cpu_slots(child),0)
            finally:
                child.terminate()
                child.wait(timeout=5)
            self.assertIsNone(engine_cpu_slots(child))

    def test_detect_actual_0156_crash_and_restart_owned_process_only_once(self):
        err = "model runner has unexpectedly stopped, this may be due to resource limitations or an internal error"
        self.assertEqual(reported_inference_failure(err), "engine_crashed")
        self.assertEqual(self.request(), COMPACT)
        self.policy.after(False)
        proc = self.runtime.owned = Mock()
        proc.poll.return_value = None
        with patch.object(self.runtime, "verified_owned", side_effect=lambda:self.runtime.owned is proc), \
                patch.object(self.runtime, "models", return_value=[PINNED_TAG]), \
                patch.object(self.runtime, "_inventory_result", return_value="ready"):
            self.assertEqual(self.runtime.health_after_failure("engine_crashed")[0], "unavailable")
            proc.terminate.assert_not_called()
            self.runtime.start_configured(self.model, Mock())
            self.assertFalse(self.runtime.vulkan_override)
            self.assertEqual(self.request()["num_gpu"], 0)
            self.runtime.start_configured(self.model, Mock())
            proc.terminate.assert_called_once()

    def test_no_policy_rearm_on_external_replacement_or_incompatible_host(self):
        self.runtime.status="ready"
        self.runtime.launched_vulkan="1"
        self.model.request_policy=None
        with patch.object(self.runtime,"verified_owned",return_value=False):
            self.assertFalse(self.runtime.rearm_ally(HOST, self.model, Mock()))
        with patch.object(self.runtime,"verified_owned",return_value=True):
            self.assertFalse(self.runtime.rearm_ally(HOST | {"device":"Ally X"}, self.model, Mock()))
            self.runtime.launched_vulkan="0"
            self.assertFalse(self.runtime.rearm_ally(HOST, self.model, Mock()))
            self.assertIsNone(self.model.request_policy)

    def test_managed_comparison_matches_context_without_forcing_full_on_battery(self):
        base = cold() | dict(external_power=False,available_ram_bytes=27*GIB//4,available_commit_bytes=7*GIB)
        calls = []
        def sample(n):
            calls.append(n)
            return base if len(calls) in (1,7,13) else loaded(base,n)
        with patch.object(self.runtime, "verified_owned", return_value=True), \
                patch.object(self.runtime, "runtime_json", return_value=INVENTORY), \
                patch.object(self.runtime, "release_for_comparison", return_value=True), \
                patch.object(LocalModel, "answer",side_effect=["violet-731","azul-482","orange-629"]*2) as chat:
            result = quick_performance_benchmark(Mock(), snapshot=sample, managed_comparison=self.runtime)
        self.assertEqual(chat.call_count,6)
        self.assertEqual([r["requested"]["num_ctx"] for r in result["results"]],[2048]*3)
        self.assertEqual([r["all_quality_pass"] for r in result["results"]],[True,True,False])


class DiscoveryTests(TestCase):
    def test_two_same_vendor_adapters_do_not_represent_one_integrated_radeon(self):
        reader = EngineEvidence()
        for i in (0,0,1):
            reader.observe(b'level=INFO source=types.go:42 msg="inference compute" library=Vulkan name=Vulkan%d description="AMD Radeon device" type=iGPU' % i)
            self.assertEqual(bool(reader.diagnostics({}).get("ambiguous_vulkan_devices")),i==1)
        self.assertFalse(compact_hybrid_admitted(cold() | reader.diagnostics({})))

    def test_software_device_cannot_count_as_hardware_even_if_allocated(self):
        r = EngineEvidence()
        r.observe(b'level=INFO source=types.go:42 msg="inference compute" library=Vulkan name=Vulkan0 description="llvmpipe (LLVM 19.1.7, 256 bits)" type=discrete')
        v = runtime_measurements(r.diagnostics({}))
        self.assertTrue(v["software_vulkan"])
        self.assertFalse(v["radeon_vulkan_discovered"])
        self.assertIsNone(verified_vulkan_generation(loaded(cold()) | dict(software_vulkan=True)))
        self.assertNotIn("LLVM",json.dumps(v))

class ControlTests(TestCase):
    def test_worker_rearms_after_cpu_recovery_and_respects_disabled_vulkan(self):
        # Exercise the real worker queue. Only process startup and the device are simulated.
        path = Path(__file__).resolve().parents[1]/"mia_desktop.pyw"
        loader = importlib.machinery.SourceFileLoader("mia_vulkan_worker",str(path))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name,loader))
        # Headless cognitive runners can omit Tk. Provide only the unused
        # import names there. Any attempt to open a widget must still fail.
        try:
            import tkinter
        except ModuleNotFoundError as exc:
            if exc.name not in ("tkinter", "_tkinter"):
                raise
            empty = SimpleNamespace(ttk=None, messagebox=None, simpledialog=None, filedialog=None)
            with patch.dict("sys.modules", tkinter=empty):
                loader.exec_module(module)
        else:
            loader.exec_module(module)
        rt = LocalRuntime(managed_cache=Path("synthetic"),port=11771)
        model = LocalModel(PINNED_TAG, ordinary_prompt=True)
        session = SimpleNamespace(model=model,host=HOST,mind=SimpleNamespace(awareness=SimpleNamespace()),
                                  profile_info=lambda:{},close=Mock(),selective_repair=True)
        def prepare(progress,**kwargs):
            rt.launched_vulkan = "1" if rt.vulkan_override else "0"
            rt.owned = Mock()
            rt.owned.poll.return_value=None
            rt.evidence=Mock()
            rt.evidence.listening.return_value=True
            rt.status="ready"
            return "ready"
        def sample(*args,**kwargs):
            return cold() | dict(owned_launch_vulkan_setting=rt.launched_vulkan,
                                 requested_vulkan=rt.launched_vulkan=="1")
        rt.prepare = prepare
        rt.request_resources = lambda _model:(sample(),INVENTORY)
        rt.performance_snapshot = sample
        rt.runtime_json = lambda *args,**kwargs:INVENTORY
        worker=module.Worker(lambda:session,rt)
        def wait_for(expected):
            details=[]
            while True:
                job, value=worker.events.get(timeout=6)
                self.assertNotIn(job,("fatal","error"),value)
                if job=="runtime_detail":
                    details.append(value)
                if job==expected:
                    return details
        def command(*args):
            worker.submit(*args)
            return wait_for("idle")
        try:
            wait_for("ready")
            self.assertIsInstance(model.request_policy, AllyRequestPolicy)
            command("performance_cpu_recovery")
            self.assertIsNone(model.request_policy)
            self.assertEqual(model.runner_options["num_gpu"],0)
            command("performance_preset","automatic")
            self.assertIsNone(model.request_policy)
            self.assertEqual(model.runner_options["num_gpu"],0)
            command("performance_vulkan",True)
            self.assertEqual(rt.launched_vulkan,"1")
            self.assertIsInstance(model.request_policy, AllyRequestPolicy)
            self.assertEqual(model.request_policy.before_payload(model.runner_options,SHORT),COMPACT)
            for preset in ("restore","automatic"):
                command("performance_preset","cpu-4")
                self.assertIsNone(model.request_policy)
                command("performance_preset",preset)
                self.assertIsInstance(model.request_policy, AllyRequestPolicy)
                self.assertEqual(model.request_policy.before_payload(model.runner_options,SHORT), COMPACT)
            command("performance_vulkan",False)
            self.assertEqual(model.request_policy.before_payload(model.runner_options,SHORT)["num_gpu"],0)
            report=json.loads(command("performance_report")[0])
            self.assertFalse(report["experimental_gpu_eligible"])
            self.assertIn("off", report["ally_offload_status"])
        finally:
            worker.submit("close")
            worker.thread.join(timeout=5)
            self.assertFalse(worker.thread.is_alive())

    def test_status_requires_compatible_runner_generation_and_completed_request(self):
        from mia_diagnostics import ally_placement_status
        current = loaded(cold())
        policy = AllyRequestPolicy(HOST, lambda:(current,INVENTORY), Mock())
        self.assertIn("unverified",ally_placement_status(current,policy.last))
        current = cold()
        self.assertEqual(policy.before_payload(CPU_FALLBACK,SHORT),COMPACT)
        current = loaded(current)
        policy.after(True)
        self.assertIn("16/37",ally_placement_status(current,policy.last))
        for delta in (dict(total_layers=41), dict(runner_generation=7), dict(software_vulkan=True),
                      dict(runtime_verified_owned=False), dict(ambiguous_vulkan_devices=True)):
            self.assertNotIn("16/37",ally_placement_status(current|delta,policy.last))
        policy.invalidate_residency()
        self.assertIn("unverified",ally_placement_status(current,policy.last))
