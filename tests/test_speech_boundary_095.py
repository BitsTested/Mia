"""The speech stack is optional in the desktop smoke-test environment."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import mia_voice as v


class AudioBoundary(unittest.TestCase):
    def test_does_not_turn_quiet_or_noisy_leads_into_speech(self):
        for levels in ([0.0] * 60, [0.03] * 40, [0.002] * 50 + [0.08] * 100,
                       [0.0] * 4 + [0.12] * 30 + [0.0] * 20, [0.5] * 5):
            self.assertEqual(v.onset_padding_ms(levels), 0)

    def test_leading_attack_uses_less_than_the_vad_margin(self):
        tail = [0.09] * 50 + [0.0] * 20
        self.assertEqual(v.onset_padding_ms([0.15] + tail), 200)
        self.assertEqual(v.onset_padding_ms([0.01] + tail), 350)
        self.assertEqual(v.onset_padding_ms([0.0, 0.0, 0.1] + tail), 350)
        self.assertEqual(v.onset_padding_ms([0.0, 0.0, 0.0] + tail), 0)

    def test_short_noisy_speech_keeps_its_language_detection_input(self):
        short = [.04] + [.08] * 70 + [.012] * 29
        self.assertEqual(v.onset_padding_ms(short), 0)
        self.assertEqual(v.onset_padding_ms(short + [.012] * 25), 350)

    def test_non_array_input_and_explicit_language_use_one_untouched_decode(self):
        audio = object()
        recognizer = v.LocalSpeech()
        recognizer.model = Mock()
        recognizer.model.transcribe.return_value = ([], SimpleNamespace(language="es", language_probability=.92))
        recognizer.transcribe(audio, "es")
        recognizer.model.transcribe.assert_called_once()
        sent = recognizer.model.transcribe.call_args
        self.assertIs(sent.args[0], audio)
        self.assertEqual(sent.kwargs["language"], "es")
        self.assertNotIn("initial_prompt", sent.kwargs)
        self.assertNotIn("hotwords", sent.kwargs)
