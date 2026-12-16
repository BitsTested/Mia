import io
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from evaluate_gpu import experiment_matrix, layer_budget, sample_sensors, sensor_paths, sensor_summary
from mia_gpu import EngineEvidence, acceleration_environment, own_windows_process_tree
from mia_mind import DEFAULT_MODEL, LocalModel
from mia_runtime import LocalRuntime


class GpuEvidenceTests(unittest.TestCase):
    listener = b'time=0 level=INFO source=routes.go:1597 msg="Listening on 127.0.0.1:11434 (version 0.12.11)"'
    discovered = b'time=0 level=INFO source=types.go:60 msg="inference compute" id=abc library=Vulkan name="AMD Radeon test"'
    commit = (b'time=0 level=INFO source=runner.go:1271 msg=load request="{Operation:commit '
              b'Parallel:1 BatchSize:256 FlashAttention:true KvSize:8192 KvCacheType:q8_0 NumThreads:4 GPULayers:[]} "')
    weights = b'time=0 level=INFO source=device.go:245 msg="model weights" device=Vulkan0 size="900 MiB"'
    loaded = b'time=0 level=INFO source=server.go:1332 msg="llama runner started in 3.2 seconds"'

    def test_allocation_and_discovery_do_not_prove_vulkan(self):
        reader=EngineEvidence()
        for line in (self.listener,self.discovered,self.commit,self.weights):
            reader.observe(line)
        allocation={"placement":"hybrid","gpu_bytes":500}
        before=reader.diagnostics(allocation,single_resident=True,requested_vulkan=True)
        self.assertEqual(before["backend"],"unknown")
        self.assertTrue(before["radeon_vulkan_discovered"])
        self.assertIsNone(before["gpu_utilization_percent"])
        self.assertIsNone(before["flash_attention"])
        reader.observe(b'time=0 level=INFO source=ggml.go:494 msg="offloaded 16/37 layers to GPU"')
        reader.observe(self.loaded)
        actual=reader.diagnostics(allocation,single_resident=True,requested_vulkan=True)
        self.assertTrue(reader.listening(11434))
        self.assertFalse(reader.listening(11435))
        self.assertEqual(actual["backend"],"vulkan")
        self.assertEqual(actual["offloaded_layers"],16)
        self.assertEqual(actual["runner_kv_cache_type"],"q8_0")
        self.assertTrue(actual["runner_flash_attention"])
        self.assertIsNone(actual["kv_cache_type"])
        self.assertIsNone(actual["flash_attention"])
        self.assertEqual(reader.diagnostics(allocation,single_resident=False)["backend"],"unknown")
        reader.observe(self.commit)
        self.assertEqual(reader.diagnostics(allocation,single_resident=True)["backend"],"unknown")

    def test_legacy_runner_flash_and_cache_from_context_logs(self):
        reader=EngineEvidence()
        for line in (self.discovered,self.commit,b"load_tensors: Vulkan0 model buffer size = 2700 MiB",
                     b"llama_context: flash_attn    = enabled",
                     b"llama_kv_cache: size = 400 MiB, K (q8_0): 200 MiB, V (q8_0): 200 MiB",
                     self.loaded):
            reader.observe(line)
        actual=reader.diagnostics({"placement":"gpu"},single_resident=True)
        self.assertEqual(actual["backend"],"vulkan")
        self.assertTrue(actual["flash_attention"])
        self.assertEqual(actual["kv_cache_type"],"q8_0")

    def test_current_llama_server_startup_is_recognized(self):
        reader=EngineEvidence()
        for line in (b'time=0 level=INFO source=llama_server.go:494 msg="starting llama-server" cmd="private path"',
                     b"llama_model_load_from_file_impl: using device Vulkan0 (AMD Radeon) (0000:00:01.0) - 8192 MiB free",
                     b"load_tensors: Vulkan0 model buffer size = 2100 MiB",
                     b"llama_context: flash_attn = enabled",
                     b"time=0 level=INFO source=llama_server.go:1467 msg=\"llama-server started in 1.23 seconds\""):
            reader.observe(line)
        actual=reader.diagnostics({"placement":"hybrid"},single_resident=True)
        self.assertEqual(actual["backend"],"vulkan")
        self.assertTrue(actual["flash_attention"])
        self.assertNotIn("private path",json.dumps(actual))

    def test_unrecognized_and_overlong_logs_cannot_store_sensitive_values(self):
        reader=EngineEvidence()
        sensitive=b"private prompt and C:\\Users\\Sample\\test"
        reader.observe(b'level=INFO msg="server config" env="'+ sensitive+b'"')
        reader.observe(b'0'*4096+self.discovered)
        reader.observe(b'time=0 level=WARN source=server.go:199 msg="flash attention enabled but not supported by gpu"')
        actual=reader.diagnostics({"placement":"cpu"},requested_vulkan=True)
        self.assertTrue(actual["cpu_fallback_observed"])
        deliberate=reader.diagnostics({"placement":"cpu"},requested_vulkan=True,requested_layers=0)
        self.assertFalse(deliberate["cpu_fallback_observed"])
        self.assertEqual(actual["engine_warnings"],["flash_backend_unsupported"])
        self.assertNotIn(sensitive.decode(),json.dumps(actual))
        self.assertFalse(actual["radeon_vulkan_discovered"])

    def test_acceleration_options_and_layer_budget_are_bounded(self):
        with self.assertRaises(ValueError):
            acceleration_environment({},vulkan=True,flash=False,cache="q4_0")
        self.assertEqual(acceleration_environment({},vulkan=True,flash=True,cache="q8_0"),
                         {"OLLAMA_VULKAN":"1","OLLAMA_FLASH_ATTENTION":"1","OLLAMA_KV_CACHE_TYPE":"q8_0"})
        with self.assertRaises(ValueError):
            layer_budget({"general.architecture":"qwen3","qwen3.block_count":True})
        arch,blocks=layer_budget({"general.architecture":"qwen3","qwen3.block_count":36})
        self.assertEqual(arch,"qwen3")
        self.assertEqual([c.layers for c in experiment_matrix("offload",blocks,None,{})],
                         [0,None,8,16,24,37])
        self.assertEqual([c.layers for c in experiment_matrix("offload",10,None,{})],[0,None,8,11])
        self.assertEqual([c.threads for c in experiment_matrix("threads",blocks,16,{})],[2,4,8])
        self.assertTrue(all(c.layers==0 and not c.vulkan for c in experiment_matrix("cpu-threads",blocks,None,{})))
        battery=experiment_matrix("retention",blocks,16,{"available_ram_bytes":10*1024**3,"cgroup_headroom_bytes":4*1024**3})
        self.assertEqual(battery[2].retention,"1m")

    def test_sensor_support_and_units(self):
        with tempfile.TemporaryDirectory() as root:
            sysfs=Path(root)
            device=sysfs/"class/drm/card0/device"
            device.mkdir(parents=True)
            (device/"vendor").write_text("0x1002")
            (device/"gpu_busy_percent").write_text("79")
            with sample_sensors(sensor_paths(sysfs)) as observed:
                pass
            self.assertEqual(sensor_summary(observed)["card0_gpu_busy_percent"]["median"],79)

    @unittest.skipUnless(os.name=="nt","Windows Job Object lifecycle")
    def test_windows_job_reaps_its_private_runner(self):
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
        kernel.OpenProcess.restype=wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        kernel.TerminateProcess.argtypes=[wintypes.HANDLE,wintypes.UINT]
        kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        script=("import subprocess,sys; sys.stdin.readline(); "
                "child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(12)']); "
                "print(child.pid,flush=True); child.wait()")
        with subprocess.Popen([sys.executable,"-c",script],stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,text=True) as process:
            close_tree=own_windows_process_tree(process)
            try:
                self.assertIsNotNone(close_tree)
                process.stdin.write("\n")
                process.stdin.flush()
                pid=int(process.stdout.readline())
                child=kernel.OpenProcess(0x100001,False,pid)
                self.assertTrue(child)
                try:
                    close_tree()
                    # Shutdown should have drained the private child before
                    # setup tries to replace any DLLs. Repeated close is safe.
                    self.assertEqual(kernel.WaitForSingleObject(child,0),0)
                    close_tree()
                    close_tree=None
                    self.assertEqual(kernel.WaitForSingleObject(child,3000),0)
                    process.wait(timeout=3)
                finally:
                    if kernel.WaitForSingleObject(child,0)!=0:
                        kernel.TerminateProcess(child,1)
                    kernel.CloseHandle(child)
            finally:
                if close_tree is not None:
                    close_tree()
                if process.poll() is None:
                    process.kill()

    def test_runtime_does_not_restart_when_external_service_has_bad_inventory(self):
        runtime=LocalRuntime()
        with patch("mia_runtime.local_models",side_effect=ValueError("Unexpected local response")), \
                patch("mia_runtime.subprocess.Popen") as start:
            note=runtime.request_vulkan(True,lambda _:None)
        start.assert_not_called()
        self.assertIn("Retry",note)
        self.assertIsNone(runtime.vulkan_override)


class ProgressiveTransportTests(unittest.TestCase):
    def test_text_only_stream_uses_loopback_and_bounded_options(self):
        model=LocalModel(DEFAULT_MODEL,stream=True,num_batch=256,api_port=13431,keep_alive="20m")
        output=[]
        model.on_text=output.append
        body=(b'{"message":{"thinking":"internal"},"done":false}\n'
              b'{"message":{"content":" Hola"},"done":false}\n'
              b'{"message":{"content":" pana."},"done":false}\n'
              b'{"message":{"content":""},"done":true,"eval_count":7}\n')
        with patch("mia_mind.build_opener") as build:
            open_call=build.return_value.open
            open_call.return_value=io.BytesIO(body)
            self.assertEqual(model.answer("Buenas",{}),"Hola pana.")
            request=open_call.call_args.args[0]
        self.assertEqual(output,["Hola","Hola pana."])
        self.assertEqual(request.full_url,"http://127.0.0.1:13431/api/chat")
        options=json.loads(request.data)
        self.assertEqual(options["keep_alive"],"20m")
        self.assertEqual(options["options"]["num_batch"],256)
        self.assertEqual(model.last_metrics["eval_count"],7)
        self.assertIn("http_first_text_seconds",model.last_metrics)

    def test_stream_error_does_not_generate_a_final_answer_or_retry(self):
        model=LocalModel(DEFAULT_MODEL,stream=True)
        model.recover_runtime=lambda:self.fail("Do not retry started inference")
        output=[]
        model.on_text=output.append
        with patch("mia_mind.build_opener") as build:
            open_call=build.return_value.open
            open_call.return_value=io.BytesIO(b'{"message":{"content":"Hola"}}\n{"error":"unavailable"}\n')
            with self.assertRaisesRegex(ValueError,"stream returned an error"):
                model.answer("Question",{})
            open_call.assert_called_once()
        self.assertEqual(output,["Hola"])
        self.assertEqual(model.last_metrics,{})

    def test_preload_is_one_empty_request_with_identical_runner_options(self):
        model=LocalModel(DEFAULT_MODEL,num_batch=512,context_size=4096)
        with patch("mia_mind.build_opener") as build:
            open_call=build.return_value.open
            open_call.return_value=io.BytesIO(b'{"done":true,"load_duration":12}')
            self.assertEqual(model.preload(),12)
            request=open_call.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/api/generate"))
        body=json.loads(request.data)
        self.assertEqual(body["prompt"],"")
        self.assertEqual(body["options"],model.runner_options)
        self.assertEqual(model.answer_calls,0)

class RunnerGenerationTests(unittest.TestCase):
    def test_active_generation_invalidates_during_reload(self):
        reader=EngineEvidence()
        fixture=GpuEvidenceTests
        self.assertIsNone(reader.active_generation())
        for line in (fixture.discovered,fixture.commit,fixture.weights,fixture.loaded):
            reader.observe(line)
        first=reader.active_generation()
        self.assertIsInstance(first,int)
        self.assertEqual(reader.diagnostics({"placement":"gpu"},single_resident=True)["runner_generation"],first)
        reader.observe(fixture.commit)
        self.assertIsNone(reader.active_generation())
        reader.observe(fixture.weights)
        reader.observe(fixture.loaded)
        self.assertGreater(reader.active_generation(),first)
