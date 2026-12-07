"""Read-only diagnostic evidence tests; no real inference or GPU claims."""
import json
import unittest
from threading import Event
from unittest.mock import Mock

from mia_gpu import EngineEvidence
from mia_runtime_probe import (PINNED_TAG, PINNED_DIGEST, RuntimeBaselineProbe,
                               collect)


def resident(**extra):
    return {"name": PINNED_TAG, "digest": PINNED_DIGEST, "size": 4000,
            "size_vram": 2000, "context_length": 8192,
            "expires_at": "2026-12-07T23:00:00Z", **extra}


def runtime(owned=False, backend="vulkan"):
    r = Mock()
    r.owned = Mock() if owned else None
    r.evidence = Mock() if owned else None
    r.verified_owned.return_value = owned
    r.launched_vulkan = "1" if owned else None
    if owned:
        r.owned.poll.return_value = None
        r.evidence.active_generation.return_value = 3
        r.evidence.server_discovery.return_value = {"backends":["vulkan"], "radeon_vulkan_discovered":True}
        r.evidence.diagnostics.return_value = {"backend": backend, "runner_generation": 3,
            "offloaded_layers": 16, "total_layers": 33, "runner_threads": 4,
            "radeon_vulkan_discovered": True}
    return r


def reads(a=None, b=None, tags=None):
    return Mock(side_effect=[{"version": "0.12.11"},
        {"models": [resident()]} if a is None else a,
        {"models": [resident()]} if tags is None else tags,
        {"models": [resident()]} if b is None else b])


def host():
    return {"ram_bytes": 16*1024**3, "available_ram_bytes": 7*1024**3,
            "battery_percent": 80, "external_power": True, "private_path": "do-not-export"}


class BaselineProbeTests(unittest.TestCase):
    def test_owned_vulkan_discovery_does_not_prove_model_backend(self):
        r = runtime(True)
        read = reads()
        out = collect(r, PINNED_TAG, {"num_gpu": 16, "num_thread": 4}, read, host)
        # v1 positive assertion was unsound: the mock supplied an unbound runner.
        self.assertEqual(out["backend_observation"], "unknown")
        self.assertEqual(out["runner_log_fields"], {})
        self.assertEqual(out["model_runner_binding"], "unverified")
        self.assertEqual(out["server_discovery"]["backends"], ["vulkan"])
        r.evidence.diagnostics.assert_not_called()
        self.assertEqual(out["installed_digest_status"], "match")
        self.assertEqual(out["resident_digest_status"], "match")
        self.assertTrue(out["matching_residency_samples"])
        self.assertFalse(out["tuning_allowed"])
        self.assertIsNone(out["gpu_utilization_percent"])
        self.assertIsNone(out["cpu_utilization_percent"])
        self.assertNotIn("do-not-export", json.dumps(out))
        self.assertEqual([c.args[0] for c in read.call_args_list], ["version","ps","tags","ps"])
        r.prepare.assert_not_called()
        r.close.assert_not_called()
        r.request_vulkan.assert_not_called()

    def test_external_allocation_not_backend(self):
        r = runtime()
        out = collect(r, PINNED_TAG, {"num_gpu": 16}, reads(), host)
        self.assertEqual(out["resident_after"]["gpu_bytes"], 2000)
        self.assertEqual(out["backend_observation"], "unknown")
        self.assertEqual(out["ownership"], "not_mia_owned")
        self.assertIsNone(out["owned_launch_vulkan_requested"])
        r.close.assert_not_called()

    def test_reported_cpu_placement_not_utilization(self):
        cpu = {"models": [resident(size_vram=0)]}
        out = collect(runtime(), PINNED_TAG, {"num_gpu": 16}, reads(cpu,cpu), host)
        self.assertEqual(out["backend_observation"], "cpu_allocation_reported")
        self.assertIsNone(out["cpu_utilization_percent"])
        self.assertEqual(out["requested_runner_options"]["num_gpu"],16)

    def test_changed_and_ambiguous_residency_never_attributed(self):
        for other in ({"models":[]}, {"models":[resident(),resident()]},
                      {"models":[resident(size_vram=100)]},
                      {"models":[resident(context_length=4096)]},
                      {"models":[resident(digest="f"*64)]},
                      {"models":[resident(model="different")]}):
            with self.subTest(other=other):
                r = runtime(True)
                out = collect(r,PINNED_TAG,{},reads(b=other),host)
                self.assertEqual(out["backend_observation"],"unknown")
                self.assertFalse(out["matching_residency_samples"])
                r.evidence.diagnostics.assert_not_called()

    def test_mismatch_installed_digest_does_not_admit_runner(self):
        r=runtime(True)
        out=collect(r,PINNED_TAG,{},reads(tags={"models":[resident(digest="f"*64)]}),host)
        self.assertEqual(out["installed_digest_status"],"mismatch")
        self.assertEqual(out["backend_observation"],"unknown")
        r.evidence.diagnostics.assert_not_called()

    def test_sha_prefix_and_unknown_fields_are_sanitized(self):
        a={"models":[resident(digest="sha256:"+PINNED_DIGEST, size_vram=True,
                                expires_at="private string", context_length=-1)]}
        out=collect(runtime(True),PINNED_TAG,{"num_gpu":True,"extra":"secret"},reads(a,a),host)
        self.assertEqual(out["resident_digest_status"],"match")
        self.assertIsNone(out["resident_after"]["gpu_bytes"])
        self.assertIsNone(out["resident_after"]["expires_at"])
        self.assertIsNone(out["requested_runner_options"]["num_gpu"])
        self.assertNotIn("secret",json.dumps(out))
        self.assertEqual(out["backend_observation"],"unknown")

    def test_generation_change_invalidates_backend(self):
        r=runtime(True)
        r.evidence.active_generation.side_effect=[3,3,4]
        out=collect(r,PINNED_TAG,{},reads(),host)
        self.assertEqual(out["backend_observation"],"unknown")
        self.assertEqual(out["ownership"],"changed_during_capture")

    def test_multiple_residents_do_not_attach_runner(self):
        a={"models":[resident(),{"name":"other","digest":"other"}]}
        r=runtime(True)
        out=collect(r,PINNED_TAG,{},reads(a,a),host)
        self.assertEqual(out["backend_observation"],"unknown")
        r.evidence.diagnostics.assert_not_called()

    def test_unavailable_and_malformed_endpoints(self):
        read=Mock(side_effect=[OSError(), {"models":"bad"}, {"models":[None]}, OSError()])
        out=collect(runtime(),PINNED_TAG,{},read,host)
        self.assertEqual(out["status"],"partial")
        self.assertEqual(out["resident_after"]["state"],"unknown")
        self.assertEqual(out["installed_digest_status"],"unknown")
        self.assertEqual(out["backend_observation"],"unknown")

    def test_real_engine_evidence_latest_runner_not_pinned_model(self):
        evidence = EngineEvidence()
        evidence.observe(b'source=routes.go:1597 msg="Listening on 127.0.0.1:11434 (version 0.12.11)"')
        evidence.observe(b'msg="inference compute" library=Vulkan name="AMD Radeon fixture"')
        # Pinned model may remain resident while another model loads and unloads.
        # The parser has no model identity for either generation.
        for threads, layers in ((4,16),(8,24)):
            evidence.observe(f'source=runner.go:1271 msg=load request="{{Operation:commit NumThreads:{threads}}}"'.encode())
            evidence.observe(b'level=INFO source=device.go:245 msg="model weights" device=Vulkan0')
            evidence.observe(f'offloaded {layers}/37 layers to GPU'.encode())
            evidence.observe(b'source=server.go:1332 msg="llama runner started in 3.2 seconds"')
        self.assertEqual(evidence.active_generation(),2)
        self.assertEqual(evidence.diagnostics({"placement":"hybrid"},single_resident=True)["runner_threads"],8)
        r=runtime(True)
        r.evidence=evidence
        out=collect(r,PINNED_TAG,{},reads(),host)
        self.assertEqual(out["server_latest_runner_generation"],2)
        self.assertEqual(out["server_discovery"]["backends"],["vulkan"])
        self.assertEqual(out["backend_observation"],"unknown")
        self.assertEqual(out["runner_log_fields"],{})
        self.assertEqual(out["resident_after"]["gpu_bytes"],2000)

    def test_all_responses_received_but_semantically_invalid(self):
        read=Mock(side_effect=[{"version":"private text"},{"models":[resident(size_vram=True)]},
                               {"models":[resident(),resident()]},{"models":[None]}])
        out=collect(runtime(True),PINNED_TAG,{},read,host)
        self.assertEqual(set(out["endpoint_status"].values()),{"received"})
        self.assertEqual(out["endpoint_validity"],{"version":"invalid","resident_before":"invalid",
                                                   "installed":"ambiguous","resident_after":"invalid"})
        self.assertEqual(out["status"],"partial")
        self.assertFalse(out["tuning_allowed"])
        self.assertNotIn("private text",json.dumps(out))

    def test_valid_nonresident_is_not_invalid(self):
        empty={"models":[]}
        out=collect(runtime(),PINNED_TAG,{},reads(empty,empty),host)
        self.assertEqual(out["status"],"observed")
        self.assertEqual(out["endpoint_validity"]["resident_before"],"valid_absence")
        self.assertEqual(out["backend_observation"],"unknown")

    def test_digest_mismatch_and_changed_residency_are_partial(self):
        mismatch={"models":[resident(digest="f"*64)]}
        out=collect(runtime(),PINNED_TAG,{},reads(mismatch,mismatch),host)
        self.assertEqual(out["endpoint_validity"]["resident_after"],"digest_mismatch")
        self.assertEqual(out["status"],"partial")
        out=collect(runtime(),PINNED_TAG,{},reads(b={"models":[]}),host)
        self.assertEqual(out["status"],"partial")

    def test_unsupported_model_does_not_read(self):
        read=Mock()
        self.assertEqual(collect(runtime(),"other",{},read,host)["status"],"unsupported_model")
        read.assert_not_called()

    def test_timeout_single_flight_and_recovery(self):
        enter, release, finished = Event(), Event(), Event()
        reader = reads()
        def blocked(endpoint):
            if endpoint == "version":
                enter.set()
                release.wait(2)
            try:
                return reader(endpoint)
            finally:
                if reader.call_count == 4:
                    finished.set()
        p=RuntimeBaselineProbe()
        try:
            out=p.capture(runtime(),PINNED_TAG,{},blocked,host,wait_seconds=.01)
            self.assertEqual(out["status"],"timeout")
            self.assertTrue(enter.wait(1))
            next_read=reads()
            self.assertEqual(p.capture(runtime(),PINNED_TAG,{},next_read,host)["status"],"busy")
            next_read.assert_not_called()
        finally:
            release.set()
        self.assertTrue(finished.wait(2))
        self.assertTrue(p._gate.acquire(timeout=2))
        p._gate.release()
        self.assertEqual(p.capture(runtime(),PINNED_TAG,{},reads(),host)["status"],"observed")


if __name__ == "__main__":
    unittest.main()
