"""Native microphone routing. These fixtures test wiring, not recognizer accuracy."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_desktop_session import DesktopSession
from mia_voice import LocalSpeech


class NativeMicrophoneTests(TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "mind.sqlite3"
        self.model = SimpleNamespace(native_rc=True, foundation=True, answer=Mock(), repair_transcript=Mock())
        self.speech = LocalSpeech()
        self.speech.model = Mock()
        self.speech.record = Mock(return_value=object())
        self.session = self.open_session()
        self.addCleanup(lambda: self.session.close())

    def open_session(self):
        return DesktopSession(self.path, self.model, self.speech, review_first=True)

    def draft(self, text, language):
        self.speech.model.transcribe.return_value = (
            [SimpleNamespace(text=text)], SimpleNamespace(language=language, language_probability=.91))
        draft = self.session.listen(Mock())
        self.assertEqual(draft["original"], text)
        self.assertEqual(draft["suggestion"], text)
        self.assertEqual(draft["language"], language)
        self.assertEqual(self.speech.model.transcribe.call_args.kwargs["task"], "transcribe")
        return draft

    def test_detect_each_clip_independently_and_play_confirmed_language(self):
        for code, question, answer in (
            ("es", "¿Por qué brillan las estrellas?", "Emiten luz."),
            ("en", "Why does the sky look blue?", "Air scatters blue light."),
            ("es", "Epa, ¿qué significa pana?", "Es un amigo."),
        ):
            with self.subTest(language=code):
                self.model.answer.reset_mock()
                self.model.answer.return_value = answer
                draft = self.draft(question, code)
                opts = self.speech.model.transcribe.call_args.kwargs
                self.assertIsNone(opts["language"])
                self.assertTrue(opts["multilingual"])
                self.model.answer.assert_not_called()
                self.model.repair_transcript.assert_not_called()
                result = self.session.confirm(draft["suggestion"], Mock())
                self.model.answer.assert_called_once()
                sent, context = self.model.answer.call_args.args
                self.assertEqual((sent, context["language"]), (question, code))
                self.assertEqual(result["language"], code)
                self.assertEqual(self.session.preferences()["language"], "auto")
                with patch("mia_desktop_session.speak_neural", return_value=True) as play:
                    self.assertTrue(self.session.say(result))
                    self.assertEqual(play.call_args.args[:3], (answer, "Dora", code))
                    self.assertTrue(play.call_args.kwargs["regional"])
                timings = self.session.pipeline_timings
                self.assertEqual((timings["asr_mode"], timings["asr_result_language"],
                                  timings["reply_language"]), ("auto", code, code))
                self.assertFalse(timings["asr_retry"])
                self.assertNotIn(question, repr(timings))
        self.assertEqual(self.speech.model.transcribe.call_count, 3)

    def test_edited_text_overrides_wrong_english_draft_without_teaching_or_auto_sending(self):
        for bad in ("Well, there's two numbers.", "Good night.", "Wow."):
            self.draft(bad, "en")
            self.session.discard()
        self.model.answer.assert_not_called()
        self.assertEqual(self.session.mind.session_turns, [])
        self.draft("Good night.", "en")
        corrected = "¿Por qué no vinieron las dos amigas de Carmen?"
        self.model.answer.return_value = "No tengo esa información."
        reply = self.session.confirm(corrected, Mock())
        self.assertEqual(self.model.answer.call_args.args[0], corrected)
        self.assertEqual(reply["language"], "es")
        self.assertEqual(self.session.pipeline_timings["asr_result_language"], "en")
        self.assertEqual(self.session.pipeline_timings["reply_language"], "es")
        self.assertEqual(self.session.corrections.entries(), [])

    def test_explicit_locks_survive_restart_and_auto_can_be_reselected(self):
        for setting, language in (("en", "en"), ("es", "es"), ("auto", "es")):
            self.session.configure(setting, True, None)
            self.session.close()
            self.session = self.open_session()
            self.assertEqual(self.session.preferences()["language"], setting)
            self.draft("No.", language)
            opts = self.speech.model.transcribe.call_args.kwargs
            self.assertEqual(opts["language"], None if setting == "auto" else setting)
            self.assertEqual(opts["multilingual"], setting == "auto")
            self.session.discard()
        self.model.answer.assert_not_called()

    def test_explicit_translation_changes_audio_target_only(self):
        question = "Por favor, traduce al inglés: No llames a Luis."
        self.draft(question, "es")
        self.model.answer.return_value = "Do not call Luis."
        reply = self.session.confirm(question, Mock())
        self.assertEqual(self.model.answer.call_args.args[0], question)
        self.assertEqual(reply["language"], "en")
        self.assertEqual(self.session.mind.language, "es")
        self.assertEqual(self.session.preferences()["language"], "auto")
