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
