"""1E-A timing diagnostics: synthetic transport, not physical latency proof."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_voice import Transcript

class FakeSpeech:
    def __init__(self):
        self.model = None
        self.device = None
        self.last_record_metrics = {"audio_preprocess_ms":1.0}
        self.calls = 0
    def load(self, download=False):
        self.model = object()
    def record(self, *args, **kwargs):
        return None
    def transcribe(self, audio, language):
        self.calls += 1
        return Transcript("", "ja", 0.1, ()) if self.calls == 1 else Transcript("What is my name?", "en", 0.9, ())

class TimingTests(unittest.TestCase):
    def test_retry_counts_and_review_and_no_stale_voice_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            speech = FakeSpeech()
            session = DesktopSession(Path(folder)/"test.sqlite3", LocalModel(DEFAULT_MODEL), speech)
            try:
                session.configure("auto", False, None)
                session.respond("/remember My name is Taylor Reed.", lambda _:None)
                result = session.listen(lambda _:None)
                self.assertEqual(result["suggestion"],"What is my name?")
                self.assertEqual(len(session.pipeline_timings["asr_passes_ms"]),2)
                self.assertTrue(session.pipeline_timings["asr_model_cold"])
                self.assertEqual(session.pipeline_timings["repair_attempts"],0)
                confirmed = session.confirm("What is my name?", lambda _:None)
                self.assertIn("Taylor Reed",confirmed["text"])
                trace = dict(session.pipeline_timings)
                self.assertEqual(trace["neural_answer_attempts"],0)
                self.assertGreaterEqual(trace["backend_review_to_confirmation_submit_ms"],0)
                self.assertIsNone(trace["first_audible_ms"])
                read = json.loads(session.respond("/timings",lambda _:None)["text"])
                self.assertEqual(read["pipeline"],trace)
                session.respond("What is my name?",lambda _:None)
                self.assertEqual(session.pipeline_timings["input"],"typed")
                self.assertNotIn("asr_passes_ms",session.pipeline_timings)
                self.assertNotIn("backend_review_to_confirmation_submit_ms",session.pipeline_timings)
            finally:
                session.close()

    def test_request_and_validation_timing_preserves_raw_response(self):
        model=LocalModel(DEFAULT_MODEL)
        raw=json.dumps({"message":{"content":"A real-shaped response."},"done_reason":"stop",
                        "load_duration":100,"prompt_eval_duration":200,"eval_duration":300}).encode()
        with patch.object(model,"_read_chat",return_value=raw):
            self.assertEqual(model.answer("Explain a bicycle.",{"language":"en"}),"A real-shaped response.")
        self.assertEqual(model.answer_calls,1)
        for key in ("request_build_ms","request_to_response_complete_ms","response_validation_ms"):
            self.assertGreaterEqual(model.last_metrics[key],0)
        self.assertNotIn("http_last_visible_text_seconds",model.last_metrics)
        self.assertEqual(model.last_metrics["prompt_eval_duration"],200)
