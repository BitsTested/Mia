import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from evaluate_voice_identity import Audition, claude_phonemes, render


class VoiceIdentityTests(unittest.TestCase):
    def test_original_claude_english_uses_the_dora_voice_route(self):
        from unittest.mock import patch
        sample = Audition("english", "en", (("en", "Good morning."),))
        dora = SimpleNamespace(tokenizer=SimpleNamespace(phonemize=Mock(return_value="ɡʊd")))
        engines = {"Dora": dora}
        with patch("evaluate_voice_identity.voice.synthesize", return_value=b"wave") as synthesize:
            result = render("claude-original", sample, engines)
        self.assertEqual(result, (b"wave", "ɡʊd"))
        synthesize.assert_called_once_with(sample.text, "Dora", "en", engines)
        dora.tokenizer.phonemize.assert_called_once_with(sample.text, lang="en-us")

    def test_piper_experimental_segments_preserve_language_and_restore_config(self):
        sample = Audition("mixed", "es", (("es", "Epa,"), ("en", "I'm ready.")))
        config = SimpleNamespace(espeak_voice="es-419", phoneme_id_map=dict.fromkeys("ɛpa aɪmɹɛdi"))
        engine = SimpleNamespace(config=config)
        spoken = []

        def phonemize(text):
            spoken.append((text, config.espeak_voice))
            return [["ɛ", "p", "a"]] if config.espeak_voice == "es-419" else [list("aɪmɹɛdi")]

        engine.phonemize = phonemize
        self.assertEqual(claude_phonemes(sample, engine), "ɛpa aɪmɹɛdi")
        self.assertEqual(spoken, [("Epa,", "es-419"), ("I'm ready.", "en-us")])
        self.assertEqual(config.espeak_voice, "es-419")
        del config.phoneme_id_map["ɹ"]
        with self.assertRaisesRegex(ValueError, "Unmapped Piper phonemes"):
            claude_phonemes(sample, engine)
        self.assertEqual(config.espeak_voice, "es-419")
