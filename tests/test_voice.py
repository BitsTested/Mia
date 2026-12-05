import json
import sqlite3
import sys
from unittest.mock import Mock, patch
import mia_voice
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from mia_voice import (SpeechCorrections, Transcript, select_transcript,
                       summarize_segments, VoiceSession, LocalSpeech)
from mia_cognition import CognitiveMind

class FakeSpeech:
    def __init__(self, result):
        self.result = result
        self.recordings = []
        self.device = None
    def record(self, seconds):
        self.recordings.append(seconds)
        return "synthetic audio"
    def transcribe(self, audio, language):
        self.requested_language = language
        return self.result
    def microphones(self):
        return [(1, "Test microphone")]

class FullSpeechTests(unittest.TestCase):
    def test_whisper_comparison_loads_the_named_cached_model(self):
        loader = Mock()
        with patch.dict(sys.modules, {"faster_whisper": NS(WhisperModel=loader)}):
            self.assertIs(LocalSpeech().load(), loader.return_value)
            self.assertIs(LocalSpeech("small").load(), loader.return_value)
            self.assertEqual([load.args for load in loader.call_args_list], [("base",), ("small",)])
            self.assertTrue(all(load.kwargs["local_files_only"] for load in loader.call_args_list))
            self.assertEqual([load.kwargs["download_root"] for load in loader.call_args_list],
                             [str(mia_voice.MODEL_CACHE)] * 2)
            with self.assertRaises(ValueError):
                LocalSpeech("base.en")

    def test_whisper_never_presupplies_unspoken_brand_names(self):
        speech = LocalSpeech()
        speech.model = Mock()
        speech.model.transcribe.return_value = ([], NS(language="en",language_probability=.92))
        speech.transcribe(object(),"auto")
        options = speech.model.transcribe.call_args.kwargs
        self.assertNotIn("hotwords",options)
        self.assertIsNone(options["language"])
        self.assertTrue(options["multilingual"])
        speech.transcribe(object(),"es")
        options = speech.model.transcribe.call_args.kwargs
        self.assertEqual(options["language"],"es")
        self.assertFalse(options["multilingual"])

    def test_auto_retry_preserves_first_pass_and_rejects_sensitive_changes(self):
        def decode_result(text, uncertain, language="es"):
            words = [NS(word=w, probability=.35 if w in uncertain else .95)
                     for w in text.split()]
            return ([NS(text=text, words=words)], NS(language=language, language_probability=.8))
        for first, retry, expected, selected in (
            (decode_result("Oga buenos liras", {"Oga", "liras"}),
             decode_result("Hola buenos días", set()), "Hola buenos días", True),
            (decode_result("no Oga liras", {"Oga", "liras"}),
             decode_result("Hola buenos días", set()), "no Oga liras", False),
            (decode_result("Epa pana Oga liras", {"Oga", "liras"}),
             decode_result("Hola amigos buenos días", set()), "Epa pana Oga liras", False),
        ):
            speech = LocalSpeech()
            speech.model = Mock()
            speech.model.transcribe.side_effect = [first, retry]
            result = speech.transcribe(object(), "auto")
            self.assertEqual(result.text, expected)
            self.assertEqual(bool(result.original_text), selected)
            self.assertEqual(speech.model.transcribe.call_count, 2)
            self.assertFalse(speech.model.transcribe.call_args.kwargs["multilingual"])

    def test_contextual_sound_alike_correction_is_narrow(self):
        from mia_voice import interface_transcript_suggestion
        self.assertEqual(interface_transcript_suggestion("Your avatar has ammunition when you talk."),
                         "Your avatar has animation when you talk.")
        for original in ("I bought ammunition.", "My avatar displays ammunition for a gun.",
                         "The sprite has 12 rounds of ammunition.", "Your avatar has animation.",
                         "The avatar is loading a box of ammunition into a rifle.",
                         "Pana, that jawn has ammunition.", "I don't have ammunition."):
            self.assertEqual(interface_transcript_suggestion(original),original)

    def test_skip_repair_for_only_protected_or_missing_words(self):
        from mia_voice import repairable_uncertain_words
        self.assertEqual(repairable_uncertain_words("Epa pana, no 12.", ("epa","pana","no","12","missing")), ())
        self.assertEqual(repairable_uncertain_words("Please open ola ma.", ("ola","ma","ola")), ("ola","ma"))

    def test_transcript_repair_keeps_certain_names_negations_and_quantities(self):
        from mia_voice import safe_transcript_suggestion

        self.assertTrue(safe_transcript_suggestion("Please open ola ma.", "Please open Ollama.", ("ola", "ma")))
        for original, candidate, uncertain in (
            ("Call Ana at noon.", "Call Anna at noon.", ("noon",)),
            ("No envíes 12.", "Envía 12.", ("no","envíes")),
            ("Use -5 volts.", "Use 5 volts.", ("-5",)),
            ("Give her doce.", "Give her trece.", ("doce",)),
            ("Don't close the app.", "Close the app.", ("don't",)),
            ("She is ready.", "She is definitely ready.", ("ready",)),
            ("Epa pana.", "Hello friend.", ("Epa", "pana")),
            ("That jawn works.", "That thing works.", ("jawn",)),
            ("Pana, no quiero that jawn.", "Pana, no quiero that thing.", ("jawn",)),
        ):
            with self.subTest(original=original, candidate=candidate):
                self.assertFalse(safe_transcript_suggestion(original,candidate,uncertain))

    def test_long_reply_is_not_truncated(self):
        text = "A complete spoken response. " * 250
        with patch.object(mia_voice.sys,"platform","win32"), patch.object(mia_voice.subprocess,"run",return_value=NS(returncode=0)) as run:
            self.assertTrue(mia_voice.speak_local(text,"en"))
            args=run.call_args.kwargs
            self.assertEqual(json.loads(args["input"])["text"],text)
            self.assertGreaterEqual(args["timeout"],len(text)//5)

class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "mind.sqlite3"
        self.mind = CognitiveMind(self.path)
    def tearDown(self):
        self.mind.close()
        self.tmp.cleanup()

    def test_corrections_persist_and_are_not_automatic(self):
        store = SpeechCorrections(self.mind.db)
        store.teach("rog ally = ROG Ally")
        store.teach("get olama = get Ollama")
        self.mind.close()
        self.mind = CognitiveMind(self.path)
        store = SpeechCorrections(self.mind.db)
        original = "Where do I get olama?"
        suggested = store.suggest(original)
        self.assertEqual(suggested, "Where do I get Ollama?")
        self.assertEqual(select_transcript(original, suggested, ""), original)
        self.assertEqual(select_transcript(original, suggested, "/suggest"), suggested)
        self.assertEqual(select_transcript(original, suggested, "Install Ollama"), "Install Ollama")

    def test_literal_word_boundaries_and_longest_match(self):
        store = SpeechCorrections(self.mind.db)
        store.teach("mia = MIA")
        store.teach("mia project = Project MIA")
        self.assertEqual(store.suggest("mia project, mia, miami"), "Project MIA, MIA, miami")

    def test_reject_commands_and_cancel(self):
        self.assertIsNone(select_transcript("/remember secret", "/remember secret", ""))
        self.assertIsNone(select_transcript("hello", "/forget 1", "/suggest"))
        self.assertIsNone(select_transcript("hello", "hello", "/cancel"))
        self.assertIsNone(select_transcript("hello", "hello", "/remember secret"))
        store = SpeechCorrections(self.mind.db)
        store.teach("hello = /remember secret")
        self.assertEqual(store.entries(), [])

    def test_correction_removal(self):
        store = SpeechCorrections(self.mind.db)
        store.teach("ola ma = Ollama")
        self.assertEqual(store.remove("1"), "Removed.")
        self.assertEqual(store.suggest("ola ma"), "ola ma")

    def test_uncertainty_and_silence_filter(self):
        segments = [
            NS(text="Hola Mia", no_speech_prob=0.1, avg_logprob=-0.2,
               words=[NS(word="Hola", probability=0.95), NS(word="Mia", probability=0.4)]),
            NS(text="hallucinated silence", no_speech_prob=0.95, avg_logprob=-1.5, words=[]),
        ]
        result = summarize_segments(segments, NS(language="es", language_probability=0.62))
        self.assertEqual(result.text, "Hola Mia")
        self.assertEqual(result.uncertain, ("Mia",))
        self.assertEqual(result.language, "es")

    def test_confirmed_bilingual_input_reaches_mind_only_after_review(self):
        speech = FakeSpeech(Transcript("Hola", "es", .99))
        session = VoiceSession(self.mind, speech)
        output = []
        handled, message = session.handle("/listen 4", ask=lambda _: "", show=output.append)
        self.assertTrue(handled)
        self.assertEqual(message, "Hola")
        self.assertEqual(speech.recordings, [4])
        self.assertEqual(self.mind.state()["decisions_recorded"], 0)
        self.assertIn("Hola", self.mind.respond(message))
        self.assertEqual(session.reply_language, "es")

    def test_uncertain_voice_correction_and_discard(self):
        speech = FakeSpeech(Transcript("ola ma", "en", .5, ("ola",)))
        session = VoiceSession(self.mind, speech)
        session.handle("/hearfix ola ma = Ollama", show=lambda _: None)
        messages = []
        self.assertEqual(session.handle("/listen", ask=lambda _: "/cancel", show=messages.append), (True, None))
        self.assertTrue(any("uncertain" in x for x in messages))
        self.assertTrue(any("Possibly misheard" in x for x in messages))
        self.assertTrue(any("Ollama" in x for x in messages))
        self.assertEqual(session.handle("/listen", ask=lambda _: "/suggest", show=lambda _: None), (True, "Ollama"))

    def test_voice_never_records_unless_requested(self):
        speech = FakeSpeech(Transcript("hello", "en", 1))
        session = VoiceSession(self.mind, speech)
        self.assertEqual(session.handle("typed message"), (False, None))
        session.handle("/voice es", show=lambda _: None)
        session.handle("/mic 1", show=lambda _: None)
        session.handle("/speak off", show=lambda _: None)
        self.assertEqual(speech.recordings, [])
        self.assertEqual(speech.device, 1)
        self.assertEqual(session.language, "es")

    def test_invalid_length_and_unsupported_speech(self):
        speech = FakeSpeech(Transcript("bonjour", "fr", .99))
        session = VoiceSession(self.mind, speech)
        self.assertEqual(session.handle("/listen 999", show=lambda _: None), (True, None))
        self.assertEqual(speech.recordings, [])
        self.assertEqual(session.handle("/listen", show=lambda _: None), (True, None))

    def test_raw_audio_and_unconfirmed_transcript_not_persisted(self):
        speech = FakeSpeech(Transcript("private fictional phrase zzz123", "en", .99))
        session = VoiceSession(self.mind, speech)
        session.handle("/listen", ask=lambda _: "/cancel", show=lambda _: None)
        self.assertNotIn(b"zzz123", self.path.read_bytes())
        self.assertEqual(session.corrections.entries(), [])
