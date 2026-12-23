"""Critical speech goes to the listener for review, never to a guessing model."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

import mia_voice as voice
from mia_desktop_session import DesktopSession


def decoded(language, text, probability=.96, scores=(), logprob=-.4):
    words = [NS(word=w, probability=p) for w, p in zip(text.split(), scores)]
    return [NS(text=text, words=words, avg_logprob=logprob)], NS(
        language=language, language_probability=probability)


class ProtectedReview(TestCase):
    def test_negation_quantity_and_name_keep_whole_utterance(self):
        for text, word, replacement in (
            ("Please do not end that.", "end", "send"),
            ("No cambies el libro.", "libro", "título"),
            ("Nothing can enter.", "enter", "leave"),
            ("Nunca cambies la ruta.", "ruta", "fecha"),
            ("Send thirty-five cards.", "cards", "cars"),
            ("Hay veintidós puertas.", "puertas", "ventanas"),
            ("Give Lía a minute.", "Lía", "Mía"),
            ("My name is april.", "april", "abril"),
            ("me llamo sofía", "sofía", "sara"),
        ):
            with self.subTest(text=text):
                self.assertEqual(voice.repairable_uncertain_words(text, (word,)), ())
                self.assertFalse(voice.safe_transcript_suggestion(
                    text, text.replace(word, replacement), (word,)))
        self.assertTrue(voice.safe_transcript_suggestion(
            "Please open ola ma.", "Please open Ollama.", ("ola", "ma")))

    def session(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        speech = voice.LocalSpeech()
        speech.model = Mock()
        speech.record = Mock(return_value=b"ab")
        session = DesktopSession(Path(folder.name)/"fixture.db", Mock(), speech, selective_repair=False)
        self.addCleanup(session.close)
        return session

    def test_low_confidence_forced_output_abstains_and_clears_old_review(self):
        session = self.session()
        session.pending = (voice.Transcript("old", "en", .9), "old")
        decoder = Mock()
        decoder.transcribe.side_effect = [
            decoded("ja", "", .38),
            decoded("en", "Let us go home.", 1., (.04, .13, .18, .73), -1.2)]
        with patch("mia_desktop_session._capture_decoder", return_value=decoder):
            with self.assertRaisesRegex(ValueError, "too uncertain"):
                session.listen(Mock())
        session.model.repair_transcript.assert_not_called()
        self.assertIsNone(session.pending)
        self.assertFalse(session.mind.session_turns)
        with self.assertRaises(ValueError):
            session.confirm("old", Mock())

    def test_reviewable_retry_keeps_uncertain_words_and_bypasses_neural_repair(self):
        session = self.session()
        decoder = Mock()
        decoder.transcribe.side_effect = [
            decoded("pt", "", .48),
            decoded("en", "How do engines work?", 1., (.87, .85, .45, .95))]
        with patch("mia_desktop_session._capture_decoder", return_value=decoder):
            result = session.listen(Mock())
        self.assertEqual(result["suggestion"], "How do engines work?")
        self.assertEqual(result["uncertain"], ["engines"])
        self.assertTrue(result["recognition_retry"])
        self.assertIsNotNone(session.pending)
        session.model.repair_transcript.assert_not_called()

    def test_distinct_language_clauses_reviewed_together_in_capture_order(self):
        session = self.session()
        first, second, full = Mock(), Mock(), Mock()
        def unused():
            raise AssertionError("Whole-clip generation must stay lazy")
            yield
        full.transcribe.return_value = unused(), NS(language="en", language_probability=.35)
        first.transcribe.return_value = decoded("es", "¿Vienes?", .7)
        second.transcribe.return_value = decoded("en", "Let me know.", .9, (.82,.96,.5))
        with patch("mia_desktop_session._capture_decoder", return_value=full), \
                patch("mia_voice._capture_decoder", side_effect=[first, second]), \
                patch("mia_voice._clause_break", return_value=1):
            result = session.listen(Mock())
        self.assertEqual(first.transcribe.call_args.args[0], b"a")
        self.assertEqual(second.transcribe.call_args.args[0], b"b")
        full.transcribe.assert_called_once()
        self.assertEqual(result["original"], "¿Vienes? Let me know.")
        self.assertEqual(result["suggestion"], result["original"])
        self.assertEqual(result["language_probability"], .7)
        session.model.repair_transcript.assert_not_called()
        self.assertFalse(session.mind.session_turns)
        session.discard()
        self.assertIsNone(session.pending)

    def test_same_unknown_or_empty_second_clause_keeps_intact_audio(self):
        for language, text in (("en", "Hello."), ("fr", "Salut."), ("es", "")):
            with self.subTest(language=language, text=text):
                speech = voice.LocalSpeech()
                first, second, full = Mock(), Mock(), Mock()
                speech.model = Mock()
                first.transcribe.return_value = decoded("en", "This alone is incomplete.")
                second.transcribe.return_value = decoded(language, text)
                full.transcribe.return_value = decoded("en", "Complete recording.", .35)
                with patch("mia_voice._capture_decoder", side_effect=[first, second]), \
                        patch("mia_voice._clause_break", return_value=1):
                    transcript = speech.transcribe(b"ab", supported_only=True, decoder=full)
                self.assertEqual(full.transcribe.call_args.args[0], b"ab")
                self.assertEqual(transcript.text, "Complete recording.")
                self.assertFalse(transcript.mixed)

    def test_real_speech_edge_guards_do_not_pad_noise_or_a_natural_lead(self):
        tail = [.075] * 70 + [0.] * 25
        self.assertEqual(voice.onset_padding_ms([.012, .025, .07] + tail), 150)
        self.assertEqual(voice.onset_padding_ms([.035, .038, .04] + tail[40:]), 200)
        self.assertEqual(voice.onset_padding_ms([.035, .038, .04] + tail), 350)
        self.assertEqual(voice.onset_padding_ms([0., 0., 0.] + tail), 0)
        self.assertEqual(voice.onset_padding_ms([.012, .025, .07] + [.035]*100), 0)

    def test_pause_detection_only_accepts_one_clear_short_recording_boundary(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Optional local speech runtime absent.")
        phrase = np.full(11200, .1, dtype=np.float32)
        gap = np.zeros(9600, dtype=np.float32)
        self.assertEqual(voice._clause_break(np.concatenate((phrase, gap, phrase))), 16000)
        for blocks in ((phrase, gap, phrase, gap, phrase), (phrase, gap[:6000], phrase),
                       (gap, phrase, phrase), (phrase, phrase, gap), (phrase, gap, phrase * .001)):
            self.assertIsNone(voice._clause_break(np.concatenate(blocks)))

    def test_plausible_single_language_does_not_probe_a_pause(self):
        speech = voice.LocalSpeech()
        speech.model = Mock()
        full = Mock()
        full.transcribe.return_value = decoded("es", "Buenas tardes. Gracias.", .85)
        with patch("mia_voice._clause_break") as pause, patch("mia_voice._capture_decoder") as extra:
            transcript = speech.transcribe(b"ab", supported_only=True, decoder=full)
        pause.assert_not_called()
        extra.assert_not_called()
        full.transcribe.assert_called_once()
        self.assertEqual(transcript.text, "Buenas tardes. Gracias.")
