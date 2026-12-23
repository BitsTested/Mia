"""Synthetic Windows resource reports. No physical accelerator claims."""
import ctypes
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_acceleration import AllyRequestPolicy, CPU_FALLBACK, GIB, Z2_A
from mia_diagnostics import runtime_measurements
import mia_runtime as runtime
from mia_runtime_probe import PINNED_TAG, PINNED_DIGEST


HOST = dict(device=Z2_A, operating_system="Windows", logical_cpus=8)
INVENTORY = {"models": [dict(name=PINNED_TAG, digest=PINNED_DIGEST)]}
SHORT = {"messages": [{"role": "user", "content": "A short turn."}], "options": {"num_predict": 256}}
LONG = SHORT | {"messages": [{"role": "user", "content": "x" * 5500}]}


def cold():
    return dict(ollama_version="0.15.6", runtime_trial=True, runtime_verified_owned=True,
                requested_vulkan=True, owned_launch_vulkan_setting="1",
                external_power=True, battery_percent=66, available_ram_bytes=8*GIB,
                os_visible_ram_bytes=10413916160, available_commit_bytes=9*GIB,
                devices_before_filtering=1, radeon_vulkan_discovered=True,
                integrated_radeon_vulkan=True, resident_models_count=0,
                allocation={"placement": "not_loaded"})


def large_runner(layers):
    return dict(backend="vulkan" if layers else "cpu", offloaded_layers=layers,
                total_layers=37, runner_generation=2, runner_batch=512,
                runner_threads=2 if layers == 37 else 4, resident_models_count=1,
                allocation=dict(digest=PINNED_DIGEST, placement="gpu" if layers else "cpu",
                                context_length=8192, model_bytes=4*GIB, gpu_bytes=(layers*4*GIB)//37))


class AllyPressure(TestCase):
    def setUp(self):
        self.report = cold()
        self.p = AllyRequestPolicy(HOST, lambda: (self.report, INVENTORY), Mock())

    def request(self, payload=SHORT):
        return self.p.before_payload(CPU_FALLBACK, payload)

    def test_measured_commit_can_limit_full_or_partial_even_with_free_ram(self):
        for power, commit, layers in ((True, 8*GIB, 37), (True, 8*GIB-1, 16),
                                      (True, 6*GIB-1, 0), (False, 7*GIB, 16),
                                      (False, 7*GIB-1, 0), (True, None, 0), (True, False, 0)):
            with self.subTest(power=power, commit=commit):
                self.setUp()
                self.report.update(external_power=power, available_commit_bytes=commit)
                self.assertEqual(self.request()["num_gpu"], layers)
                self.assertEqual(self.p.last["available_ram_before"], 8*GIB)

    def test_no_resize_on_verified_matching_large_gpu_until_pressure(self):
        for power, expected, reserve in ((True, 37, 4), (False, 16, 5)):
            self.setUp()
            self.report.update(external_power=power)
            first = self.request(LONG)
            self.assertEqual(first["num_gpu"], expected)
            self.report.update(large_runner(expected), available_ram_bytes=reserve*GIB,
                               available_commit_bytes=reserve*GIB)
            self.p.after(True)
            for _ in range(25):
                for payload in (SHORT, LONG):
                    self.assertEqual(self.request(payload), first)
                    self.p.after(True)
            self.report["available_commit_bytes"] -= 1
            self.assertEqual(self.request()["num_gpu"], 0)

    def test_warm_budget_does_not_cover_new_context_or_stale_evidence(self):
        for change in (dict(runner_threads=4), dict(runner_batch=128), dict(external_power=False),
                       dict(runner_generation=3), dict(available_ram_bytes=4*GIB-1)):
            self.setUp()
            self.request(LONG)
            self.report.update(large_runner(37), available_ram_bytes=5*GIB)
            self.p.after(True)
            self.report.update(change)
            self.assertEqual(self.request()["num_gpu"], 0, change)
        self.setUp()
        self.request(LONG)
        self.report.update(large_runner(37), available_ram_bytes=5*GIB)
        self.p.after(True)
        self.p.invalidate_residency()
        self.assertEqual(self.request()["num_gpu"], 0)

    def test_profile_resize_checks_both_budgets(self):
        self.p.clock = lambda: 1
        self.request()
        self.report.update(large_runner(37), available_commit_bytes=5*GIB)
        self.report["allocation"]["context_length"] = 4096
        self.p.after(True)
        self.assertEqual(self.request(LONG), CPU_FALLBACK)
        self.assertEqual(self.p.last["fallback_reason"], "resize_needs_headroom")
        self.report = cold()
        self.assertEqual(self.request()["num_gpu"], 0)
        self.assertEqual(self.p.last["fallback_reason"], "resource_cooldown")
        self.p.clock = lambda: 32
        self.assertEqual(self.request()["num_gpu"], 37)

    def test_power_change_during_request_clears_stale_overlap_eligibility(self):
        self.request(LONG)
        self.report.update(large_runner(37), available_commit_bytes=5*GIB)
        self.p.after(True)
        self.assertEqual(self.request()["num_gpu"], 37)
        self.assertFalse(self.p.speech_overlap_allowed())
        self.report.update(external_power=False)
        self.p.after(True)
        self.report.update(external_power=True)
        self.assertEqual(self.request()["num_gpu"], 0)

    def test_resample_loses_commit_and_invalidates_old_high_limit(self):
        rt = runtime.LocalRuntime(managed_cache=Path("synthetic"), port=11571)
        model = Mock(model=PINNED_TAG, runner_options=CPU_FALLBACK)
        with patch.object(rt, "verified_owned", return_value=True), \
                patch.object(rt, "performance_snapshot", return_value=cold()), \
                patch.object(rt, "runtime_json", return_value=INVENTORY), \
                patch("mia_awareness.device_status", return_value=dict(available_ram_bytes=2*GIB)):
            self.report, _ = rt.request_resources(model)
        self.assertIsNone(self.report["available_commit_bytes"])
        self.assertEqual(self.request(), CPU_FALLBACK | dict(num_ctx=2048))

    def test_comparison_stops_before_inference_when_commit_is_low(self):
        rt = runtime.LocalRuntime(managed_cache=Path("synthetic"), port=11571)
        self.report.update(available_commit_bytes=3*GIB-1)
        with patch.object(rt, "release_for_comparison", return_value=True), \
                patch("mia_mind.LocalModel.answer") as answer:
            result = runtime.quick_performance_benchmark(Mock(), snapshot=lambda _: self.report, managed_comparison=rt)
            self.assertTrue(result["pressure_stop"])
            answer.assert_not_called()

    def test_critical_cpu_memory_release_only_on_already_required_reload(self):
        self.report.update(large_runner(0), available_ram_bytes=1875775488, external_power=False)
        self.assertEqual(self.request()["num_ctx"], 2048)
        self.assertEqual(self.request(LONG)["num_ctx"], 8192)
        self.report["allocation"]["context_length"] = 4096
        self.assertEqual(self.request()["num_ctx"], 4096)
        self.assertEqual(runtime.adaptive_retention(cold() | {"available_commit_bytes": GIB}, owned=True), "1m")

    def test_optional_comparison_cannot_spend_unavailable_commit(self):
        rt = runtime.LocalRuntime(managed_cache=Path("synthetic"), port=11571)
        with patch.object(rt, "verified_owned", return_value=True), patch.object(rt, "runtime_json", return_value=INVENTORY):
            for layers in (16, 37):
                self.assertTrue(rt.comparison_admitted(self.report, layers, None))
                for commit in (None, 2*GIB):
                    bad = self.report | dict(available_commit_bytes=commit)
                    self.assertFalse(rt.comparison_admitted(bad, layers, None))


class WindowsMemory(TestCase):
    def test_installed_ram_is_diagnostic_only(self):
        def read_kib(pointer):
            ctypes.cast(pointer, ctypes.POINTER(ctypes.c_ulonglong))[0] = 16*GIB//1024
            return 1
        kernel = Mock()
        kernel.GetPhysicallyInstalledSystemMemory.side_effect = read_kib
        status = dict(ram_bytes=10413916160, available_ram_bytes=4047654912,
                      available_commit_bytes=15128346624)
        with patch.object(runtime.sys, "platform", "win32"), \
                patch.object(ctypes, "windll", Mock(kernel32=kernel), create=True), \
                patch("mia_awareness.device_status", return_value=status), \
                patch.object(runtime, "_local_json", return_value={"models": []}):
            runtime.installed_ram_bytes.cache_clear()
            self.addCleanup(runtime.installed_ram_bytes.cache_clear)
            for _ in range(2):
                sample = runtime_measurements(runtime.performance_snapshot())
                self.assertEqual(sample["installed_ram_bytes"], 16*GIB)
                self.assertEqual(sample["installed_minus_visible_bytes"], 16*GIB-10413916160)
                self.assertEqual(sample["available_ram_bytes"], 4047654912)
            kernel.GetPhysicallyInstalledSystemMemory.assert_called_once()
            status["ram_bytes"] = 17*GIB
            self.assertIsNone(runtime_measurements(runtime.performance_snapshot()).get("installed_minus_visible_bytes"))
            runtime.installed_ram_bytes.cache_clear()
            kernel.GetPhysicallyInstalledSystemMemory.side_effect = OSError("SMBIOS inaccessible")
            self.assertIsNone(runtime_measurements(runtime.performance_snapshot()).get("installed_ram_bytes"))
