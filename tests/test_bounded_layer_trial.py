"""Synthetic admission and evidence boundaries. No real GPU execution."""
from datetime import datetime, timezone, timedelta
from io import BytesIO
import json
from unittest import TestCase

from mia_acceleration import BoundedLayerTrial, CPU_FALLBACK, GIB
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_runtime_probe import PINNED_DIGEST
from qa.architecture.layer_trial import HOST, INVENTORY, SHORT, compare, fixture, synthetic_grid


class LayerTrial(TestCase):
    def setUp(self):
        self.report = fixture()
        self.inventory = INVENTORY
        self.time = 10
        self.sent = []
        self.policy = self.arm()

    def arm(self, **kwargs):
        return BoundedLayerTrial(HOST, lambda: (self.report, self.inventory),
                                 self.sent.append, clock=lambda: self.time, **kwargs)

    def plan(self, trial=None, payload=SHORT):
        return (trial or self.policy).before_payload(CPU_FALLBACK, payload)

    def load(self, layers=4):
        self.policy = self.arm(ceiling=layers)
        self.assertEqual(self.plan()["num_gpu"], layers)
        self.report.update(
            resident_models_count=1, offloaded_layers=layers, total_layers=37, runner_threads=4,
            backend="vulkan", runner_generation=3, runner_batch=128 if layers <= 4 else 512,
            available_ram_bytes=4*GIB, available_commit_bytes=4*GIB,
            allocation=dict(placement="hybrid" if layers < 37 else "gpu", context_length=2048,
                            model_bytes=3*GIB, gpu_bytes=3*GIB if layers == 37 else layers*80*1024**2,
                            digest=PINNED_DIGEST,
                            expires_at=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()))

    def test_grid_does_not_credit_shared_or_installed_memory(self):
        rows = list(synthetic_grid())
        self.assertEqual(len(rows), 96)
        self.assertEqual({r["requested"]["num_gpu"] for r in rows}, {0, 2, 4, 8, 12, 16, 37})
        for r in rows:
            n = r["requested"]["num_gpu"]
            if r["free_ram"] == 4047654912 or not r["free_adapter_mib"]:
                self.assertEqual(n, 0)
            if not r["ac"]:
                self.assertLessEqual(n, 16)
            if n:
                floor = (45 if n <= 4 else 46) + (0 if r["ac"] else 8)
                self.assertGreaterEqual(r["free_ram"], floor*GIB//8)
                self.assertEqual(r["requested"]["num_thread"], 4)
        self.assertEqual(self.plan()["num_gpu"], 16)
        for count in BoundedLayerTrial.COUNTS:
            gpu = self.plan(self.arm(ceiling=count))
            cpu = self.plan(self.arm(ceiling=count, cpu_control=True))
            self.assertEqual(cpu, gpu | {"num_gpu": 0})

    def test_memory_power_discovery_and_freshness(self):
        for change in (
            dict(software_vulkan=True), dict(ambiguous_vulkan_devices=True), dict(engine_epoch=None),
            dict(integrated_radeon_vulkan=False), dict(requested_vulkan=False), dict(engine_cpu_slots=3),
            dict(available_commit_bytes=6*GIB-1), dict(available_commit_bytes=None),
            dict(available_ram_bytes=45*GIB//8-1), dict(os_visible_ram_bytes=7*GIB),
            dict(available_ram_bytes=53*GIB//8-1, external_power=False),
            dict(available_commit_bytes=7*GIB-1, external_power=False),
            dict(external_power=False, battery_percent=34), dict(external_power=None),
            dict(devices_before_filtering=2), dict(runner_generation=1),
            dict(adapter_budget_verified=False), dict(adapter_sample_monotonic=8),
            dict(adapter_sample_monotonic=11), dict(adapter_free_bytes=704*1024**2-1),
        ):
            with self.subTest(change):
                self.report = fixture() | change
                self.assertEqual(self.plan(self.arm())["num_gpu"], 0)
        self.report = fixture() | dict(adapter_free_bytes=704*1024**2)
        self.assertEqual(self.plan(self.arm())["num_gpu"], 2)
        self.inventory = {}
        with self.assertRaises(ConnectionError):
            self.plan()

    def test_no_reallocation_on_expired_or_stale_runner(self):
        for change in (dict(engine_epoch=2), dict(external_power=False), dict(runner_generation=4),
                       dict(total_layers=None), dict(runner_batch=512), dict(runner_threads=8),
                       dict(backend="cpu"), dict(available_commit_bytes=3*GIB-1),
                       dict(available_ram_bytes=3*GIB-1), dict(resident_models_count=2),
                       dict(available_ram_bytes=8*GIB, offloaded_layers=3)):
            self.setUp()
            self.load()
            self.policy.after(True)
            self.assertTrue(self.sent[0]["placement_verified"])
            self.assertIsNone(self.sent[0]["activity_verified"])
            self.report.update(change)
            self.assertEqual(self.plan()["num_gpu"], 0, change)
            self.report = fixture()
            self.assertEqual(self.plan()["num_gpu"], 0, change)
        for change in (dict(expires_at="2001-01-01T00:00:00Z"), dict(expires_at=None),
                       dict(model_bytes=4*GIB), dict(context_length=4096), dict(gpu_bytes=0),
                       dict(digest="other"), dict(gpu_bytes=GIB)):
            self.setUp()
            self.load()
            self.report["allocation"].update(change)
            self.policy.after(True)
            self.assertFalse(self.sent[0]["placement_verified"], change)
            self.assertEqual(self.plan()["num_gpu"], 0, change)

    def test_stable_warm_trial_switches_to_cpu_for_large_context_without_retry(self):
        for count in BoundedLayerTrial.COUNTS:
            self.setUp()
            self.load(count)
            for _ in range(10):
                self.policy.after(True)
                self.assertEqual(self.plan()["num_gpu"], count)
                self.assertFalse(self.policy.speech_overlap_allowed())
            self.policy.after(True)
            long = SHORT | dict(messages=[dict(role="user", content="x"*3800)])
            self.assertEqual(self.plan(payload=long)["num_gpu"], 0)
        self.setUp()
        self.load()
        self.policy.after(False)
        self.assertEqual(self.plan()["num_gpu"], 0)
        self.setUp()
        self.load()
        self.policy.interrupted()
        self.assertEqual(self.plan()["num_gpu"], 0)

    def test_real_adapter_request_invalid_gpu_observation_only_changes_next_turn(self):
        adapter = LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True)
        adapter.request_policy = self.policy
        frames = []
        def send(request, timeout):
            frames.append(json.loads(request.data)["options"])
            return BytesIO(b'{"message":{"content":"Hello there."},"done":true,"done_reason":"stop"}\n')
        adapter._connect = send
        for msg in ("Good morning.", "How are you?"):
            adapter.answer(msg, {"language":"en"})
        self.assertEqual([f["num_gpu"] for f in frames], [16, 0])
        self.assertEqual(adapter.answer_calls, 2)


class Attribution(TestCase):
    def test_registered_placement_is_insufficient_for_a_speed_comparison(self):
        gpu, cpu = [], []
        for i in range(5):
            key = dict(adapter="radeon", runner_pid=90, engine_epoch=9, generation=1, turn_id=i+1)
            test = dict(**key, hardware="RC73YA", raw_sha256=str(i), runtime="0.15.6", external_power=False,
                        backend="vulkan", model=PINNED_DIGEST, total_layers=37, layers=4, offloaded_layers=4,
                        budget=256, context=2048, seed=42, temperature=0, threads=4, batch=128,
                        gpu_bytes=337867776, owned=True, placement_verified=True, integrated_radeon=True,
                        software=False, quality_pass=True, reserve_ok=True, warm=True, completed=True,
                        started=1, ended=11, seconds=10, activity=dict(**key, engine="compute", percent=34, time=5))
            gpu.append(test)
            cpu.append(test | dict(backend="cpu", layers=0, offloaded_layers=0, gpu_bytes=0, seconds=12))
        def result(change):
            return compare(cpu, [gpu[0] | change] + gpu[1:], synthetic=True)
        self.assertTrue(result({})["paired_timing"]["lower_median_without_worse_tail"])
        self.assertIsNone(compare(cpu[:1]*5, gpu[:1]*5, synthetic=True)["paired_timing"])
        self.assertFalse(result(dict(seconds=15))["paired_timing"]["lower_median_without_worse_tail"])
        for change in (dict(activity=None), dict(warm=False), dict(completed=False), dict(quality_pass=False),
                       dict(software=True), dict(owned=False), dict(generation=2), dict(context=4096),
                       dict(hardware="RC73XA"), dict(total_layers=38), dict(runtime="0.12.11"),
                       dict(gpu_bytes=0), dict(reserve_ok=False), dict(offloaded_layers=0),
                       dict(raw_sha256="different"), dict(placement_verified=False)):
            self.assertIsNone(result(change)["paired_timing"])
        for attrs in (dict(percentage=None, percent=None), dict(time=12), dict(percent=0),
                      dict(engine="copy"), dict(runner_pid=98), dict(turn_id=2), dict(generation=5)):
            self.assertIsNone(result(dict(activity=gpu[0]["activity"] | attrs))["paired_timing"])
