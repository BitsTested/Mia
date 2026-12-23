"""No device or model required. All transcripts and timings here are fixtures."""
from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase

from cognitive_lab.speech import SpeechGate, avatar_cue, reply_language, voice_route


class SpeechTests(TestCase):
    def setUp(self):
        self.gate = SpeechGate()

    def test_stale_language_cannot_override_spoken_text(self):
        for text in ("Hi.", "Hey Mia.", "I, how are you doing?", "How soon will it rain?",
                     "Would you define «¿qué tal?»", "What does 'cómo estás' mean?",
                     "Can we discuss Jesus Christ?", "Sí. Responde en inglés."):
            with self.subTest(text=text):
                self.assertEqual(reply_language(text, "es"), "en")
        for text in ("¿Cómo se dice “why are you late”?", "Hola, ¿cómo vas?",
                     "Hablemos de Jesucristo.", "Please respond in Spanish.",
                     "What does it mean? Answer in Spanish."):
            with self.subTest(text=text):
                self.assertEqual(reply_language(text), "es")
        self.assertEqual(reply_language("Mia"), "en")
        self.assertEqual(reply_language("Mia", "es"), "es")

    def test_voice_has_no_authority_over_transcript_or_response_language(self):
        for speed in (1, 1.5, 2):
            for voice, regional, engine in (("Dora", True, "Dora"), ("Claude", True, "Claude"),
                                            ("Windows", False, "Windows"), ("Claude", False, "Dora")):
                result = voice_route("en", voice=voice, regional=regional, speed=speed)
                self.assertEqual(result, dict(language="en", engine=engine, regional=regional, speed=speed))
        self.assertEqual(voice_route("es", voice="Claude")["engine"], "Claude")
        for invalid in (dict(speed=3), dict(voice="unknown"), dict(regional=True)):
            with self.assertRaises(ValueError):
                voice_route("en", **invalid)

    def test_explicit_confirmation_even_on_high_score(self):
        with self.assertRaises(PermissionError):
            self.gate.begin()
        self.gate.enable(True)
        ticket = self.gate.begin()
        with self.assertRaises(RuntimeError):
            self.gate.begin()
        text = "No llames a Laura el 7 de abril."
        draft = self.gate.review(ticket, text, detected="es", confidence=.99)
        self.assertNotIn(text, repr(draft))
        self.assertTrue(draft.sensitive)
        for value in (1, "true", False, None):
            with self.assertRaises(PermissionError):
                self.gate.confirm(ticket, text, approved=value)
        with self.assertRaises(RuntimeError):
            self.gate.review(ticket, "replacement")
        confirmed = self.gate.confirm(ticket, text, approved=True, previous="es")
        self.assertEqual(confirmed.text, text)
        self.assertFalse(confirmed.edited)
        self.assertNotIn(text, repr(confirmed))

    def test_desktop_keeps_original_and_only_operator_may_correct(self):
        self.gate.enable(True)
        ticket = self.gate.begin()
        draft = self.gate.review_result(ticket, {"original": "Bring 14.", "suggestion": "Bring 40.",
                                         "language": "es", "language_probability": 1.})
        self.assertEqual(draft.text, "Bring 14.")
        self.assertIsNone(draft.confidence)
        self.assertTrue(draft.uncertain)
        edited = self.gate.confirm(ticket, "Actually, don't bring 14.", approved=True)
        self.assertEqual(edited.language, "en")
        self.assertTrue(edited.edited)
        self.assertIsNone(edited.confidence)
        self.assertEqual(edited.text, "Actually, don't bring 14.")

    def test_reconnection_revocation_and_late_callbacks(self):
        self.gate.enable(True)
        first = self.gate.begin()
        self.gate.review(first, "correct me", confidence=.32, uncertain=True)
        self.gate.enable(False)
        self.gate.enable(True)
        second = self.gate.begin()
        self.gate.cancel(first)
        with self.assertRaises(PermissionError):
            self.gate.review(first, "late transcript")
        self.gate.review(second, "ayer", detected="mixed")
        with self.assertRaises(PermissionError):
            self.gate.confirm(first, "late confirmation", approved=True)
        self.gate.cancel()
        with self.assertRaises(PermissionError):
            self.gate.confirm(second, "ayer", approved=True)

    def test_bounded_and_invalid_reviews(self):
        self.gate.enable(True)
        for text, kwargs in (("", {}), ("  ", {}), ("...", {}), ("/execute", {}),
                             ("a"*4001, {}), ("\u200f/cancel", {}), ("No", {"detected": "de"}),
                             ("yes", {"confidence": float("nan")})):
            ticket = self.gate.begin()
            with self.assertRaises(ValueError):
                self.gate.review(ticket, text, **kwargs)
            with self.assertRaises(PermissionError):
                self.gate.confirm(ticket, "stale", approved=True)
        ticket = self.gate.begin()
        self.gate.review(ticket, "Who is there?")
        with self.assertRaises(ValueError):
            self.gate.confirm(ticket, "/exit", approved=True)

    def test_only_one_consumer_can_release_each_confirmed_turn(self):
        self.gate.enable(True)
        ticket = self.gate.begin()
        self.gate.review(ticket, "Hello")
        def submit(_):
            try:
                return self.gate.confirm(ticket, "Hello", approved=True).text
            except PermissionError:
                return None
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(list(pool.map(submit, range(32))).count("Hello"), 1)

    def test_playback_not_prediction_drives_avatar(self):
        positions = [[0, 0], [60, 5], [240, 1], [300, 0]]
        queued = avatar_cue("speaking", visemes=positions)
        self.assertEqual(queued["phase"], "preparing")
        for pos, mouth in ((0, 0), (59, 0), (60, 5), (239, 5), (240, 1), (300, 0)):
            self.assertEqual(avatar_cue("speaking", visemes=positions, played_ms=pos)["mouth"], mouth)
        for phase in ("listening", "idle", "failed", "preparing", "thinking", "review"):
            out = avatar_cue(phase, visemes=positions, played_ms=241)
            self.assertEqual(out["mouth"], 0)
            self.assertEqual(out["processing"], phase == "thinking")
            self.assertEqual(out["listen"], phase == "listening")
        self.assertLess(avatar_cue("idle", engagement=.8, elapsed=12)["engagement"], .2)
        self.assertEqual(avatar_cue("failed", engagement=1)["engagement"], 0)
        with self.assertRaises(ValueError):
            avatar_cue("thinking", uncertainty=1.5)
