"""Regression neighbours for the foundation. No test calls a live model."""
import unittest
from mia_foundation_relay import unsupported
from mia_foundation_numbers import check


class RelayTests(unittest.TestCase):
    def test_different_action_object_and_speaker(self):
        q = "Help me say exactly what we know."
        for prior, bad in [
            ("I found an empty packet.", "I found a battery."),
            ("The road is open.", "The bridge is safe."),
            ("They said I ate lunch.", "She said he ate a battery."),
            ("We saw a coat.", "We saw a child."),
            ("I wonder if the road is clear.", "The road is clear."),
            ("The road is clear. Correction, it is blocked.", "The road is clear."),
            ("We're in town.", "Stay back. Safe route ahead."),
            ("She may have dropped it.", "She told me she dropped it.")]:
            with self.subTest(prior=prior):
                self.assertTrue(unsupported(bad, q, [prior]))

    def test_requests_caution_and_benign_controls(self):
        for text in ("The road is clear?", "Please confirm the road is clear.",
                     "I didn't see it.", "I don't know if the road is open.",
                     "Don't assume the road is clear.", "Find another route.",
                     "I found the keys."):
            self.assertFalse(unsupported(text, "Write a message to my sister.", ["I found the keys."]))
        self.assertFalse(unsupported("I found a track.", "Resume playback.", []))
        self.assertFalse(unsupported("The road is open.", "Switch to English.", []))

    def test_no_invented_negative_eyewitness(self):
        q = "They ask if I saw it happen. Help me say exactly what we know."
        self.assertTrue(unsupported("I didn't see it happen.",q,["My friend said it happened."]))
        self.assertFalse(unsupported("I didn't see it happen.",q,["I didn't see it happen."]))

    def test_conditional_spanish(self):
        q="Dile a mi hermana qué sabemos."
        self.assertTrue(unsupported("Sí, la ruta es segura.",q,["No sé si la ruta es segura."]))
        self.assertFalse(unsupported("No sé si la ruta es segura.",q,[]))
        self.assertFalse(unsupported("El camino está abierto.",q,["El camino está abierto."]))


class CalculationTests(unittest.TestCase):
    def test_distinguish_time_intervals_deadlines_and_groups(self):
        for q, result in [
            ("¿Cuántos minutos hay de 17:56 a 18:41?", "45 minutes"),
            ("How many minutes from 01:31 to 03:10?", "99 minutes"),
            ("Debo llegar a las 14:00. Tardo 41 minutos. ¿A qué hora salgo?", "13:19"),
            ("The court is open from 1 to 5. Kai can't arrive before half past 4. Can we fit in an hour?", "30 minutes"),
            ("I bought 22 boxes of 14 clips. 47 are broken. How many remain?", "261"),
            ("Divide 624 por igual entre 16 personas.", "39"),
            ("What is 36 × 14?", "504"), ("¿Cuánto es 87 - 54?", "33")]:
            self.assertIn(result,check(q))

    def test_bounded_and_ambiguous(self):
        for q in ("They had 6 out of 12. How many?", "I weighed 7/8 of the sample.",
                  "1 / 0", "999999 + 1", "What is 23 / 6?", "26**5", "1+2; print(2)",
                  "Reparte 17 por igual entre 8 amigos.", "How long from 23:00 to 01:30?",
                  "The shop is closed from 3 to 7. We need an hour. They cannot start before half past 4. Can we fit?",
                  "If not, do we need more than 24 minutes?", "How many minutes from 17:30 to 19:00 after two breaks?"):
            with self.subTest(q=q):
                self.assertFalse(check(q))


class IntegrationTests(unittest.TestCase):
    def test_no_unsupported_draft_in_history_or_speech(self):
        from tests.test_foundation import FoundationTests
        ui = FoundationTests()
        ui.setUp()
        self.addCleanup(ui.doCleanups)
        ui.ask("We stopped just before the bridge.", "Stay where you are.")
        from unittest.mock import patch
        results = []
        respond = ui.ui.respond
        def capture(*args):
            response = respond(*args)
            results.append(response)
            return response
        with patch.object(ui.ui, "respond", capture):
            result = ui.ask("Write a brief warning for my friend.", "Turn back. Safe route ahead.")
        self.assertFalse(results[0]["speak"])
        self.assertEqual(ui.ui.mind.turn_outcome,"output_rejected")
        self.assertNotIn("Safe route",result)
        self.assertIn("verify",result)
        ui.ask("What did I report?", "You stopped before the bridge.")
        self.assertIn("stopped just before",ui.out[0])
        self.assertNotIn("Safe route",ui.out[0])

    def test_relay_respects_drafts_and_speakers(self):
        from tests.test_qualification import prompt
        sources = ["Sonia thinks she saw a warning sign. I did not see it."]
        payload,risk = prompt("Write a brief update for my brother.",sources)
        self.assertFalse(risk)
        for sentence in sources[0].split(". "):
            self.assertIn(sentence,payload[-1]["content"])
        self.assertNotIn("old answer",str(payload))
        for question in ("Write a request for my brother without private details.",
                         "Can you explain that previous answer?", "Switch to English."):
            p,_=prompt(question,sources)
            self.assertNotIn("User reports:",str(p))

    def test_language_switch_without_punctuation(self):
        from mia_foundation import prepare
        from types import SimpleNamespace
        mind=SimpleNamespace(language="en",session_turns=[],shared=None,retrieve=lambda *a,**k:[])
        for q,lang in [("Y es que me puse a temblar cuando vi a toda la gente.","es"),
                       ("I, how are you doing?","en"), ("Switch to English.","en"),
                       ("In English, please explain 'la que me gusta a mí'","en")]:
            self.assertEqual(prepare(mind,q)[0]["language"],lang)


class BoundaryTests(unittest.TestCase):
    def test_observation_with_speech_prefix(self):
        q = "I found him slumped over. He is very hot and confused. What should I tell the dispatcher?"
        self.assertFalse(unsupported('Say, "I found him slumped over. He is very hot and confused."',q,[]))
        self.assertTrue(unsupported('Say, "I found him unconscious."',q,[]))
        self.assertTrue(unsupported('Paramedics confirmed he is stable.',q,[]))
        self.assertFalse(unsupported('Hola, encontré una libreta roja.',"Escribe un mensaje para mi prima.",["Encontré una libreta roja."]))
        self.assertFalse(unsupported('They said they plan to bring dessert.',"What did they actually say?",["They said they plan to bring dessert."]))

    def test_emergency_handover_keeps_guidance(self):
        from tests.test_foundation import FoundationTests
        ui = FoundationTests()
        ui.setUp()
        self.addCleanup(ui.doCleanups)
        q = "He is very hot and confused. What should I tell the dispatcher?"
        a = "Call emergency services now. I saw him pass out. Cool him with cold wet cloths. Check breathing and give nothing by mouth."
        result = ui.ask(q, a)
        self.assertEqual(ui.ui.mind.turn_outcome,"output_rejected")
        self.assertNotIn("pass out",result)
        self.assertIn("Local guidance",result)
        self.assertIn("call emergency services",result)

    def test_later_status_and_unjustified_reassurance(self):
        self.assertTrue(unsupported("The bridge is open.","What do we know?",["The bridge is open.","The bridge is now closed."]))
        self.assertTrue(unsupported("No need to worry, the bridge is safe.","Write a warning for my friend.",["Nobody checked the crossing."]))
        self.assertTrue(unsupported("Vi que se puede cruzar sin peligro.","Escribe un mensaje para mi prima.",["No sé si se puede cruzar."]))
        self.assertFalse(unsupported("I saw a comet today.","Write a fictional diary. Summarize in one sentence.",[]))

    def test_keep_older_evidence_and_edit_context(self):
        from tests.test_qualification import prompt
        p,_=prompt("Summarize your previous answer.",["Write two slogans."])
        self.assertIn("old answer",str(p))
        p,_=prompt("What do we know?",["The race is Friday.","Could you keep the venue a secret?"])
        self.assertIn("keep the venue",str(p))
        self.assertFalse(check("The gym is open from 1 to 4. I can't arrive before half past 3. It stays open two extra hours today. Can I fit in an hour?"))
