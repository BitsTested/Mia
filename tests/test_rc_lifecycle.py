"""Exercise the real desktop queue against an isolated installation and fake engines."""
from contextlib import ExitStack, contextmanager
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_dependency_download import check_cancel
from mia_inference_http import check_interruption
import mia_rc_host as host
import mia_rc_migrate as rc

try:
    import test_rc_migrate as fixtures  # unittest discovery with -s tests
except ModuleNotFoundError:
    from tests import test_rc_migrate as fixtures


class LifecycleTests(TestCase):
    def setUp(self):
        patches = ExitStack()
        self.addCleanup(patches.close)
        try:
            import tkinter
        except ModuleNotFoundError as exc:
            if exc.name not in ("tkinter", "_tkinter"):
                raise
            empty = SimpleNamespace(ttk=None, messagebox=None, simpledialog=None, filedialog=None)
            patches.enter_context(patch.dict("sys.modules", tkinter=empty))
        path = Path(__file__).resolve().parents[1] / "mia_desktop.pyw"
        loader = SourceFileLoader("rc_desktop", str(path))
        self.desktop = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(self.desktop)
        self.notify = patches.enter_context(patch("mia_update_window.notify"))
        # Reuse the synthetic pinned ZIP, app, databases and model hashes.
        self.data = fixtures.NativeMigrationTests()
        self.addCleanup(self.data.doCleanups)
        self.data.setUp()
        self.paths = self.data.install()
        patches.enter_context(patch.object(Path, "home", return_value=self.data.home))
        self.managed = self.desktop.LocalRuntime(managed_cache=self.data.model.parent.parent)
        self.managed.start_configured = Mock(return_value="ready")
        self.managed.configure_ally = Mock(return_value=False)
        self.managed.warm_owned_async = Mock()
        self.spawn = patches.enter_context(patch("mia_rc_native.subprocess.Popen",
                                                 side_effect=AssertionError("Unexpected process launch")))

    def select(self):
        return host.select(self.data.app, self.managed)

    def worker(self, runtime, model):
        def session():
            return self.desktop.DesktopSession(self.data.root / "worker" / "mind.sqlite3",
                                               model=model, speech=object(), review_first=True)
        worker = self.desktop.Worker(session, runtime)
        def cleanup():
            if worker.thread.is_alive():
                worker.submit("close")
                worker.thread.join(5)
            self.assertFalse(worker.thread.is_alive())
        self.addCleanup(cleanup)
        return worker

    def until(self, worker, event):
        seen = {}
        while True:
            key, payload = worker.events.get(timeout=5)
            self.assertNotIn(key, ("error", "fatal", "reply_partial"), payload)
            seen[key] = payload
            if key == event:
                return seen
            self.assertNotEqual(key, "closed")

    def test_changed_model_never_falls_back_or_rehashes_on_ordinary_turns(self):
        blob = self.data.model
        blob.write_bytes(b"x" * blob.stat().st_size)
        with patch.object(rc, "_verify_model", wraps=rc._verify_model) as verify:
            model = self.select()
            verify.assert_not_called()
            worker = self.worker(model, model)
            self.assertEqual(self.until(worker, "ready")["runtime"], "verification_failed")
            worker.submit("respond", "How are you today?")
            reply = self.until(worker, "idle")["reply"]
            self.assertIn("verify", reply["text"])
            self.assertFalse(reply["speak"])
            self.assertEqual(verify.call_count, 1)
            worker.submit("retry_runtime")
            self.assertEqual(self.until(worker, "idle")["runtime"], "verification_failed")
            self.assertEqual(verify.call_count, 2)
        self.managed.start_configured.assert_not_called()
        self.managed.warm_owned_async.assert_not_called()
        self.spawn.assert_not_called()

    def test_bundle_only_failure_allows_verified_stock_fallback(self):
        self.paths.binary.write_bytes(b"damaged")
        self.assertIs(self.select(), self.managed)
        self.notify.assert_called_once()
        self.data.model.write_bytes(b"damaged")
        with self.assertRaisesRegex(RuntimeError, "Neither engine"):
            self.select()
        self.notify.assert_called_once()
        self.spawn.assert_not_called()

    def test_untrusted_source_or_receipt_prevents_both_engines(self):
        for path in (self.data.app / "mia_desktop.pyw", self.data.selection):
            original = path.read_bytes()
            path.write_bytes(b"damaged")
            with self.assertRaisesRegex(RuntimeError, "Neither engine"):
                self.select()
            path.write_bytes(original)
        self.notify.assert_not_called()
        self.spawn.assert_not_called()

    def test_failed_staging_never_implicitly_selects_managed(self):
        self.assertTrue(rc.rollback(self.data.app))
        with patch("mia_update_window.progress_window", return_value=(None, ValueError("corrupt"))):
            with self.assertRaisesRegex(RuntimeError, "No engine was selected"):
                host.select(self.data.app, self.managed, stage_requested=True)
        self.spawn.assert_not_called()

    def test_rollback_restores_stock_worker_without_rc_dialogue(self):
        self.assertTrue(rc.rollback(self.data.app))
        runtime = self.select()
        self.assertIs(runtime, self.managed)
        model = self.desktop.LocalModel("synthetic", ordinary_prompt=True)
        worker = self.worker(runtime, model)
        self.assertEqual(self.until(worker, "ready")["runtime"], "ready")
        self.assertFalse(getattr(model, "rc_dialogue", False))
        self.managed.start_configured.assert_called_once()
        self.managed.warm_owned_async.assert_called_once()

    def test_runtime_requires_explicit_native_flag(self):
        runtime = Mock()
        runtime.prepare.return_value = "unavailable"
        worker = self.worker(runtime, object())
        self.assertEqual(self.until(worker, "ready")["runtime"], "unavailable")
        worker.submit("close")
        self.until(worker, "closed")
        runtime.prepare.assert_called_once()
        runtime.note_foreground_request.assert_called_once()
        runtime.request_close.assert_not_called()

    def test_close_interrupts_startup_checksum_without_launch(self):
        model = self.select()
        entered, release = Event(), Event()
        seen = []
        def verify(path, cancel):
            entered.set()
            release.wait(5)
            seen.append(cancel.is_set())
            check_cancel(cancel)
        with patch.object(rc, "_verify_model", side_effect=verify):
            worker = self.worker(model, model)
            try:
                self.assertTrue(entered.wait(5))
                worker.submit("close")
                self.assertTrue(model.is_set())
            finally:
                release.set()
            self.assertNotIn("ready", self.until(worker, "closed"))
        self.assertEqual(seen, [True])
        self.spawn.assert_not_called()

    def test_cleanup_error_still_ends_desktop_polling(self):
        model = self.select()
        model.ensure_ready = Mock(return_value="ready")
        model.close = Mock(side_effect=OSError("Synthetic cleanup error"))
        worker = self.worker(model, model)
        self.until(worker, "ready")
        worker.submit("close")
        self.assertEqual(worker.events.get(timeout=5), ("fatal", "Synthetic cleanup error"))
        self.assertEqual(worker.events.get(timeout=5), ("closed", None))

    def test_close_interrupts_file_work_without_a_speech_turn(self):
        model = self.select()
        model.ensure_ready = Mock(return_value="ready")
        entered, release = Event(), Event()
        @contextmanager
        def stalled(path, deadline, body):
            entered.set()
            release.wait(5)
            check_interruption(model, deadline)
            self.fail("File request was not interrupted")
            yield
        model._http = stalled
        worker = self.worker(model, model)
        self.until(worker, "ready")
        source = self.data.root / "example.txt"
        source.write_text("Sample text", encoding="utf8")
        worker.submit("read_selected_file", source, "What does this say?")
        try:
            self.assertTrue(entered.wait(5))
            worker.submit("close")
            self.assertTrue(model.is_set())
        finally:
            release.set()
        self.assertNotIn("reply", self.until(worker, "closed"))
        self.spawn.assert_not_called()
