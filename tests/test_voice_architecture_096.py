"""No stale drafts or lost speech when the pinned VAD leaves no content."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

import mia_voice as voice
from mia_desktop_session import DesktopSession


class EmptyCaptureTests(TestCase):
    def test_only_the_padding_hop_skips_encoding_and_no_review_is_left_pending(self):
        class Model:
            __module__ = "faster_whisper.transcribe"
            feature_extractor = NS(nb_max_frames=3000)
            encode = Mock(side_effect=AssertionError("empty content reached encoder"))

            def detect_language(self, *, features, **kw):
                return self.encode(features)

            def transcribe(self, *_, **kw):
                return self.detect_language(features=NS(shape=(80, 1)))

        speech = voice.LocalSpeech()
        speech.model = Model()
        speech.record = Mock(return_value=b"silence")
        fake = NS(__version__="1.2.1", WhisperModel=Model)
        with TemporaryDirectory() as folder:
            session = DesktopSession(Path(folder)/"fixture.db", object(), speech)
            try:
                session.pending = (voice.Transcript("old", "en", .8), "old")
                with patch.dict(sys.modules, {"faster_whisper":fake,"numpy":NS()}):
                    with self.assertRaisesRegex(ValueError, "speech"):
                        session.listen(Mock())
                speech.model.encode.assert_not_called()
                self.assertIsNone(session.pending)
                self.assertFalse(session.mind.session_turns)
                with self.assertRaises(ValueError):
                    session.confirm("old", Mock())
            finally:
                session.close()

    def test_empty_clause_preserves_complete_whole_clip_instead_of_partial(self):
        full, left, right = Mock(), Mock(), Mock()
        def decoded(text):
            return [NS(text=text)], NS(language="es", language_probability=.43)
        full.transcribe.return_value = decoded("No, espera.")
        left.transcribe.return_value = decoded("Espera.")
        right.transcribe.side_effect = voice._NoSpeechFrames()
        speech = voice.LocalSpeech()
        speech.model = Mock()
        with patch.object(voice, "_clause_break", return_value=1), \
                patch.object(voice, "_capture_decoder", side_effect=[left, right]):
            review = speech.transcribe(b"ab", supported_only=True, decoder=full)
        self.assertEqual(review.text, "No, espera.")
        self.assertFalse(review.mixed)

    def test_empty_whole_never_masks_two_valid_complete_language_clauses(self):
        full, left, right = Mock(), Mock(), Mock()
        full.transcribe.side_effect = voice._NoSpeechFrames()
        left.transcribe.return_value = [NS(text="Do not leave.")], NS(language="en", language_probability=.9)
        right.transcribe.return_value = [NS(text="Espera.")], NS(language="es", language_probability=.8)
        speech = voice.LocalSpeech()
        speech.model = Mock()
        with patch.object(voice, "_clause_break", return_value=1), \
                patch.object(voice, "_capture_decoder", side_effect=[left, right]):
            review = speech.transcribe(b"ab", supported_only=True, decoder=full)
        self.assertEqual(review.text, "Do not leave. Espera.")
        self.assertTrue(review.mixed)


class DeliveredAudioTests(TestCase):
    def test_vectorized_and_standard_cues_match_at_thresholds_and_short_tail(self):
        import io
        import struct
        import wave
        import mia_neural_voice as neural
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Optional speech libraries unavailable.")
        for channels, rate in ((1, 24000), (1, 22050), (2, 48000)):
            body = io.BytesIO()
            with wave.open(body, "wb") as wav:
                wav.setparams((channels,2,rate,0,"NONE",""))
                for value in (-32768,279,280,-1599,1600,0):
                    wav.writeframes(struct.pack("<h", value) * round(.06*rate)*channels)
                wav.writeframes(struct.pack("<h", 32767)*channels)
            data = body.getvalue()
            with patch.dict(sys.modules, {"numpy":None}):
                fallback = neural.wave_visemes(data)
            self.assertEqual(fallback, [(0,1),(60,0),(120,5),(240,1),(300,0),(360,1)])
            with patch.object(np,"einsum",wraps=np.einsum) as energy:
                self.assertEqual(neural.wave_visemes(data), fallback)
                self.assertEqual(energy.call_count, 7)
                cancel = Mock(side_effect=[False, True])
                self.assertIsNone(neural.wave_visemes(data, cancelled=cancel))
                self.assertEqual(energy.call_count, 8)

    def test_warm_worker_releases_last_audio_before_waiting_for_a_request(self):
        import io
        import weakref
        import mia_neural_voice as neural

        class Audio(bytearray):
            pass

        released = []

        def synthesize(*args, **kwargs):
            audio = Audio(b"local waveform")
            released.append(weakref.ref(audio))
            return audio

        def lines():
            yield b'{"language":"es","text":"Hola."}\n'
            self.assertIsNone(released[0]())

        with patch.object(neural, "synthesize", new=synthesize), \
                patch.object(sys, "addaudithook"), \
                patch.object(sys, "stdin", NS(buffer=lines())), \
                patch.object(sys, "stdout", NS(buffer=io.BytesIO())):
            self.assertEqual(neural.serve_voice("Claude"), 0)

    def test_truncated_last_window_is_never_sent_to_playback(self):
        import io
        import wave
        import mia_neural_voice as neural

        body = io.BytesIO()
        with wave.open(body, "wb") as wav:
            wav.setparams((1,2,16000,0,"NONE",""))
            wav.writeframes(b"\x00\x10" * 1030)
        with self.assertRaisesRegex(ValueError, "Truncated"):
            neural.wave_visemes(body.getvalue()[:-2])
