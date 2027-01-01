"""Exercise automatic Ally runner reuse with synthetic, owned listener evidence."""
from datetime import datetime, timedelta, timezone
from unittest import TestCase

from mia_acceleration import AllyRequestPolicy, CPU_FALLBACK, GIB, Z2_A
from mia_gpu import EngineEvidence
from mia_runtime import model_allocation
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG


HOST = dict(device=Z2_A, operating_system="Windows", logical_cpus=8)
TAGS = {"models": [dict(name=PINNED_TAG, digest=PINNED_DIGEST)]}
SHORT = {"messages": [{"role": "user", "content": "Hola."}], "options": {"num_predict": 256}}
LONG = SHORT | {"messages": [{"role": "user", "content": "a" * 5000}]}


def unloaded():
    return dict(ollama_version="0.15.6", runtime_trial=True, runtime_verified_owned=True,
                requested_vulkan=True, owned_launch_vulkan_setting="1",
                external_power=True, battery_percent=65, available_ram_bytes=8*GIB,
                os_visible_ram_bytes=10413916160, available_commit_bytes=9*GIB,
                devices_before_filtering=1, radeon_vulkan_discovered=True,
                integrated_radeon_vulkan=True, resident_models_count=0,
                allocation={"placement": "not_loaded"})


def resident(layers=37, seconds=300):
    report = unloaded()
    if layers == 16:
        report.update(external_power=False)
    p = AllyRequestPolicy(HOST, lambda: (report, TAGS), lambda _: None)
    options = p.before_payload(CPU_FALLBACK, SHORT)
    assert options["num_gpu"] == layers
    expiry = datetime.now(timezone.utc) + timedelta(seconds=seconds)
    row = dict(name=PINNED_TAG, digest=PINNED_DIGEST, size=3*GIB, size_vram=3*GIB*layers//37,
               context_length=options["num_ctx"], expires_at=expiry.isoformat())
    report.update(backend="vulkan", runner_generation=3, runner_batch=512,
                  runner_threads=options["num_thread"], resident_models_count=1,
                  total_layers=37, offloaded_layers=layers,
                  allocation=model_allocation(PINNED_TAG, {"models": [row]}))
    p.after(True)
    return p, report, options


class AutomaticResidency(TestCase):
    def test_room_for_replacement_does_not_authorize_speech_until_verified(self):
        for layers in (16, 37):
            for updates, payload in (({}, LONG), ({"runner_batch": 128}, SHORT),
                                     ({"runner_threads": 8}, SHORT)):
                with self.subTest(layers=layers, updates=updates):
                    p, report, options = resident(layers)
                    report.update(updates)
                    replacement = p.before_payload(options, payload)
                    self.assertEqual(replacement["num_gpu"], layers)
                    self.assertFalse(p.speech_overlap_allowed(battery=True))
                    report.update(runner_batch=512, runner_threads=options["num_thread"],
                                  runner_generation=4)
                    report["allocation"]["context_length"] = replacement["num_ctx"]
                    p.after(True)
                    # The compact profile spells out Ollama's default 512 batch.
                    following = p.before_payload(replacement, payload)
                    self.assertEqual({"num_batch": 512, **following},
                                     {"num_batch": 512, **replacement})
                    self.assertTrue(p.speech_overlap_allowed(battery=True))

    def test_stale_generation_without_matching_gpu_bytes_cannot_overlap(self):
        p, report, options = resident()
        report["allocation"].update(placement="cpu", gpu_bytes=0)
        self.assertEqual(p.before_payload(options, SHORT)["num_gpu"], 37)
        self.assertFalse(p.speech_overlap_allowed())

    def test_live_reports_require_runner_fields_for_reduced_reserve(self):
        for field in ("runner_batch", "runner_threads", "total_layers"):
            with self.subTest(field=field):
                p, report, options = resident()
                report["available_ram_bytes"] = 5*GIB
                report.pop(field)
                self.assertEqual(p.before_payload(options, SHORT)["num_gpu"], 0)
                self.assertFalse(p.speech_overlap_allowed())

    def test_expired_and_expiring_allocations_cannot_spend_warm_headroom(self):
        for seconds in (-60, 1, 120):
            with self.subTest(seconds=seconds):
                p, report, options = resident(seconds=seconds)
                report["available_commit_bytes"] = 5*GIB
                self.assertEqual(p.before_payload(options, SHORT)["num_gpu"],
                                 37 if seconds == 120 else 0)

    def test_compact_battery_reuse_rechecks_expiry(self):
        p, report, options = resident(16, seconds=-10)
        report.update(available_ram_bytes=4*GIB, available_commit_bytes=4*GIB)
        self.assertEqual(p.before_payload(options, SHORT)["num_gpu"], 0)

    def test_live_automatic_policy_requires_integrated_radeon_discovery(self):
        for kind, layers in ((b"discrete", 0), (b"iGPU", 37)):
            with self.subTest(kind=kind):
                evidence = EngineEvidence()
                evidence.observe(b'level=INFO source=types.go:42 msg="inference compute" '
                                 b'library=Vulkan name=Vulkan0 description="AMD Radeon" type=' + kind)
                report = unloaded()
                report.pop("integrated_radeon_vulkan")
                report.update(evidence.diagnostics(report["allocation"], requested_vulkan=True))
                self.assertTrue(report["radeon_vulkan_discovered"])
                policy = AllyRequestPolicy(HOST, lambda: (report, TAGS), lambda _: None)
                self.assertEqual(policy.before_payload(CPU_FALLBACK, SHORT)["num_gpu"], layers)
