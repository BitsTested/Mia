import unittest
from unittest.mock import patch,Mock
from mia_mind import DEFAULT_MODEL
from mia_runtime import LocalRuntime

class RuntimeTests(unittest.TestCase):
    def test_opt_in_performance_options_and_owned_server_only(self):
        from mia_runtime import performance_model_options
        from mia_mind import LocalModel
        with patch.dict("os.environ",{"MIA_PERFORMANCE":"1","MIA_VULKAN":"1","MIA_GPU_LAYERS":"16","MIA_CPU_THREADS":"4"},clear=True):
            adapter=LocalModel(DEFAULT_MODEL,**performance_model_options())
            self.assertEqual(adapter.runner_options,{"num_ctx":8192,"num_gpu":16,"num_thread":4})
            process=Mock()
            process.poll.return_value=None
            with patch("mia_runtime.local_models",side_effect=[OSError("offline"),{DEFAULT_MODEL}]),patch("mia_runtime.locate_ollama",return_value="ollama"),patch("mia_runtime.subprocess.Popen",return_value=process) as launch:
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
        with patch("mia_mind.LocalModel") as model,patch("mia_runtime.performance_snapshot",return_value={"allocation":{"placement":"cpu"}}):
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
        with patch("mia_runtime.local_models",side_effect=[OSError("offline"),OSError("starting"),{DEFAULT_MODEL}]),patch("mia_runtime.locate_ollama",return_value="ollama"),patch("mia_runtime.subprocess.Popen",return_value=process),patch("mia_runtime.time.sleep"):
            runtime=LocalRuntime()
            self.assertEqual(runtime.prepare(lambda _:None),"ready")
            runtime.close()
            process.terminate.assert_not_called()

    def test_refused_connection_retries_once_but_timeout_does_not(self):
        from urllib.error import URLError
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

    def test_repeated_real_child_startup_and_cleanup(self):
        # Real subprocess and HTTP transport, synthetic engine. Never bind
        # Ollama's production port or touch the owner's model files.
        import sys
        import tempfile
        from pathlib import Path
        from urllib.request import Request
        import subprocess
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
                    raise OSError("Synthetic engine not started")
                port=portfile.read_text(encoding="ascii").strip()
                if not port:
                    raise OSError("Synthetic engine starting")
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
        with patch("mia_runtime.local_models",side_effect=[OSError("offline"),{DEFAULT_MODEL}]),patch("mia_runtime.locate_ollama",return_value="ollama"),patch("mia_runtime.subprocess.Popen",return_value=process) as launch:
            runtime=LocalRuntime()
            self.assertEqual(runtime.prepare(lambda _:None),"ready")
            self.assertEqual(launch.call_args.args[0],["ollama","serve"])
            self.assertEqual(launch.call_args.kwargs["env"]["OLLAMA_HOST"],"127.0.0.1:11434")
            runtime.close()
            process.terminate.assert_called_once()
    def test_no_installed_runtime(self):
        with patch("mia_runtime.local_models",side_effect=OSError("offline")),patch("mia_runtime.locate_ollama",return_value=None):
            self.assertEqual(LocalRuntime().prepare(lambda _:None),"unavailable")
