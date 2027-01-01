"""Make cancellation coincide exactly with the read ending, without sleeps."""
from contextlib import closing
from http.client import IncompleteRead
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from mia_desktop_session import DesktopSession
from mia_inference_http import AnswerCancelled
from mia_mind import DEFAULT_MODEL, LocalModel, read_chat_stream


class EndingStream(BytesIO):
    def __init__(self, cancel=None, failure=None):
        super().__init__(b'{"done":false,"message":{"content":"unfinished"}}\n')
        self.cancel = cancel
        self.failure = failure

    def readline(self, limit=-1):
        line = super().readline(limit)
        if not line:
            if self.cancel is not None:
                self.cancel.set()
            if self.failure is not None:
                raise self.failure
        return line


class CancelAtReadEnd(TestCase):
    def test_cancel_during_eof_read(self):
        cancelled = Event()
        with self.assertRaises(AnswerCancelled):
            read_chat_stream(EndingStream(cancelled), 2048, lambda _: None, cancelled.is_set)

    def test_cancel_during_unsuccessful_read(self):
        for error in (TimeoutError(), ConnectionResetError(), IncompleteRead(b""), ValueError("closed")):
            cancelled = Event()
            with self.subTest(error=type(error).__name__), self.assertRaises(AnswerCancelled):
                read_chat_stream(EndingStream(cancelled, error), 2048, lambda _: None, cancelled.is_set)

    def test_ordinary_eof_and_read_errors_keep_original_classification(self):
        for check in (None, Event().is_set):
            with self.assertRaisesRegex(ValueError, "without a completed response"):
                read_chat_stream(EndingStream(), 2048, lambda _: None, check)
            for error in (TimeoutError(), ConnectionResetError(), IncompleteRead(b""), ValueError("closed")):
                with self.assertRaises(type(error)) as caught:
                    read_chat_stream(EndingStream(failure=error), 2048, lambda _: None, check)
                self.assertIs(caught.exception, error)

    def test_desktop_reports_cancellation_without_speech_history_or_retry(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True)
        model.cancel_event = Event()
        model.answer_cancelled = model.cancel_event.is_set
        with TemporaryDirectory() as directory, closing(DesktopSession(
                Path(directory) / "test.db", model=model, speech=object())) as ui:
            ui.configure("en", True, None)
            for error in (None, TimeoutError()):
                model.cancel_event.clear()
                with self.subTest(error=type(error).__name__), patch.object(
                        model, "_connect", return_value=EndingStream(model.cancel_event, error)) as send:
                    result = ui.respond("Could you suggest a name for a garden?", lambda _: None)
                    send.assert_called_once()
                    self.assertFalse(result["speak"])
                    self.assertNotIn("unfinished", result["text"])
                    self.assertFalse(ui.mind.session_turns)
                    self.assertEqual(result["inference_failure"], "cancelled")
