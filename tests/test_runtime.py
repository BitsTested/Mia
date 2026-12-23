import os
from http.client import BadStatusLine
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch,Mock
from urllib.error import HTTPError, URLError
from mia_mind import DEFAULT_MODEL
from mia_runtime import LocalRuntime

class RuntimeTests(unittest.TestCase):
    def test_desktop_lock_coordinates_installations_and_survives_owner_exit(self):
        from mia_update import desktop_lock, update_lock

        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            installs = [home / "installed", home / "candidate"]
            for install in installs:
                install.mkdir()
            child_env = dict(os.environ, HOME=folder, USERPROFILE=folder,
                             PYTHONPATH=str(Path(__file__).resolve().parents[1]))
            try_lock = (
                "import sys\n"
                "from mia_update import desktop_lock\n"
                "try:\n"
                "    with desktop_lock():\n"
                "        print('acquired', flush=True)\n"
                "        if len(sys.argv) > 1: input()\n"
                "except OSError:\n"
                "    sys.exit(17)\n"
            )
            with patch("mia_update.Path.home", return_value=home):
                with desktop_lock(), update_lock(installs[0], "application.lock"):
                    with update_lock(installs[1], "application.lock"):
                        # A different source directory can own its local update
                        # lock, but its desktop must wait for the private store.
                        contender = subprocess.run([sys.executable, "-c", try_lock],
                                                   cwd=installs[1], env=child_env,
                                                   capture_output=True, text=True, timeout=10)
                        self.assertEqual(contender.returncode, 17, contender.stderr)
                        self.assertNotIn("acquired", contender.stdout)

                with subprocess.Popen([sys.executable, "-c", try_lock, "hold"],
                                      cwd=installs[0], env=child_env,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      text=True) as owner:
                    try:
                        self.assertEqual(owner.stdout.readline(), "acquired\n")
                        with self.assertRaises(OSError):
                            with desktop_lock():
                                self.fail("The other desktop still owns the private store")
                    finally:
                        owner.kill()
                        owner.wait(timeout=10)
                with desktop_lock():
                    self.assertTrue((home / ".mia").is_dir())

    def test_opt_in_performance_options_and_owned_server_only(self):
        from mia_runtime import performance_model_options
        from mia_mind import LocalModel
        with patch.dict("os.environ",{"MIA_PERFORMANCE":"1","MIA_VULKAN":"1","MIA_GPU_LAYERS":"16","MIA_CPU_THREADS":"4"},clear=True):
            adapter=LocalModel(DEFAULT_MODEL,**performance_model_options())
            self.assertEqual(adapter.runner_options,{"num_ctx":8192,"num_gpu":16,"num_thread":4})
            process=Mock()
            process.poll.return_value=None
            with patch("mia_runtime.local_models",side_effect=[ConnectionRefusedError(),{DEFAULT_MODEL}]),patch("mia_runtime.locate_ollama",return_value="ollama"),patch("mia_runtime.subprocess.Popen",return_value=process) as launch:
                runtime=LocalRuntime()
                self.assertEqual(runtime.prepare(lambda _:None),"ready")
                env=launch.call_args.kwargs["env"]
                self.assertEqual(env["OLLAMA_VULKAN"],"1")
                self.assertEqual(env["OLLAMA_NUM_PARALLEL"],"1")
                self.assertEqual(env["OLLAMA_MAX_LOADED_MODELS"],"1")
                runtime.close()
            with patch("mia_runtime.local_models",return_value={DEFAULT_MODEL}),patch("mia_runtime.subprocess.Popen") as launch:
                runtime=LocalRuntime()
                self.assertEqual(runtime.prepare(lambda _:None),"ready")
                runtime.close()
                launch.assert_not_called()
        with patch.dict("os.environ",{"MIA_GPU_LAYERS":"999","MIA_CPU_THREADS":"bad"},clear=True):
            self.assertEqual(performance_model_options(),{})

    def test_adaptive_retention_is_bounded_by_ram_power_and_ownership(self):
        from mia_runtime import adaptive_retention
        gib=1024**3
        for status, owned, expected in (
            ({},True,"5m"),
            ({"available_ram_bytes":2*gib,"external_power":True},True,"1m"),
            ({"available_ram_bytes":8*gib,"external_power":True},True,"20m"),
            ({"available_ram_bytes":8*gib,"external_power":True},False,"5m"),
            ({"available_ram_bytes":8*gib,"external_power":False},True,"5m"),
            ({"available_ram_bytes":8*gib,"external_power":None},True,"5m"),
        ):
            self.assertEqual(adaptive_retention(status,owned=owned),expected)

    def test_preload_never_queues_behind_active_inference(self):
        from mia_mind import LocalModel
        runtime=LocalRuntime()
        runtime.status="ready"
        runtime.owned=Mock()
        runtime.owned.poll.return_value=None
        runtime.evidence=Mock()
        runtime.evidence.listening.return_value=True
        model=LocalModel(DEFAULT_MODEL)
        with patch("mia_awareness.device_status",return_value={"available_ram_bytes":8*1024**3}),patch("mia_runtime.Thread") as thread,patch("mia_mind.LocalModel") as loader:
            self.assertTrue(runtime.warm_owned_async(model,explicit=True))
            warm=thread.call_args.kwargs["target"]
            with model.engine_gate:
                warm()
            self.assertEqual(runtime.preload_status,"skipped_busy")
            loader.return_value.preload.assert_not_called()

    def test_preload_uses_matching_options_and_never_external_engine(self):
        from mia_mind import LocalModel
        model=LocalModel(DEFAULT_MODEL,cpu_threads=4,gpu_layers=0)
        model.retention_policy=lambda:"20m"
        runtime=LocalRuntime()
        runtime.status="ready"
        with patch("mia_awareness.device_status",return_value={"available_ram_bytes":8*1024**3}),patch("mia_runtime.Thread") as thread,patch("mia_mind.LocalModel") as loader:
            self.assertFalse(runtime.warm_owned_async(model,explicit=True))
            thread.assert_not_called()
            runtime.owned=Mock()
            runtime.owned.poll.return_value=None
            runtime.evidence=Mock()
            runtime.evidence.listening.return_value=True
            self.assertTrue(runtime.warm_owned_async(model,explicit=True))
            thread.call_args.kwargs["target"]()
            loader.assert_called_once_with(DEFAULT_MODEL,keep_alive="20m")
            loader.return_value.preload.assert_called_once_with(options=model.runner_options)
            self.assertEqual(runtime.preload_status,"completed")
            self.assertFalse(runtime.warm_owned_async(model,explicit=True))

    def test_reported_allocation_is_not_requested_offload(self):
        from mia_runtime import model_allocation, observed_allocation
        for gpu,placement in ((0,"cpu"),(30,"hybrid"),(100,"gpu")):
            result=model_allocation(DEFAULT_MODEL,{"models":[{"name":"other","size":999,"size_vram":999},{"name":DEFAULT_MODEL,"size":100,"size_vram":gpu,"context_length":8192}]})
            self.assertEqual(result["placement"],placement)
            self.assertEqual(result["gpu_memory_percent"],gpu)
        self.assertEqual(model_allocation(DEFAULT_MODEL,{"models":[]}),{"placement":"not_loaded"})
        self.assertEqual(model_allocation(DEFAULT_MODEL,{"models":[{"name":DEFAULT_MODEL,"size":100,"size_vram":101}]}),{"placement":"unknown"})
        with patch("mia_runtime._local_json",side_effect=OSError):
            self.assertEqual(observed_allocation(),{"placement":"unknown"})

    def test_vulkan_cannot_restart_external_engine(self):
        with patch("mia_runtime.local_models",return_value={DEFAULT_MODEL}),patch("mia_runtime.subprocess.Popen") as launch:
            runtime=LocalRuntime()
            result=runtime.request_vulkan(True,lambda _:None)
            self.assertIn("external",result)
            self.assertIsNone(runtime.vulkan_override)
            launch.assert_not_called()

    def test_owned_vulkan_failure_restores_previous_launch_setting(self):
        runtime=LocalRuntime()
        owned=Mock()
        owned.poll.return_value=None
        runtime.owned=owned
        with patch.object(runtime,"prepare",side_effect=["unavailable","ready"]) as prepare:
            result=runtime.request_vulkan(True,lambda _:None)
        self.assertIn("Previous launch configuration restored",result)
        self.assertIsNone(runtime.vulkan_override)
        self.assertEqual(prepare.call_count,2)
        owned.terminate.assert_called_once()

    def test_quick_benchmark_is_synthetic_and_does_not_promote_preset(self):
        from mia_runtime import quick_performance_benchmark,BENCHMARK_PRESETS
        with patch("mia_mind.LocalModel") as model,patch("mia_runtime.performance_snapshot",return_value={"allocation":{"placement":"cpu"},"available_ram_bytes":8*1024**3}):
            adapter=model.return_value
            adapter.answer.side_effect=lambda message,context:message.split(": ")[-1].rstrip(".")
            adapter.last_metrics={"wall_seconds":3}
            report=quick_performance_benchmark(lambda _:None)
        self.assertEqual(len(report["results"]),len(BENCHMARK_PRESETS))
        self.assertTrue(all(r["all_quality_pass"] for r in report["results"]))
        self.assertTrue(all(r["subsequent_median_seconds"]==3 for r in report["results"]))
        self.assertEqual(adapter.answer.call_count,3*len(BENCHMARK_PRESETS))
        self.assertTrue(all(set(call.args[1])=={"language"} for call in adapter.answer.call_args_list))

    def test_windows_boost_restores_exact_priority(self):
        import ctypes
        from mia_runtime import boost_process, restore_process
        kernel=Mock()
        kernel.GetCurrentProcess.return_value=1
        kernel.GetPriorityClass.return_value=0x20
        kernel.SetPriorityClass.return_value=1
        with patch.dict("os.environ",{"MIA_PERFORMANCE":"1"},clear=True),patch("mia_runtime.sys.platform","win32"),patch.object(ctypes,"windll",Mock(kernel32=kernel),create=True):
            token=boost_process()
            self.assertIsNotNone(token)
            restore_process(token)
            self.assertEqual([c.args for c in kernel.SetPriorityClass.call_args_list],[(1,0x8000),(1,0x20)])
        with patch.dict("os.environ",{},clear=True):
            self.assertIsNone(boost_process())

    def test_slow_owned_server_does_not_launch_duplicate(self):
        process=Mock()
        process.poll.return_value=None
        runtime=LocalRuntime()
        runtime.owned=process
        with patch("mia_runtime.local_models",side_effect=[OSError("not ready"),{DEFAULT_MODEL}]),patch("mia_runtime.subprocess.Popen") as launch:
            self.assertEqual(runtime.prepare(lambda _:None),"ready")
            launch.assert_not_called()
            self.assertIs(runtime.owned,process)

    def test_login_race_recovers_after_owned_child_exits(self):
        process=Mock()
        process.poll.return_value=1
        with patch("mia_runtime.local_models",side_effect=[ConnectionRefusedError(),OSError("starting"),{DEFAULT_MODEL}]),patch("mia_runtime.locate_ollama",return_value="ollama"),patch("mia_runtime.subprocess.Popen",return_value=process),patch("mia_runtime.time.sleep"):
            runtime=LocalRuntime()
            self.assertEqual(runtime.prepare(lambda _:None),"ready")
            runtime.close()
            process.terminate.assert_not_called()

    def test_refused_connection_retries_once_but_timeout_does_not(self):
        from mia_mind import LocalModel
        adapter=LocalModel(DEFAULT_MODEL)
        adapter.recover_runtime=Mock(return_value="ready")
        with patch("mia_mind.build_opener") as factory:
            opener=factory.return_value
            response=Mock()
            response.__enter__=Mock(return_value=response)
            response.__exit__=Mock(return_value=False)
            response.read.return_value=b'{"message":{"content":"Recovered."}}'
            opener.open.side_effect=[URLError(ConnectionRefusedError()),response]
            self.assertEqual(adapter.answer("Hello",{}),"Recovered.")
            adapter.recover_runtime.assert_called_once()
            self.assertEqual(opener.open.call_count,2)
            adapter.recover_runtime.reset_mock()
            opener.open.reset_mock()
            opener.open.side_effect=URLError(TimeoutError())
            with self.assertRaises(URLError):
                adapter.answer("Hello",{})
            self.assertEqual(opener.open.call_count,1)
            adapter.recover_runtime.assert_not_called()

    def test_bounded_startup_preserves_owned_process_for_later_retry(self):
        process=Mock()
        process.poll.return_value=None
        runtime=LocalRuntime()
        runtime.owned=process
        with patch("mia_runtime.local_models",side_effect=OSError("not ready")),patch("mia_runtime.time.monotonic",side_effect=[0,31]),patch("mia_runtime.subprocess.Popen") as launch:
            self.assertEqual(runtime.prepare(lambda _:None),"unavailable")
            self.assertIn("startup window",runtime.detail)
            self.assertIs(runtime.owned,process)
            process.terminate.assert_not_called()
            launch.assert_not_called()
        with patch("mia_runtime.local_models",return_value={DEFAULT_MODEL}):
            self.assertEqual(runtime.prepare(lambda _:None),"ready")
            self.assertIn("Inference not yet tested",runtime.detail)

    def test_model_inventory_rejects_invalid_payload_without_crashing(self):
        from mia_runtime import local_models
        with patch("mia_runtime.build_opener") as factory:
            response=factory.return_value.open.return_value.__enter__.return_value
            for invalid in (b'[]',b'{"models":null}',b'{"models":{}}'):
                response.read.return_value=invalid
                with self.assertRaises(ValueError):
                    local_models()
            response.read.return_value=b'{"models":[{"name":["invalid"]},{"name":"valid"},null]}'
            self.assertEqual(local_models(),{"valid"})

    def test_unhealthy_endpoint_never_triggers_competing_ollama_launch(self):
        endpoint = "http://127.0.0.1:11434/api/tags"
        for failure, detail in (
            (URLError(TimeoutError()), "Timed out"),
            (HTTPError(endpoint, 503, "Unavailable", None, None), "model list"),
            (BadStatusLine("unexpected protocol"), "model list"),
            (ValueError("invalid Ollama inventory"), "model list"),
        ):
            with self.subTest(failure=failure), patch("mia_runtime.local_models", side_effect=failure), \
                    patch("mia_runtime.locate_ollama") as locate, patch("mia_runtime.subprocess.Popen") as launch:
                runtime = LocalRuntime()
                self.assertEqual(runtime.prepare(lambda _: None), "unavailable")
                self.assertIn(detail, runtime.detail)
                locate.assert_not_called()
                launch.assert_not_called()

    def test_repeated_real_child_startup_and_cleanup(self):
        # Real subprocess and HTTP transport, synthetic engine. Never bind
        # Ollama's production port or touch the owner's model files.
        from urllib.request import Request
        original_popen=subprocess.Popen
        child_code=(
            "import json,sys\n"
            "from pathlib import Path\n"
            "from http.server import BaseHTTPRequestHandler,HTTPServer\n"
            "class Handler(BaseHTTPRequestHandler):\n"
            " def do_GET(self):\n"
            "  body=json.dumps({'models':[{'name':sys.argv[2]}]}).encode()\n"
            "  self.send_response(200);self.end_headers();self.wfile.write(body)\n"
            "server=HTTPServer(('127.0.0.1',0),Handler)\n"
            "Path(sys.argv[1]).write_text(str(server.server_port),encoding='ascii')\n"
            "server.serve_forever()\n"
        )
        with tempfile.TemporaryDirectory() as folder:
            portfile=Path(folder)/"port.txt"
            children=[]
            def request(url,*args,**kwargs):
                if not portfile.exists():
                    raise ConnectionRefusedError("Synthetic engine not started")
                port=portfile.read_text(encoding="ascii").strip()
                if not port:
                    raise ConnectionRefusedError("Synthetic engine starting")
                return Request("http://127.0.0.1:"+port+"/api/tags",*args,**kwargs)
            def launch(command,**kwargs):
                portfile.unlink(missing_ok=True)
                process=original_popen([sys.executable,"-c",child_code,str(portfile),DEFAULT_MODEL],
                                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                children.append(process)
                return process
            with patch("mia_runtime.Request",side_effect=request),patch("mia_runtime.locate_ollama",return_value=sys.executable),patch("mia_runtime.subprocess.Popen",side_effect=launch):
                for _ in range(3):
                    runtime=LocalRuntime()
                    try:
                        self.assertEqual(runtime.prepare(lambda _:None),"ready")
                        self.assertEqual(runtime.prepare(lambda _:None),"ready")
                        self.assertIsNone(runtime.owned.poll())
                    finally:
                        runtime.close()
                    self.assertIsNotNone(children[-1].poll())
                    portfile.unlink(missing_ok=True)
                self.assertEqual(len(children),3)

    def test_managed_runtime_precedes_path_and_falls_back(self):
        from mia_runtime import locate_ollama
        with patch("mia_runtime.managed_ollama",return_value="managed/ollama"),patch("mia_runtime.shutil.which",return_value="system/ollama") as lookup:
            self.assertEqual(locate_ollama(),"managed/ollama")
            lookup.assert_not_called()
        with patch("mia_runtime.managed_ollama",return_value=None),patch("mia_runtime.shutil.which",return_value="system/ollama"):
            self.assertEqual(locate_ollama(),"system/ollama")

    def test_unready_engine_is_rechecked_before_neural_request(self):
        from mia_mind import LocalModel
        adapter=LocalModel(DEFAULT_MODEL)
        adapter.ensure_runtime=Mock(side_effect=["unavailable","ready"])
        with patch("mia_mind.build_opener") as factory:
            with self.assertRaises(ConnectionError):
                adapter.answer("Hello",{})
            factory.assert_not_called()
            response=factory.return_value.open.return_value.__enter__.return_value
            response.read.return_value=b'{"message":{"content":"Recovered."}}'
            self.assertEqual(adapter.answer("Hello",{}),"Recovered.")
            self.assertEqual(adapter.ensure_runtime.call_count,2)
            factory.return_value.open.assert_called_once()

    def test_existing_model_never_starts_new_server(self):
        with patch("mia_runtime.local_models",return_value={DEFAULT_MODEL}),patch("mia_runtime.subprocess.Popen") as launch:
            runtime=LocalRuntime()
            self.assertEqual(runtime.prepare(lambda _:None),"ready")
            runtime.close()
            launch.assert_not_called()
    def test_missing_model_never_downloads(self):
        with patch("mia_runtime.local_models",return_value=set()),patch("mia_runtime.subprocess.Popen") as launch:
            self.assertEqual(LocalRuntime().prepare(lambda _:None),"missing_model")
            launch.assert_not_called()
    def test_starts_and_closes_only_owned_server(self):
        process=Mock()
        process.poll.return_value=None
        with patch("mia_runtime.local_models",side_effect=[URLError(ConnectionRefusedError()),{DEFAULT_MODEL}]),patch("mia_runtime.locate_ollama",return_value="ollama"),patch("mia_runtime.subprocess.Popen",return_value=process) as launch:
            runtime=LocalRuntime()
            self.assertEqual(runtime.prepare(lambda _:None),"ready")
            self.assertEqual(launch.call_args.args[0],["ollama","serve"])
            self.assertEqual(launch.call_args.kwargs["env"]["OLLAMA_HOST"],"127.0.0.1:11434")
            runtime.close()
            process.terminate.assert_called_once()
    def test_no_installed_runtime(self):
        with patch("mia_runtime.local_models",side_effect=ConnectionRefusedError()),patch("mia_runtime.locate_ollama",return_value=None):
            runtime=LocalRuntime()
            self.assertEqual(runtime.prepare(lambda _:None),"unavailable")
            self.assertIn("executable not found",runtime.detail)

class HardwareResourceTests(unittest.TestCase):
    def test_hardware_candidate_is_evidence_gated(self):
        from mia_runtime import hardware_candidate
        host={"device":"ASUS ROG Xbox Ally (2025, Z2 A)"}
        report={"available_ram_bytes":7*1024**3,"external_power":False,
                "runtime_verified_owned":True,"resident_models_count":1,
                "backend":"vulkan","radeon_vulkan_discovered":True,
                "offloaded_layers":24,"allocation":{"placement":"hybrid","gpu_bytes":1024}}
        self.assertEqual(hardware_candidate(host,report),{"num_ctx":8192,"num_thread":4,"num_gpu":16})
        self.assertEqual(hardware_candidate(host,dict(report,offloaded_layers=8))["num_gpu"],8)
        for changed in ({"runtime_verified_owned":False},{"available_ram_bytes":2*1024**3},
                        {"external_power":None},{"resident_models_count":2},{"backend":"unknown"},
                        {"radeon_vulkan_discovered":False},{"offloaded_layers":None}):
            self.assertIsNone(hardware_candidate(host,dict(report,**changed)))
        self.assertIsNone(hardware_candidate({"device":"unknown"},report))
        cpu=dict(report,backend="cpu",allocation={"placement":"cpu"})
        self.assertEqual(hardware_candidate(host,cpu),{"num_ctx":8192,"num_thread":4,"num_gpu":0})

    def test_owned_probe_and_retention_expiry_are_observed(self):
        from mia_runtime import model_allocation
        runtime=LocalRuntime()
        row={"name":DEFAULT_MODEL,"size":2000,"size_vram":1000,"expires_at":"2026-12-05T12:00:00Z","digest":"test-digest"}
        self.assertEqual(model_allocation(DEFAULT_MODEL,{"models":[row]})["expires_at"],row["expires_at"])
        self.assertNotIn("expires_at",model_allocation(DEFAULT_MODEL,{"models":[dict(row,expires_at="not a timestamp")]}))
        with patch("mia_runtime._local_json",return_value={"models":[row]}) as query:
            self.assertEqual(runtime.battery_speech_evidence(DEFAULT_MODEL),{})
            query.assert_not_called()
            runtime.owned=Mock()
            runtime.owned.poll.return_value=None
            runtime.evidence=Mock()
            runtime.evidence.listening.return_value=True
            runtime.evidence.active_generation.return_value=1
            runtime.evidence.diagnostics.return_value={"backend":"vulkan","runner_generation":1}
            report=runtime.battery_speech_evidence(DEFAULT_MODEL,requested_layers=16)
            self.assertEqual(report["allocation"]["gpu_bytes"],1000)
            self.assertTrue(report["runtime_verified_owned"])
            self.assertEqual(report["resident_models_count"],1)
            query.assert_called_once_with("ps",timeout=.25)
            runtime.evidence.listening.return_value=False
            self.assertEqual(runtime.battery_speech_evidence(DEFAULT_MODEL),{})

    def test_benchmark_uses_requested_layers_and_stops_for_ram_pressure(self):
        from mia_runtime import quick_performance_benchmark
        low={"available_ram_bytes":2*1024**3,"allocation":{"placement":"cpu"}}
        snapshot=Mock(return_value=low)
        with patch("mia_mind.LocalModel") as model:
            report=quick_performance_benchmark(lambda _:None,snapshot=snapshot)
            model.return_value.answer.assert_not_called()
        snapshot.assert_called_once_with(None)
        self.assertTrue(report["pressure_stop"])
        self.assertFalse(report["results"][0]["all_quality_pass"])

    def test_preload_rechecks_headroom_after_acquiring_gate(self):
        from mia_mind import LocalModel
        runtime=LocalRuntime()
        runtime.status="ready"
        runtime.owned=Mock()
        runtime.owned.poll.return_value=None
        runtime.evidence=Mock()
        runtime.evidence.listening.return_value=True
        model=LocalModel(DEFAULT_MODEL)
        with patch("mia_awareness.device_status",side_effect=[{"available_ram_bytes":8*1024**3},{"available_ram_bytes":2*1024**3}]),patch("mia_runtime.Thread") as thread,patch("mia_mind.LocalModel") as loader:
            self.assertTrue(runtime.warm_owned_async(model,explicit=True))
            thread.call_args.kwargs["target"]()
            self.assertEqual(runtime.preload_status,"skipped_low_or_unknown_ram")
            loader.return_value.preload.assert_not_called()

    def test_comparison_reports_prompt_and_decode_phases_with_same_requested_options(self):
        from mia_runtime import quick_performance_benchmark, BENCHMARK_PRESETS
        snapshot=Mock(return_value={"available_ram_bytes":8*1024**3,"allocation":{"placement":"cpu"}})
        with patch("mia_mind.LocalModel") as model:
            adapter=model.return_value
            adapter.answer.side_effect=lambda message,context:message.split(": ")[-1].rstrip(".")
            adapter.last_metrics={"wall_seconds":3,"http_first_text_seconds":1.2,
                                  "prompt_eval_duration":900000000,"eval_duration":500000000,
                                  "load_duration":200000000,"prompt_eval_tokens_per_second":25,
                                  "eval_tokens_per_second":10}
            report=quick_performance_benchmark(lambda _:None,snapshot=snapshot)
        self.assertEqual(len(report["results"]),len(BENCHMARK_PRESETS))
        for row in report["results"]:
            self.assertTrue(row["all_quality_pass"])
            self.assertEqual(row["subsequent_quality_pass_samples"],2)
            self.assertEqual(row["subsequent_http_first_text_seconds"],1.2)
            self.assertEqual(row["subsequent_prompt_ms"],900)
            self.assertEqual(row["subsequent_decode_ms"],500)
            self.assertEqual(row["subsequent_model_load_ms"],200)
            self.assertEqual(row["subsequent_prompt_tokens_per_second"],25)
            self.assertEqual(row["subsequent_decode_tokens_per_second"],10)
        self.assertTrue(all(call.kwargs["stream"] is True for call in model.call_args_list))
        self.assertEqual([call.args[0] for call in snapshot.call_args_list],
                         [options.get("num_gpu") for options in BENCHMARK_PRESETS.values() for _ in range(6)])

class CorrectiveResourceTests(unittest.TestCase):
    def test_unknown_ram_stops_comparison_before_next_trial(self):
        from mia_runtime import quick_performance_benchmark
        good={"available_ram_bytes":8*1024**3,"allocation":{"placement":"cpu"}}
        for ram in (None,-1,True,0):
            with self.subTest(ram=ram),patch("mia_mind.LocalModel") as model:
                adapter=model.return_value
                adapter.answer.return_value="violet-731"
                adapter.last_metrics={"wall_seconds":1}
                snapshot=Mock(side_effect=[good,good,dict(good,available_ram_bytes=ram)])
                report=quick_performance_benchmark(lambda _:None,snapshot=snapshot)
                adapter.answer.assert_called_once()
                self.assertTrue(report["pressure_stop"])
                self.assertFalse(report["results"][0]["all_quality_pass"])

    def test_comparison_skips_preload_and_interactive_gate_contention(self):
        from mia_mind import LocalModel
        runtime=LocalRuntime()
        model=LocalModel(DEFAULT_MODEL)
        with patch("mia_runtime.quick_performance_benchmark",return_value={"results":[]}) as bench:
            with runtime._resource_gate:
                self.assertTrue(runtime.comparison(model,lambda _:None)["skipped_busy"])
            with model.engine_gate:
                self.assertTrue(runtime.comparison(model,lambda _:None)["skipped_busy"])
            bench.assert_not_called()
            def verify(*args,**kwargs):
                self.assertFalse(runtime._resource_gate.acquire(blocking=False))
                self.assertFalse(model.engine_gate.acquire(blocking=False))
                return {"results":[]}
            bench.side_effect=verify
            self.assertEqual(runtime.comparison(model,lambda _:None),{"results":[]})
            self.assertFalse(runtime._resource_gate.locked())
            self.assertFalse(model.engine_gate.locked())
            bench.side_effect=RuntimeError("probe failed")
            with self.assertRaises(RuntimeError):
                runtime.comparison(model,lambda _:None)
            self.assertFalse(runtime._resource_gate.locked())
            self.assertFalse(model.engine_gate.locked())

    def test_preload_and_comparison_share_admission_even_across_adapters(self):
        from mia_mind import LocalModel
        runtime=LocalRuntime()
        runtime.status="ready"
        runtime.owned=Mock()
        runtime.owned.poll.return_value=None
        runtime.evidence=Mock()
        runtime.evidence.listening.return_value=True
        model=LocalModel(DEFAULT_MODEL)
        other=LocalModel(DEFAULT_MODEL)
        with patch("mia_awareness.device_status",return_value={"available_ram_bytes":8*1024**3}),patch("mia_runtime.Thread") as thread,patch("mia_mind.LocalModel") as loader,patch("mia_runtime.quick_performance_benchmark") as bench:
            self.assertTrue(runtime.warm_owned_async(model,explicit=True))
            warm=thread.call_args.kwargs["target"]
            def during_preload(**kwargs):
                self.assertTrue(runtime.comparison(other,lambda _:None)["skipped_busy"])
                bench.assert_not_called()
            loader.return_value.preload.side_effect=during_preload
            warm()
            self.assertEqual(runtime.preload_status,"completed")
            self.assertFalse(runtime._resource_gate.locked())
            runtime._preload_attempted=False
            self.assertTrue(runtime.warm_owned_async(model,explicit=True))
            warm=thread.call_args.kwargs["target"]
            def during_comparison(*args,**kwargs):
                warm()
                self.assertEqual(runtime.preload_status,"skipped_busy")
                return {"results":[]}
            bench.side_effect=during_comparison
            runtime.comparison(other,lambda _:None)
            loader.return_value.preload.assert_called_once()

    def test_battery_probe_has_bounded_wait_and_single_flight(self):
        from threading import Event
        from time import monotonic
        runtime=LocalRuntime()
        runtime.owned=Mock()
        runtime.owned.poll.return_value=None
        runtime.evidence=Mock()
        runtime.evidence.listening.return_value=True
        runtime.evidence.active_generation.return_value=1
        runtime.evidence.diagnostics.return_value={"backend":"vulkan","runner_generation":1}
        row={"name":DEFAULT_MODEL,"size":2000,"size_vram":1000,"digest":"test-digest"}
        started,release,finished=Event(),Event(),Event()
        def stalled(*args,**kwargs):
            started.set()
            try:
                release.wait(5)
                return {"models":[row]}
            finally:
                finished.set()
        with patch("mia_runtime._local_json",side_effect=stalled) as query:
            try:
                before=monotonic()
                self.assertEqual(runtime.battery_speech_evidence(DEFAULT_MODEL),{})
                self.assertLess(monotonic()-before,2)
                self.assertTrue(started.is_set())
                self.assertEqual(runtime.battery_speech_evidence(DEFAULT_MODEL),{})
                query.assert_called_once()
            finally:
                release.set()
                self.assertTrue(finished.wait(2))
                # Wait for the probe's finally block, not just the mocked read.
                self.assertTrue(runtime._battery_probe_gate.acquire(timeout=2))
                runtime._battery_probe_gate.release()

    def test_probe_rejects_runner_generation_change_during_read(self):
        runtime=LocalRuntime()
        runtime.owned=Mock()
        runtime.owned.poll.return_value=None
        runtime.evidence=Mock()
        runtime.evidence.listening.return_value=True
        runtime.evidence.active_generation.return_value=1
        runtime.evidence.diagnostics.return_value={"backend":"vulkan","runner_generation":1}
        row={"name":DEFAULT_MODEL,"size":2000,"size_vram":1000,"digest":"test-digest"}
        def changed(*args,**kwargs):
            runtime.evidence.active_generation.return_value=2
            return {"models":[row]}
        with patch("mia_runtime._local_json",side_effect=changed):
            self.assertEqual(runtime.battery_speech_evidence(DEFAULT_MODEL),{})

class IntegratedPriorityTests(unittest.TestCase):
    def test_foreground_request_cancels_startup_preload_before_dispatch(self):
        from mia_mind import LocalModel
        runtime=LocalRuntime()
        runtime.status="ready"
        runtime.owned=Mock()
        runtime.owned.poll.return_value=None
        runtime.evidence=Mock()
        runtime.evidence.listening.return_value=True
        model=LocalModel(DEFAULT_MODEL)
        with patch("mia_awareness.device_status",return_value={"available_ram_bytes":8*1024**3}),patch.dict(os.environ,{"MIA_PRELOAD":"1"}),patch("mia_runtime.performance_enabled",return_value=True),patch("mia_runtime.Thread") as thread,patch("mia_mind.LocalModel") as loader:
            self.assertTrue(runtime.warm_owned_async(model))
            runtime.note_foreground_request()
            thread.call_args.kwargs["target"]()
            self.assertEqual(runtime.preload_status,"skipped_foreground")
            loader.return_value.preload.assert_not_called()
            self.assertFalse(runtime._resource_gate.locked())
            self.assertFalse(model.engine_gate.locked())
            # A deliberate later preload must still be available.
            self.assertTrue(runtime.warm_owned_async(model,explicit=True))
            thread.call_args.kwargs["target"]()
            loader.return_value.preload.assert_called_once_with(options=model.runner_options)
            self.assertEqual(runtime.preload_status,"completed")

    def test_foreground_arriving_during_ram_check_prevents_dispatch(self):
        from mia_mind import LocalModel
        runtime=LocalRuntime()
        runtime.status="ready"
        runtime.owned=Mock()
        runtime.owned.poll.return_value=None
        runtime.evidence=Mock()
        runtime.evidence.listening.return_value=True
        model=LocalModel(DEFAULT_MODEL)
        def status():
            runtime.note_foreground_request()
            return {"available_ram_bytes":8*1024**3}
        with patch("mia_awareness.device_status",side_effect=[{"available_ram_bytes":8*1024**3},None]) as check,patch.dict(os.environ,{"MIA_PRELOAD":"1"}),patch("mia_runtime.performance_enabled",return_value=True),patch.object(runtime._foreground_requested,"wait",return_value=False),patch("mia_runtime.Thread") as thread,patch("mia_mind.LocalModel") as loader:
            self.assertTrue(runtime.warm_owned_async(model))
            check.side_effect=status
            thread.call_args.kwargs["target"]()
            self.assertEqual(runtime.preload_status,"skipped_foreground")
            loader.return_value.preload.assert_not_called()
            self.assertFalse(model.engine_gate.locked())

    def test_gate_wait_metric_includes_real_lock_wait_not_model_time(self):
        import io,json
        from threading import Thread,Event
        from time import sleep
        from mia_mind import LocalModel
        model=LocalModel(DEFAULT_MODEL)
        started=Event()
        result=[]
        payload=json.dumps({"message":{"content":"fixture reply"},"done":True}).encode()
        # Signal the actual acquire attempt. Prompt construction under CPU
        # contention used to consume most of the artificial hold interval.
        real_gate=model.engine_gate
        class ObservedGate:
            def acquire(self, *args, **kwargs):
                started.set()
                return real_gate.acquire(*args, **kwargs)

            def release(self):
                real_gate.release()
        def run():
            result.append(model.answer("Explain a fictional hiking route.",{"language":"en"}))
        with patch.object(model,"_connect",side_effect=lambda *_:io.BytesIO(payload)), \
                patch.object(model,"engine_gate",ObservedGate()):
            with real_gate:
                thread=Thread(target=run)
                thread.start()
                self.assertTrue(started.wait(2))
                sleep(.12)
            thread.join(5)
            self.assertFalse(thread.is_alive())
        self.assertEqual(result,["fixture reply"])
        self.assertGreater(model.last_metrics["engine_gate_wait_seconds"],.05)
        self.assertLessEqual(model.last_metrics["engine_gate_wait_seconds"],model.last_metrics["wall_seconds"]+.001)
        print("3F synthetic contention: "+json.dumps(model.last_metrics,sort_keys=True),flush=True)
