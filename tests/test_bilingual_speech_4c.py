"""4C focused checks, no new persistent memory or speech dependency in unit CI."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock
from mia_voice import (LocalSpeech, Transcript, decode_quality,
                       safe_transcript_suggestion, repairable_uncertain_words, supported_language_candidate)

class BilingualRecognitionTests(unittest.TestCase):
    def test_acoustic_ranking_excludes_rejected_silence_and_uses_no_expected_words(self):
        speech=NS(text="arbitrary words",words=[NS(probability=.8),NS(probability=.6)],
                  no_speech_prob=.1,avg_logprob=-.3)
        hallucination=NS(text="noise",words=[NS(probability=.99)],no_speech_prob=.99,avg_logprob=-2)
        result=Transcript("arbitrary words","en",.9)
        self.assertAlmostEqual(decode_quality([speech,hallucination],result),.625)
        self.assertEqual(decode_quality([speech],Transcript("","en",.9)),0)
    def test_fixed_language_and_baseline_path_have_no_prompt_injection(self):
        speech=LocalSpeech()
        speech.model=Mock()
        speech.model.transcribe.return_value=([],NS(language="es",language_probability=.9))
        speech.transcribe(object(),"es")
        opts=speech.model.transcribe.call_args.kwargs
        self.assertEqual(opts["language"],"es")
        self.assertFalse(opts["multilingual"])
        self.assertEqual(speech.last_recognition["decodes"],1)
        self.assertNotIn("hotwords",opts)
        self.assertNotIn("initial_prompt",opts)
    def test_uncertain_repair_cannot_change_new_number_and_negation_forms(self):
        for original,changed,uncertain in (
            ("No uses treinta archivos.","No uses cuarenta archivos.",("treinta",)),
            ("Do not send thirty-five.","Do not send forty-five.",("thirty-five",)),
            ("Tampoco cierres la puerta.","Ahora cierres la puerta.",("Tampoco",)),
            ("Usa veintidós litros.","Usa veintitrés litros.",("veintidós",)),
            ("Use half a cup.","Use a cup.",("half",)),
            ("Usa un millón.","Usa un millonario.",("millón",))):
            with self.subTest(original=original):
                self.assertFalse(safe_transcript_suggestion(original,changed,uncertain))
                self.assertEqual(repairable_uncertain_words(original,uncertain),())

    def test_supported_language_recovery_uses_acoustic_evidence_not_chat_language(self):
        self.assertEqual(supported_language_candidate(NS(all_language_probs=[("ja",.35),("es",.28),("en",.13)])),("es",.28))
        self.assertEqual(supported_language_candidate(NS(all_language_probs=[("th",.3),("en",.26),("es",.11)])),("en",.26))
        for scores in ([("ja",.95),("en",.03),("es",.01)],
                       [("th",.3),("en",.2),("es",.19)],
                       [("es",.09),("en",.02)],[]):
            self.assertIsNone(supported_language_candidate(NS(all_language_probs=scores)))
        self.assertFalse(LocalSpeech().experimental_adaptive)
        self.assertTrue(LocalSpeech(experimental_adaptive=True).experimental_adaptive)
