"""Hosted and simulated hardware checks. No live model, target hardware or GPU."""
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
import struct
from unittest import TestCase
from unittest.mock import patch

from cognitive_lab import device
from mia_acceleration import CPU_FALLBACK, GIB
from mia_mind import DEFAULT_MODEL, LocalModel
from mia_runtime_probe import PINNED_DIGEST
from qa.architecture.layer_trial import HOST, INVENTORY, SHORT, fixture


class DeviceTests(TestCase):
    def test_snapshot_is_local_and_does_not_serialize_private_fields(self):
        with patch.object(device, "host_identity", return_value=dict(HOST, serial="secret")), \
                patch.object(device, "device_status", return_value={"ram_bytes": 10*GIB}), \
                patch.object(device, "installed_ram_bytes", return_value=16*GIB), \
                patch("socket.socket.connect", side_effect=AssertionError):
            out = device.snapshot(runtime=fixture() | {"prompt": "secret"})
        self.assertNotIn("secret", json.dumps(out, allow_nan=False))
        self.assertEqual((out["installed_ram_bytes"], out["os_visible_ram_bytes"]), (16*GIB, 10*GIB))
        self.assertTrue(out["radeon_vulkan_discovered"])
        for name in ("backend", "gpu_active", "gpu_utilization_percent", "thermal_limit_c",
                     "npu_capabilities", "available_commit_bytes", "offloaded_layers"):
            self.assertIsNone(out[name])

    def test_placement_is_not_activity(self):
        report = loaded(4)
        self.assertEqual(device._runtime(report)["backend"], "vulkan")
        self.assertIsNone(device._runtime(report)["gpu_active"])
        for change in (dict(runtime_verified_owned=False), dict(software_vulkan=True),
                       dict(offloaded_layers=0), dict(runner_generation=None),
                       dict(resident_models_count=True), dict(allocation={"digest": "wrong"})):
            self.assertIsNone(device._runtime(report | change)["backend"])
        cpu = report | dict(offloaded_layers=0, backend="cpu",
                            allocation=report["allocation"] | dict(gpu_bytes=0, placement="cpu"))
        self.assertIs(device._runtime(cpu)["gpu_active"], False)
        with patch.object(device, "monotonic", return_value=11.1):
            self.assertIsNone(device._runtime(report)["adapter_free_bytes"])

    def test_windows_variable_record_lengths(self):
        core = struct.pack("<II", 0, 48) + bytes(40)
        self.assertEqual(device._cores(core * 4), 4)
        for blob in (b"", bytes(48), core[1:], core + b"a", core[:-1], bytes([1])+core[1:]):
            self.assertIsNone(device._cores(blob))

    def test_linux_limits_and_counters_separate(self):
        files = {"/proc/cpuinfo": "physical id : 1\ncore id : 0\n\nphysical id : 1\ncore id : 0",
                 "/sys/fs/cgroup/cpu.max": "150000 100000", "/sys/fs/cgroup/memory.max": str(4*GIB)}
        with patch.object(device, "_read", side_effect=lambda p, *args: files.get(p, "")):
            out = device._linux()
        self.assertEqual(out["cgroup_cpu_quota"], 1.5)
        self.assertEqual(out["cgroup_memory_max_bytes"], 4*GIB)
        self.assertEqual(out["physical_cores"], 1)


def loaded(count):
    return fixture() | dict(
        resident_models_count=1, runner_generation=6, backend="vulkan", runner_threads=4,
        runner_batch=128 if count <= 4 else 512, offloaded_layers=count, total_layers=37,
        allocation=dict(context_length=2048, model_bytes=3*GIB, gpu_bytes=count*64*1024**2,
                        digest=PINNED_DIGEST, placement="hybrid",
                        expires_at=(datetime.now(timezone.utc) + timedelta(minutes=3)).isoformat()))


class ProfileTests(TestCase):
    def setUp(self):
        self.report = fixture()
        self.inventory = INVENTORY

    def policy(self, profile="balanced", host=HOST):
        return device.make_policy(profile, host, lambda: (self.report, self.inventory), clock=lambda: 10)

    def test_requested_ceiling_never_bypasses_gates(self):
        for ac, expected in ((True, [4, 16, 37, 0, 0]), (False, [4, 4, 4, 0, 0])):
            self.report["external_power"] = ac
            for mode, layers in zip(device.PROFILES, expected):
                options = self.policy(mode).before_payload(CPU_FALLBACK, SHORT)
                self.assertEqual(options["num_gpu"], layers)
                self.assertEqual(options["num_thread"], 4)
                self.assertEqual(options["num_ctx"], 2048)
        for change in (dict(available_ram_bytes=4047654912), dict(available_ram_bytes=7*GIB//4),
                       dict(available_commit_bytes=None), dict(adapter_budget_verified=False),
                       dict(adapter_sample_monotonic=8), dict(software_vulkan=True),
                       dict(external_power=False, battery_percent=34)):
            self.report = fixture() | change
            stale = HOST | fixture()
            self.assertEqual(self.policy("plugged", stale).before_payload(CPU_FALLBACK, SHORT)["num_gpu"], 0)

    def test_no_retries_after_reduced_profile_or_power_transition(self):
        arm = self.policy()
        self.assertEqual(arm.before_payload(CPU_FALLBACK, SHORT)["num_gpu"], 16)
        with self.assertRaises(RuntimeError):
            arm.select("reduced")
        self.report = loaded(16)
        arm.after(True)
        self.assertTrue(arm.last["placement_verified"])
        arm.select("battery")
        self.assertEqual(arm.before_payload(CPU_FALLBACK, SHORT)["num_gpu"], 0)
        arm.after(True)
        self.report = fixture()
        arm.select("plugged")
        self.assertEqual(arm.before_payload(CPU_FALLBACK, SHORT)["num_gpu"], 0)
        self.assertFalse(arm.speech_overlap_allowed())

    def test_pressure_drop_does_not_resize_matching_cpu_runner(self):
        report = loaded(0)
        self.report = report | dict(backend="cpu", runner_batch=512, available_ram_bytes=1875775488,
                                    allocation=report["allocation"] | dict(placement="cpu"))
        arm = self.policy("plugged")
        expected = {"num_gpu": 0, "num_ctx": 2048, "num_thread": 4, "num_batch": 512}
        self.assertEqual(arm.before_payload(CPU_FALLBACK, SHORT), expected)
        self.assertEqual(arm.last["profile"], "reduced")
        self.assertEqual(arm.last["effective_options"], expected)
        self.report.update(runner_threads=2)
        self.assertEqual(self.policy("plugged").before_payload(CPU_FALLBACK, SHORT)["num_batch"], 128)

    def test_unknowns_and_other_hardware(self):
        for report in ({}, HOST, HOST | fixture() | dict(available_ram_bytes=30*GIB),
                       HOST | fixture() | dict(external_power=None)):
            self.assertEqual(device.plan("plugged", report)["effective_profile"], "reduced")
        wrong = HOST | dict(device="ASUS ROG Xbox Ally X (2025)")
        self.assertEqual(device.plan("plugged", wrong | fixture())["gpu_ceiling"], 0)
        with self.assertRaises(ValueError):
            self.policy("battery", wrong)
        with self.assertRaises(ValueError):
            self.policy("always_gpu")
        self.inventory = {}
        with self.assertRaises(ConnectionError):
            self.policy().before_payload(CPU_FALLBACK, SHORT)

    def test_adapter_preserves_generation_and_explicit_unload(self):
        adapter = LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True, keep_alive=0)
        adapter.request_policy = self.policy("reduced")
        requests = []

        def send(request, timeout):
            requests.append(json.loads(request.data))
            return BytesIO(b'{"message":{"content":"Hello there."},"done":true,"done_reason":"stop"}\n')

        adapter._connect = send
        adapter.answer("Good evening.", {"language":"en"})
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["keep_alive"], 0)
        self.assertGreater(requests[0]["options"]["num_predict"], 0)
        self.assertEqual(requests[0]["options"]["num_gpu"], 0)


def profile_grid():
    """Hold every non-memory prerequisite favorable and vary AC, RAM, commit and profile."""
    from pathlib import Path
    source = "docs/roadmaps/evidence/095-ally-correction/physical-counters.json"
    turns = json.loads((Path(__file__).resolve().parents[1] / source).read_text(encoding="utf8"))["turns"]
    cases = [dict(available_ram_bytes=t["resource_samples"]["available_ram_before"],
                  available_commit_bytes=t["resource_samples"]["available_commit_before"]) for t in turns]
    rows = []
    for i, delta in enumerate(cases + [{}]):
        for ac in (False, True):
            report = fixture() | delta | {"external_power": ac}
            result = {}
            for name in device.PROFILES:
                policy = device.make_policy(name, HOST, lambda: (report, INVENTORY), clock=lambda: 10)
                plan = device.plan(name, report | HOST)
                options = policy.before_payload(CPU_FALLBACK, SHORT)
                result[name] = [plan["effective_profile"], plan["keep_alive"], options["num_gpu"]]
            rows.append(dict(source=f"turn {i+1} RAM and commit" if delta else "high memory fixture",
                             ac=ac, ram=report["available_ram_bytes"], commit=report["available_commit_bytes"],
                             by_profile=result))
    return dict(scope="Synthetic fresh trials. No execution. AC and non-memory values are fixtures.",
                counters=source, fields=["effective_profile", "retention_hint", "requested_layers"], rows=rows)


if __name__ == "__main__":
    print(json.dumps(profile_grid(), indent=2, sort_keys=True))
