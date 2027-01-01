"""A pause can nominate two languages for review. It never proves a switch."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

import mia_voice


def decode(text, language, confidence, alternatives=()):
    return [NS(text=text)], NS(language=language, language_probability=confidence,
                               all_language_probs=alternatives)


class BilingualPauseReview(TestCase):
    def test_competing_language_scores_across_one_pause(self):
        speech = mia_voice.LocalSpeech()
        speech.model = Mock()
        whole = Mock()
        whole.transcribe.return_value = decode(
            "One language only.", "en", .73, [("en", .73), ("es", .25)])
        left, right = Mock(), Mock()
        left.transcribe.return_value = decode("No son veinte.", "es", .86)
        right.transcribe.return_value = decode("I said twelve.", "en", .91)
        with patch("mia_voice._clause_break", return_value=1), \
                patch("mia_voice._capture_decoder", side_effect=[left, right]):
            draft = speech.transcribe(b"ab", decoder=whole, supported_only=True)
        self.assertEqual(draft.text, "No son veinte. I said twelve.")
        self.assertTrue(draft.mixed)
        self.assertEqual(draft.language, "en")
        for decoder in (whole, left, right):
            self.assertEqual(decoder.transcribe.call_args.kwargs["task"], "transcribe")
            self.assertIsNone(decoder.transcribe.call_args.kwargs["language"])

    def test_single_language_manual_and_continuous_speech_keep_one_decode(self):
        speech = mia_voice.LocalSpeech()
        speech.model = Mock()
        for mode, scores in (("auto", [("es", .8), ("fr", .19), ("en", .01)]),
                             ("auto", [("es", .8), ("en", .2)]),
                             ("es", [("es", .8), ("en", .2)]),
                             ("en", [("en", .8), ("es", .2)])):
            with self.subTest(mode=mode, scores=scores):
                backend = Mock()
                backend.transcribe.return_value = decode("Hola.", scores[0][0], .8, scores)
                with patch("mia_voice._clause_break", return_value=None) as pause, \
                        patch("mia_voice._capture_decoder") as extra:
                    draft = speech.transcribe(b"ab", mode, decoder=backend, supported_only=True)
                self.assertEqual(draft.text, "Hola.")
                self.assertEqual(pause.called, mode == "auto" and scores[-1] == ("en", .2))
                extra.assert_not_called()
                backend.transcribe.assert_called_once()
                self.assertEqual(backend.transcribe.call_args.kwargs["language"],
                                 None if mode == "auto" else mode)

    def test_detect_dominant_pause_only_inside_bounded_recording(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Optional speech runtime absent.")
        speech = np.full(2 * 16000, .1, dtype=np.float32)
        pause = np.zeros(16000, dtype=np.float32)
        short = pause[:9600]
        quiet = np.zeros(2 * 16000, dtype=np.float32)
        joined = np.concatenate((speech, short, speech, quiet, speech))
        self.assertEqual(mia_voice._clause_break(joined), round(5.6 * 16000))
        # Similar pauses do not reliably identify one language transition.
        self.assertIsNone(mia_voice._clause_break(
            np.concatenate((speech, short, speech, pause, speech))))
        self.assertIsNone(mia_voice._clause_break(np.concatenate((joined, quiet))))
