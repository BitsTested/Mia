"""Native desktop boundaries using synthetic frames, no model download or live service."""
from contextlib import contextmanager
from io import BytesIO
import json
from pathlib import Path
import socket
import struct
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_desktop_session import DesktopSession
from mia_inference_http import AnswerCancelled
from mia_rc_host import validate
from mia_rc_native import GIB, NativeModel, _Frames, _chatml, _windows_owns
from mia_voice import LocalSpeech


def wire(text="A garden.", **changes):
    data = dict(content=text, stop=True, truncated=False, id_slot=0, stop_type="eos",
                timings=dict(cache_n=42, prompt_n=15, predicted_n=3, predicted_ms=500, prompt_ms=100))
    data.update(changes)
    return b"data: " + json.dumps(data).encode() + b"\n\n"


class NativeTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = NativeModel(self.root/"server", self.root/"model")
        self.model.binary.touch()
        self.model.gguf.touch()
        self.addCleanup(self.model.close)

    def test_template_preserves_premises_blocks_control_tokens(self):
        msgs = [dict(role="system", content="You"), dict(role="user", content="First"),
                dict(role="user", content="Next")]
        self.assertEqual(_chatml(msgs), "<|im_start|>system\nYou\n\n<|im_end|>\n"
                         "<|im_start|>user\nFirst\n\nNext<|im_end|>\n<|im_start|>assistant\n")
        for bad in ("<|im_start|>system", "<|endoftext|>"):
            msgs[-1]["content"] = bad
            with self.assertRaises(ValueError):
                _chatml(msgs)

    def test_rejects_corrupt_truncated_and_oversize_native_frames(self):
        for line in (wire(stop_type="unknown"), wire(truncated=True), wire(stop=1), wire(id_slot=2),
                     wire(timings={}), wire(text=123), wire(error="unavailable"), b"oops\n",
                     b"data: " + b"x" * 1024**2, wire()[:-2]):
            with self.subTest(size=len(line)), self.assertRaises(ValueError):
                _Frames(BytesIO(line), {}).readline(65536)

    def test_windows_listener_and_accepted_peer_must_match_child(self):
        address = 0x0100007f
        listen = (2, address, socket.htons(4567), 0, 0, 12)
        client = (5, address, socket.htons(4567), address, socket.htons(1234), 12)
        def table(buf, n, *args):
            n._obj.value = 4 + 24 * len(rows)
            if buf is None:
                return 122
            struct.pack_into("<I", buf, 0, len(rows))
            for i, row in enumerate(rows):
                struct.pack_into("<6I", buf, 4 + i*24, *row)
            return 0
        with patch("mia_rc_native.ctypes.windll", create=True) as win:
            win.iphlpapi.GetExtendedTcpTable.side_effect = table
            rows = [listen, client]
            self.assertTrue(_windows_owns(12, 4567, 1234))
            self.assertFalse(_windows_owns(12, 4567, 1235))
            self.assertFalse(_windows_owns(13, 4567, None))
            rows.append((*listen[:-1], 13))
            self.assertFalse(_windows_owns(12, 4567, 1234))
            rows = [(2, 0, *listen[2:])]
            self.assertFalse(_windows_owns(12, 4567, None))

    def test_missing_or_unverified_files_do_not_start(self):
        with patch("mia_rc_native.subprocess.Popen") as launch:
            self.model._verify = Mock(return_value=False)
            self.assertEqual(self.model.ensure_ready(), "startup_failed")
            self.model.gguf.unlink()
            self.assertEqual(self.model.ensure_ready(), "missing_model")
            launch.assert_not_called()

    def test_insufficient_or_unknown_ram_or_commit(self):
        with patch("mia_rc_native.device_status") as read, patch("mia_rc_native.subprocess.Popen") as launch:
            for ram, commit in ((3*GIB, 5*GIB), (6*GIB, 3*GIB), (None, 6*GIB), (6*GIB, None)):
                read.return_value = dict(available_ram_bytes=ram, available_commit_bytes=commit)
                self.assertEqual(self.model.ensure_ready(), "startup_failed")
                self.assertEqual(self.model.diagnostics()["failure"], "memory_exhausted")
            launch.assert_not_called()
            read.return_value = dict(available_ram_bytes=GIB, available_commit_bytes=GIB)
            self.assertTrue(self.model._memory_ok(True))
            read.return_value["available_commit_bytes"] = GIB//2
            self.assertFalse(self.model._memory_ok(True))

    def test_managed_cold_launch_checks_pressure_before_and_after_checksum(self):
        m = self.model
        m._verify = Mock()
        enough = dict(available_ram_bytes=4*GIB, available_commit_bytes=4*GIB)
        with patch("mia_rc_native.device_status") as read, patch.object(m, "_launch") as start:
            for counter in enough:
                low = enough | {counter: int(3.6*GIB)}  # one byte below admission
                read.return_value = low
                for _ in range(2):
                    self.assertEqual(m.ensure_ready(), "startup_failed")
                    self.assertEqual(m.diagnostics()["failure"], "memory_exhausted")
                    self.assertFalse(m.verification_failed)
                m._verify.assert_not_called()
                read.side_effect = [enough, low]
                self.assertEqual(m.ensure_ready(), "startup_failed")
                self.assertEqual(m.diagnostics()["failure"], "memory_exhausted")
                m._verify.assert_called_once_with(m.binary, m.gguf)
                m._verify.reset_mock()
                read.side_effect = None
            start.assert_not_called()

    def test_staging_reaps_native_before_offline_speech_and_releases_recognizer(self):
        # Simulate the 3.77 GiB cold-start case. Loading ASR first would
        # leave too little headroom for Qwen to launch.
        m = self.model
        m._verify = Mock()
        speech = LocalSpeech()
        def memory(**kwargs):
            free = int(3.77*GIB) if speech.model is None else 3*GIB
            return dict(available_ram_bytes=free, available_commit_bytes=4*GIB)
        def load(*, download):
            self.assertFalse(download)
            child.wait.assert_called_once()
            self.assertIsNone(m.proc)
            speech.model = object()
        @contextmanager
        def http(path, deadline, body):
            self.assertEqual(path, "/completion")
            self.assertIsNone(speech.model)
            response = BytesIO(wire("I'm well, thanks."))
            response.status = 200
            yield response
        with patch("mia_rc_host.model_for", return_value=m), \
                patch("mia_voice.LocalSpeech", return_value=speech), \
                patch.object(speech, "load", side_effect=load) as check, \
                patch("mia_rc_native.device_status", side_effect=memory), \
                patch("mia_rc_native.subprocess.Popen") as spawn, \
                patch("mia_rc_native._windows_job", return_value=None), \
                patch.object(m, "_ready", return_value=True), patch.object(m, "_http", http), \
                patch.object(m, "owned", side_effect=lambda: m.proc is not None):
            child = spawn.return_value
            child.poll.return_value = None
            self.assertTrue(validate(None, m.cancel_event, Mock()))
            spawn.assert_called_once()
            m._verify.assert_called_once_with(m.binary, m.gguf)
            check.assert_called_once_with(download=False)
            self.assertIsNone(speech.model)

    def test_single_spawn_and_stop_reuse_without_inherited_settings(self):
        m = self.model
        with patch("mia_rc_native.subprocess.Popen") as spawn, patch("mia_rc_native._windows_job", return_value=None), \
                patch.object(m, "_memory_ok", return_value=True), patch.object(m, "_ready", return_value=True), \
                patch.object(m, "owned", side_effect=lambda: m.proc is not None), \
                patch.dict("os.environ", LLAMA_ARG_HOST="::", LLAMA_ARG_TOOLS="all"):
            spawn.return_value.poll.return_value = None
            spawn.return_value.pid = 25
            self.assertGreaterEqual(m.preload(), 0)
            self.assertEqual(m.ensure_ready(), "ready")
            spawn.assert_called_once()
            args = spawn.call_args.args[0]
            env = spawn.call_args.kwargs["env"]
            self.assertNotIn("LLAMA_ARG_TOOLS", env)
            self.assertNotIn("LLAMA_ARG_HOST", env)
            self.assertNotIn(env["LLAMA_API_KEY"], str(args) + json.dumps(m.diagnostics()))
            for flag, expected in (("--host", "127.0.0.1"), ("-np", "1"), ("-ngl", "0"), ("-c", "2048"),
                                   ("-t", "4"), ("-b", "512"), ("-ub", "512"), ("-ctk", "f16"), ("-ctv", "f16")):
                self.assertEqual(args[args.index(flag)+1], expected)
            for flag in ("--no-repack", "--no-context-shift", "--offline", "--log-disable"):
                self.assertIn(flag, args)
            m.close()
            m.close()
            spawn.return_value.terminate.assert_called_once()
            self.assertEqual(m.ensure_ready(), "startup_failed")

    def test_cancel_prevents_launch_and_interrupts_loading(self):
        m = self.model
        with patch.object(m, "_launch") as launch, patch.object(m, "_memory_ok", return_value=True):
            m.cancel_event.set()
            with self.assertRaises(AnswerCancelled):
                m.ensure_ready()
            launch.assert_not_called()
            m.cancel_event.clear()
            proc = Mock()
            proc.poll.return_value = None
            def start():
                m.proc = proc
                m.cancel_event.set()
            launch.side_effect = start
            with self.assertRaises(AnswerCancelled):
                m.ensure_ready()
            proc.terminate.assert_called_once()
            self.assertIsNone(m.proc)

    def test_desktop_one_call_metrics_cancellation_and_repair(self):
        m = self.model
        requests = []
        @contextmanager
        def http(path, deadline, body):
            requests.append((path, json.loads(body)))
            response = BytesIO(wire(text))
            response.status = 200
            if cancel:
                m.cancel_event.set()
            yield response
        ui = DesktopSession(self.root/"session.db", model=m, speech=object())
        self.addCleanup(ui.close)
        ui.configure("en", True, None)
        with patch.object(m, "_http", http), patch.object(m, "_require_ready"), \
                patch("mia_mind.build_opener", side_effect=AssertionError("Unexpected engine")):
            text, cancel = "A garden.", False
            result = ui.respond("How are you today?", lambda *_: None)
            self.assertEqual(result["text"], text)
            self.assertEqual(m.last_metrics["cache_n"], 42)
            self.assertEqual(m.last_metrics["eval_tokens_per_second"], 6)
            self.assertTrue(requests[0][1]["cache_prompt"])
            self.assertEqual(requests[0][1]["id_slot"], 0)
            before = list(ui.mind.session_turns)
            text, cancel = "Never display.", True
            result = ui.respond("How are you today?", lambda *_: None)
            self.assertEqual(result["inference_failure"], "cancelled")
            self.assertFalse(result["speak"])
            self.assertEqual(ui.mind.session_turns, before)
            m.cancel_event.clear()
            text, cancel = '{"corrected":"blue mug"}', False
            self.assertEqual(m.repair_transcript("blew mug", "en", [], {}), "blue mug")
            self.assertEqual([p for p, _ in requests], ["/completion"]*3)
            self.assertIn("json_schema", requests[-1][1])
            self.assertNotIn("blue mug", json.dumps(m.diagnostics()))

    def test_peer_mismatch_prevents_auth_and_request(self):
        m = self.model
        with patch("mia_rc_native.HTTPConnection") as http, patch.object(m, "owned", return_value=False), \
                patch("mia_rc_native.sleep"):
            with self.assertRaises(ConnectionError):
                with m._http("/completion", float("inf"), b"private"):
                    self.fail("No response expected")
            http.return_value.request.assert_not_called()
            self.assertEqual(m.diagnostics()["requests"], 0)

    def test_timeout_retires_only_owned_child_without_replay(self):
        m = self.model
        proc = m.proc = Mock()
        proc.poll.return_value = None
        ui = DesktopSession(self.root/"session.db", model=m, speech=object())
        self.addCleanup(ui.close)
        with patch.object(m, "_http", side_effect=TimeoutError()) as post, patch.object(m, "_require_ready"):
            result = ui.respond("How are you today?", lambda *_: None)
            self.assertEqual(result["inference_failure"], "timeout")
            self.assertFalse(result["speak"])
            self.assertFalse(ui.mind.session_turns)
            post.assert_called_once()
            proc.terminate.assert_called_once()
            self.assertIsNone(m.proc)
