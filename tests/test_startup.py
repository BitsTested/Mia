import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import mia_start as startup

class StartupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.env = self.root / "voice-venv"
        self.python = startup.environment_python(self.env)
        self.marker = self.env / ".mia-voice-requirements"
        self.fingerprint = hashlib.sha256((startup.ROOT / "requirements-voice.txt").read_bytes()).hexdigest()

    def tearDown(self):
        self.tmp.cleanup()

    def existing_env(self, marked=True):
        self.python.parent.mkdir(parents=True)
        self.python.touch()
        if marked:
            self.marker.write_text(self.fingerprint, encoding="ascii")

    def test_ready_environment_no_download_or_prompt(self):
        self.existing_env()
        with patch.object(startup, "run", return_value=0) as run, patch.object(startup, "approve") as ask:
            self.assertEqual(startup.prepare_voice(directory=self.env, base_python="base", ask=ask),
                             (str(self.python), True))
            ask.assert_not_called()
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][-1], "--check")

    def test_existing_unmarked_environment_reused(self):
        self.existing_env(marked=False)
        with patch.object(startup, "run", return_value=0) as run:
            result = startup.prepare_voice(directory=self.env, base_python="base", ask=lambda _: self.fail("unexpected prompt"))
        self.assertEqual(result, (str(self.python), True))
        self.assertEqual(run.call_count, 1)
        self.assertEqual(self.marker.read_text(), self.fingerprint)

    def test_declining_first_run_keeps_typed_mode(self):
        with patch.object(startup, "run") as run:
            result = startup.prepare_voice(directory=self.env, base_python="base", ask=lambda _: False)
        self.assertEqual(result, ("base", False))
        run.assert_not_called()

    def test_first_run_creates_environment_installs_and_checks(self):
        calls = []
        checks = 0
        def fake_run(args, **kwargs):
            nonlocal checks
            calls.append([str(a) for a in args])
            if "-m" in args and "venv" in args:
                self.existing_env(marked=False)
            if args[-1] == "--check":
                checks += 1
                return 3 if checks == 1 else 0
            return 0
        with patch.object(startup, "run", side_effect=fake_run):
            result = startup.prepare_voice(directory=self.env, base_python="base", ask=lambda _: True)
        self.assertEqual(result, (str(self.python), True))
        self.assertEqual(self.marker.read_text(), self.fingerprint)
        self.assertTrue(any("venv" in c for c in calls))
        self.assertTrue(any("pip" in c for c in calls))
        self.assertTrue(any("--prepare" in c for c in calls))

    def test_cached_dependencies_missing_model_does_not_reinstall_packages(self):
        self.existing_env()
        with patch.object(startup, "run", side_effect=[3, 3, 0, 0]) as run:
            result = startup.prepare_voice(directory=self.env, base_python="base", ask=lambda _: True)
        self.assertEqual(result, (str(self.python), True))
        self.assertFalse(any("pip" in c.args[0] for c in run.call_args_list))

    def test_failure_keeps_typed_mode(self):
        self.existing_env()
        with patch.object(startup, "run", side_effect=[2, 1]):
            result = startup.prepare_voice(directory=self.env, base_python="base", ask=lambda _: True)
        self.assertEqual(result, ("base", False))

    def test_start_with_installed_model_and_voice(self):
        with patch.object(startup, "prepare_voice", return_value=("voice-python", True)), \
             patch.object(startup.shutil, "which", return_value="ollama"), \
             patch.object(startup, "run", return_value=0) as run, \
             patch.object(startup.sys, "argv", ["mia_start.py"]), \
             patch.object(startup, "approve") as ask, \
             patch.object(startup.sys, "version_info", (3,12,0)):
            self.assertEqual(startup.main(), 0)
        ask.assert_not_called()
        args = run.call_args.args[0]
        self.assertIn("--intelligent", args)
        self.assertIn("--voice-ready", args)
        self.assertNotIn("pull", [str(a) for c in run.call_args_list for a in c.args[0]])

    def test_start_without_ollama_uses_local_fallback(self):
        with patch.object(startup, "prepare_voice", return_value=("base", False)), \
             patch.object(startup.shutil, "which", return_value=None), \
             patch.object(startup, "run", return_value=0) as run, \
             patch.object(startup.sys, "argv", ["mia_start.py"]), \
             patch.object(startup.sys, "version_info", (3,12,0)):
            self.assertEqual(startup.main(), 0)
        self.assertNotIn("--intelligent", run.call_args.args[0])
        self.assertNotIn("--voice-ready", run.call_args.args[0])
