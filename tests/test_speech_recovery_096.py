"""0.9.6 automatic ASR, offline fallback and replay regressions."""
from io import BytesIO
import operator
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
import wave

import mia_voice as voice
import mia_speech_rate
import mia_neural_voice as neural
from mia_desktop_session import DesktopSession


class CaptureTests(TestCase):
    def test_one_encoder_result_per_capture_only_for_matching_frames(self):
        calls = []

        class Model:
            __module__ = "faster_whisper.transcribe"
            feature_extractor = SimpleNamespace(nb_max_frames=3000)

            def encode(self, frames):
                calls.append(list(frames))
                return object()

            def detect_language(self, *, features):
                return self.encode(features)

        class Matrix:
            shape = (80, 4)

            def __getitem__(self, key):
                self.trim = key
                return [1, 2, 3, 0][key[1]]

        model = Model()
        fake = SimpleNamespace(__version__="1.2.1", WhisperModel=Model)
        with patch.dict(sys.modules, {"faster_whisper": fake, "numpy": SimpleNamespace(array_equal=operator.eq)}):
            first = voice._capture_decoder(model)
            second = voice._capture_decoder(model)
            fake.__version__ = "future"
            self.assertIsNone(voice._capture_decoder(model))
        encoded = first.detect_language(features=Matrix())
        self.assertIs(first.encode([1, 2, 3]), encoded)
        self.assertIsNot(first.encode([1, 3, 3]), encoded)
        self.assertIsNot(second.encode([1, 2, 3]), encoded)
        self.assertEqual(calls, [[1, 2, 3], [1, 3, 3], [1, 2, 3]])
        self.assertEqual(vars(model), {})

    def test_selected_input_language_returns_one_unedited_beam_draft_for_review(self):
        for language, text in (("en", "Don't call Rosa before 9."), ("es", "No llames a Rosa antes de las 9.")):
            with self.subTest(language=language), TemporaryDirectory() as folder:
                speech = voice.LocalSpeech()
                audio = object()
                speech.record = Mock(return_value=audio)
                speech.model = Mock()
                speech.model.transcribe.return_value = (
                    [SimpleNamespace(text=text)], SimpleNamespace(language=language, language_probability=1.0))
                model = SimpleNamespace(native_rc=True, answer=Mock(), repair_transcript=Mock())
                session = DesktopSession(Path(folder)/"temp.db", model, speech, review_first=True)
                try:
                    session.configure(language, True, None)
                    review = session.listen(Mock())
                    speech.model.transcribe.assert_called_once()
                    request = speech.model.transcribe.call_args
                    self.assertIs(request.args[0], audio)
                    self.assertEqual(request.kwargs["language"], language)
                    self.assertEqual(request.kwargs["temperature"], 0.0)
                    self.assertEqual(request.kwargs["beam_size"], 5)
                    self.assertTrue(request.kwargs["word_timestamps"])
                    self.assertTrue(request.kwargs["vad_filter"])
                    self.assertFalse(review["recognition_retry"])
                    self.assertEqual((review["original"], review["suggestion"]), (text, text))
                    self.assertIsNotNone(session.pending)
                    model.repair_transcript.assert_not_called()
                    model.answer.assert_not_called()
                finally:
                    session.close()

    def test_forced_retry_rejects_runaway_repetition_without_editing_a_real_draft(self):
        repeated = "No, " * 36 + "no."
        phrase = "Come on, " * 74 + "come"
        for text, seconds, reject in (
            (repeated, 2, True), ("Wait! " * 50, 3, True), (phrase, 3, True),
            ("Mira el reloj. " * 16, 2, True), ("We are almost there. " * 12, 3, True),
            (repeated, 10, False), ("No, no, no, yo no dije eso.", 1, False),
            ("Come on, come on!", 1, False), (("No vayas. " * 12).rstrip(), 1, False),
            (("Don't go. " * 18).rstrip(), 3, False), (phrase + " back at nine.", 3, False),
            ("No llames a Juan. " * 10 + "No llames a Ana.", 3, False),
        ):
            with self.subTest(seconds=seconds, text=text), TemporaryDirectory() as folder:
                speech = voice.LocalSpeech()
                speech.model = Mock()
                speech.record = Mock(return_value=SimpleNamespace(size=seconds * 16000))
                decoder = Mock()
                decoder.transcribe.side_effect = [
                    ([], SimpleNamespace(language="fr", language_probability=.5)),
                    ([SimpleNamespace(text=text)], SimpleNamespace(language="en", language_probability=1.0))]
                model = SimpleNamespace(native_rc=True, answer=Mock(), repair_transcript=Mock())
                session = DesktopSession(Path(folder)/"temp.db", model, speech, review_first=True)
                try:
                    session.configure("auto", True, None)
                    with patch("mia_desktop_session._capture_decoder", return_value=decoder):
                        if reject:
                            with self.assertRaisesRegex(ValueError, "Speech was too uncertain"):
                                session.listen(Mock())
                            self.assertIsNone(session.pending)
                        else:
                            review = session.listen(Mock())
                            self.assertEqual((review["original"], review["suggestion"]), (text, text))
                            self.assertIsNotNone(session.pending)
                    self.assertEqual(decoder.transcribe.call_count, 2)
                    model.answer.assert_not_called()
                    model.repair_transcript.assert_not_called()
                finally:
                    session.close()

    def test_auto_failure_one_reviewed_beam_retry_without_temperature_sampling(self):
        speech = voice.LocalSpeech()
        speech.model = Mock()
        speech.record = Mock(return_value=object())
        decoder = Mock()
        decoder.transcribe.side_effect = [
            ([], SimpleNamespace(language="fr", language_probability=.52,
                                 all_language_probs=[("fr", .52), ("es", .24), ("en", .06)])),
            ([SimpleNamespace(text="Llama a Inés el día 12.")], SimpleNamespace(language="es", language_probability=1))]
        with TemporaryDirectory() as folder:
            session = DesktopSession(Path(folder)/"temp.db", object(), speech)
            try:
                with patch("mia_desktop_session._capture_decoder", return_value=decoder):
                    review = session.listen(Mock())
                self.assertEqual(decoder.transcribe.call_count, 2)
                first, retry = [call.kwargs for call in decoder.transcribe.call_args_list]
                self.assertIsNone(first["language"])
                self.assertNotIn("temperature", first)
                self.assertEqual((retry["language"], retry["temperature"], retry["beam_size"]), ("es", 0., 5))
                self.assertTrue(retry["word_timestamps"])
                self.assertTrue(review["recognition_retry"])
                self.assertEqual(review["language_probability"], 0.)
                self.assertEqual(review["original"], "Llama a Inés el día 12.")
                self.assertFalse(session.mind.session_turns)
                self.assertIsNotNone(session.pending)
                self.assertFalse(review["model_suggested"])
                speech.model.transcribe.assert_not_called()
            finally:
                session.close()


def pcm():
    buffer = BytesIO()
    with wave.open(buffer, "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", ""))
        stream.writeframes(b"\x00\x08" * 4800)
    return buffer.getvalue()


class PlaybackTests(TestCase):
    def test_reuse_only_same_adjusted_wave_and_cues_stop_still_works(self):
        audio = pcm()
        prepared = {"key": ("Hi", "Dora", "en"), "audio": audio, "cues": neural.wave_visemes(audio)}
        cache, stop, frames = {}, Event(), []
        with patch("mia_neural_voice.play_audio", return_value=True) as playback, \
                patch("mia_speech_rate.faster_wav", wraps=mia_speech_rate.faster_wav) as adjust:
            def play(rate, item=prepared, on_ready=None):
                self.assertTrue(neural.play_prepared(item, rate=rate, cache=cache, stop=stop,
                                                     emit=frames.append, on_ready=on_ready))
            play(1.5)
            play(1.5)
            adjust.assert_called_once()
            self.assertEqual(frames[0], frames[1])
            self.assertIs(playback.call_args_list[0].args[0], playback.call_args_list[1].args[0])
            play(2)
            self.assertEqual(adjust.call_count, 2)
            self.assertIs(adjust.call_args.args[0], audio)
            play(2, on_ready=stop.set)
            self.assertEqual(playback.call_count, 3)
            stop.clear()
            play(2, dict(prepared, key=("Bye", "Dora", "en")))
            self.assertEqual(adjust.call_count, 3)
            play(1)
            self.assertIs(playback.call_args.args[0], audio)
            self.assertNotIn("adjusted", cache)

    def test_cold_spanish_fallback_verifies_claude_exactly_once(self):
        with TemporaryDirectory() as folder:
            session = DesktopSession(Path(folder)/"temp.db", object(), object())
            try:
                with patch.object(neural.sys, "platform", "win32"), \
                        patch("mia_desktop_session.ready") as extra, \
                        patch.object(session.voice_renderer, "verify_cold", side_effect=[False, True]) as verify, \
                        patch.object(session.voice_renderer, "render", return_value=SimpleNamespace(returncode=0, stdout=pcm())), \
                        patch("mia_neural_voice.play_audio", return_value=True) as play:
                    self.assertTrue(session.say(dict(text="Bien", speak=True, language="es")))
                    self.assertEqual([call.args[0] for call in verify.call_args_list], ["Dora", "Claude"])
                    extra.assert_not_called()
                    play.assert_called_once()
            finally:
                session.close()
