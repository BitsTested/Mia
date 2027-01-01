import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from evaluate_voice_identity import Audition, claude_phonemes, render


class VoiceIdentityTests(unittest.TestCase):
    def test_original_claude_english_uses_the_dora_voice_route(self):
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
        self.assertEqual(claude_phonemes(sample, engine), [list("ɛpa"), list("aɪmɹɛdi")])
        self.assertEqual(spoken, [("Epa,", "es-419"), ("I'm ready.", "en-us")])
        self.assertEqual(config.espeak_voice, "es-419")
        del config.phoneme_id_map["ɹ"]
        with self.assertRaisesRegex(ValueError, "Unmapped Piper phonemes"):
            claude_phonemes(sample, engine)
        self.assertEqual(config.espeak_voice, "es-419")

    def test_claude_preview_synthesizes_only_intended_phoneme_groups(self):
        sample = Audition("sample", "en", (("en", "First. Second."),))
        engine = Mock(config=SimpleNamespace(espeak_voice="es-419", phoneme_id_map={"a": [7], "b": [8]}, sample_rate=22050))
        engine.phonemize.return_value = [[], ["a"], [], ["b"], []]
        engine.phonemes_to_ids.side_effect = [[1, 0, 7, 0, 2], [1, 0, 8, 0, 2]]
        engine.phoneme_ids_to_audio.side_effect = ["first PCM", "second PCM"]
        settings = Mock()
        piper = SimpleNamespace(PiperVoice=Mock(), SynthesisConfig=Mock(return_value=settings))

        def write_wave(chunks, rate):
            self.assertEqual(list(chunks), ["first PCM", "second PCM"])
            self.assertEqual(rate, 22050)
            return b"wave"

        with patch.dict(sys.modules, {"piper": piper}), patch("evaluate_voice_identity.claude_preview_wave", side_effect=write_wave):
            self.assertEqual(render("claude-phoneme-preview", sample, {"Claude": engine}), (b"wave", "a b"))
        engine.phonemize.assert_called_once_with("First. Second.")
        self.assertEqual(engine.phonemes_to_ids.call_args_list, [call(["a"]), call(["b"])])
        self.assertEqual(engine.phoneme_ids_to_audio.call_args_list,
                         [call([1, 0, 7, 0, 2], settings), call([1, 0, 8, 0, 2], settings)])
        engine.synthesize_wav.assert_not_called()
        piper.SynthesisConfig.assert_called_once_with(length_scale=1.08)
        self.assertEqual(engine.config.espeak_voice, "es-419")
        engine.phonemize.return_value = [[], []]
        with patch.dict(sys.modules, {"piper": piper}), self.assertRaisesRegex(ValueError, "No Piper phonemes"):
            render("claude-phoneme-preview", sample, {"Claude": engine})
        self.assertEqual(engine.phoneme_ids_to_audio.call_count, 2)
