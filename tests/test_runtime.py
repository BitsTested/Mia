import unittest
from unittest.mock import patch,Mock
from mia_mind import DEFAULT_MODEL
from mia_runtime import LocalRuntime

class RuntimeTests(unittest.TestCase):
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
