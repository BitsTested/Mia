"""Speech transport, intent and confirmation checks without models or microphones."""
from threading import Event
from types import SimpleNamespace
from unittest import TestCase, mock

from cognitive_lab.engine import Completion
from cognitive_lab.speech import PauseSpeech, SpeechGate, greeting_intent, prepared_parts
from mia_voice import LocalSpeech, Transcript


class IntentTests(TestCase):
    def test_only_complete_checkins(self):
        for phrase in ("Hi, how are you doing?", "I, how are you doing?", "uh... hey there Mia, how are you?",
                       "Hello!", "¿Cómo te va, Mía?", "Hola, ¿cómo estás?", "Um, how have you been?",
                       "¡Buenas noches, Mia!", "How are you feeling today?"):
            with self.subTest(phrase=phrase):
                self.assertTrue(greeting_intent(phrase))
        for phrase in ("I, how are you doing with my report?", "I can't", "How are you calculating that?",
                       "Hey, I have two books.", "Repeat 'Hey Mia'", '“How are you?”', "I", "Hola, ¿qué debo tomar?",
                       "Hi Mia. Don't forget the key.", "¡Hola! Recuérdame el número.", "not hi", "", None):
            with self.subTest(phrase=phrase):
                self.assertFalse(greeting_intent(phrase))

    def test_mistaken_recognition_never_authorizes_repair(self):
        gate = SpeechGate()
        gate.enable(True)
        for text in ("I, how are you doing?", "Don't wait for María at six.", "No cambies mi cita del jueves."):
            ticket = gate.begin()
            draft = gate.review_result(ticket, {"original":text, "language":"es",
                "recognition_retry":True, "suggestion":"Hi", "language_probability":1})
            self.assertEqual(draft.text,text)
            self.assertIsNone(draft.confidence)
            self.assertTrue(draft.uncertain)
            with self.assertRaises(PermissionError):
                gate.confirm(ticket, text)
            confirmed = gate.confirm(ticket,text,approved=True,previous="es")
            self.assertEqual(confirmed.text,text)
            if greeting_intent(text):
                self.assertEqual(confirmed.language,"en")
            with self.assertRaises(PermissionError):
                gate.confirm(ticket,text,approved=True)


class PairedDetectionTests(TestCase):
    def _decode(self, second_lang, score, right, *, language="auto", split=4):
        speech = PauseSpeech()
        speech.model = object()
        def piece(text, lang, prob):
            return [SimpleNamespace(text=text)], SimpleNamespace(language=lang,language_probability=prob)
        def complete(*args, **kwargs):
            speech.last_decode_metrics = {"asr_setup_vad_ms": 1}
            return Transcript("whole","en",.99)
        decoder = object()
        with (mock.patch("cognitive_lab.speech._clause_break",return_value=split),
              mock.patch("cognitive_lab.speech._capture_decoder",return_value=object()),
              mock.patch.object(LocalSpeech, "transcribe",side_effect=complete) as whole,
              mock.patch.object(speech, "_segments",side_effect=[
                  piece("Never enter.", "en", .88), piece(right, second_lang, score)]) as parts):
            out = speech.transcribe("abcdefgh",language, supported_only=True, decoder=decoder)
            return out,whole,parts

    def test_both_languages_survive(self):
        out,whole,parts = self._decode("es",.93,"No entres.")
        self.assertEqual((out.text,out.language,out.mixed,out.language_probability),
                         ("Never enter. No entres.","es",True,.88))
        whole.assert_not_called()
        self.assertEqual([x.args[1] for x in parts.call_args_list],["abcd","efgh"])
        self.assertTrue(all(x.kwargs["deterministic"] for x in parts.call_args_list))

    def test_never_splice_half_a_clause_or_override_language_choice(self):
        for lang,prob,text in [("es",.2,"No."), ("en",.99,"Hi."), ("es",.91,""), ("it",.88,"Ciao.")]:
            out,whole,_ = self._decode(lang,prob,text)
            self.assertEqual(out.text,"whole")
            whole.assert_called_once()
        for args in ({"language":"es"},{"split":None}):
            _,whole,parts = self._decode("es",.9,"No.",**args)
            whole.assert_called_once()
            parts.assert_not_called()


class VerifiedSpeechTests(TestCase):
    text = "Keep the book dry. A cool shelf away from sunlight helps protect the cover."

    def setUp(self):
        self.stop = Event()
        self.renderer = mock.Mock(side_effect=lambda text,lang,**kw: text)
        self.metrics = dict(done_reason="stop",verification_s=.01,audit=dict(arm="E",language="en",mode="ordinary"))

    def prepare(self, result, split=True):
        return prepared_parts(result,self.renderer,cancelled=self.stop.is_set,split=split)

    def test_rejected_unverified_and_incomplete_are_silent(self):
        for result in (Completion(self.text,self.metrics,"unsupported_identity"),
                       Completion(self.text,{}), Completion(self.text,dict(self.metrics,done_reason="length")),
                       Completion(self.text,dict(self.metrics,audit={"arm":"A","language":"en"}))):
            self.assertEqual(list(self.prepare(result)),[])
        self.renderer.assert_not_called()

    def test_interruption_before_during_and_after_first_render(self):
        ok = Completion(self.text,self.metrics)
        self.stop.set()
        self.assertEqual(list(self.prepare(ok)),[])
        self.renderer.assert_not_called()
        self.stop.clear()
        stream = self.prepare(ok)
        self.assertEqual(next(stream),"Keep the book dry.")
        self.stop.set()
        self.assertEqual(list(stream),[])
        self.assertEqual(self.renderer.call_count,1)
        self.stop.clear()
        self.renderer.side_effect = lambda *args,**kw: self.stop.set() or "late PCM"
        self.assertEqual(list(self.prepare(ok)),[])

    def test_split_is_opt_in_and_preserves_words(self):
        done = Completion(self.text,self.metrics)
        self.assertEqual(list(self.prepare(done,False)),[self.text])
        for mode in ("decision", "recall", "follow", "revision"):
            meta = dict(self.metrics, audit=dict(self.metrics["audit"],mode=mode))
            self.assertEqual(list(self.prepare(Completion(self.text,meta))),[self.text])
        self.assertEqual(" ".join(self.prepare(done)),self.text)
        for text in ("Leave it with Dr. Medina until the nurse calls you back.",
                     "The total is 3.14. Keep the units consistent for both measurements.",
                     "Please do not cross. Wait until the barrier has opened.",
                     "No cambies la hora. La reunión sigue en el mismo lugar."):
            self.assertEqual(list(self.prepare(Completion(text,self.metrics))),[text])
