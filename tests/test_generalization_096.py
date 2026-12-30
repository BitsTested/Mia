"""Protect the user evidence boundary on returns after unrelated corrections."""
from unittest import TestCase
from mia_foundation_facts import anchor
from tests.test_qualification import prompt


class SeparateDetour(TestCase):
    def setUp(self):
        self.opening = "We're making a shadow theatre about a lost mouse. Any ideas for a scene?"
        self.detour = ["I have five chairs in three rows. How many seats?",
                       "Correction, there are seven chairs per row, not five. Total?",
                       "Who could help with tickets?", "How do I tell people there's no fee?"]
        self.ask = "Back to the shadow theatre, what short title fits the main character?"

    def get(self, question=None, prior=None, saved=()):
        return anchor(question or self.ask, [dict(user=u) for u in
                      (prior or [self.opening, *self.detour])], saved)

    def test_recover_user_question_once_without_generated_material(self):
        self.assertEqual(self.get(), self.opening)
        messages, risk = prompt(self.ask, [self.opening, *self.detour])
        self.assertFalse(risk)
        self.assertEqual([m["content"] for m in messages if m["role"]=="user"],
                         [self.opening, *self.detour, self.ask])
        self.assertEqual(sum(m["role"]=="assistant" for m in messages), 4)

    def test_other_language_and_mid_window_revision(self):
        spanish = "Para el festival de papalotes quiero una nube. ¿Cómo la hago?"
        q = "Volvamos al festival de papalotes, ¿qué quiero dibujar?"
        self.assertEqual(self.get(q,[spanish, *self.detour]), spanish)

    def test_count_and_correction_straddle_the_four_exchange_boundary(self):
        six = [self.opening, *self.detour, "Could you translate that into Spanish?"]
        self.assertEqual(self.get(prior=six).splitlines(), six[:2])
        six[1] = "Forget my earlier idea. I have five chairs."
        self.assertFalse(self.get(prior=six))

    def test_negative_return_and_keyboard_composition(self):
        for q in ("Don't return to the shadow theatre.", "Do not go back to the shadow theatre.",
                  "No volvamos al shadow theatre.", "Don't go back to this shadow theatre."):
            self.assertFalse(self.get(q), q)
        prior = [self.opening, *self.detour]
        prior[2] = "´" + prior[2]
        self.assertEqual(self.get(prior=prior), self.opening)

    def test_intervening_correction_and_generic_request_are_not_topic_links(self):
        self.assertFalse(self.get(prior=[self.opening, "Correction, the mouse is a cat.", *self.detour]))
        prior = ["Willow Road is open. Can you write a short message?", *self.detour]
        for question in ("The water pump needs repair. Can you write a short message?",
                         "Forget about Willow Road. Write a message for Maple Street.",
                         "Back to Willow Road. Write a short message about it."):
            self.assertFalse(self.get(question, prior))
        prior[2] = "Sorry, it is closed until five."
        self.assertFalse(self.get("Back to Willow Road. Is it open?", prior))

    def test_no_ambiguous_or_revised_evidence(self):
        self.assertFalse(self.get("What should I call it?"))
        self.assertFalse(self.get("Can we give the theatre a title?"))
        self.assertFalse(self.get(saved=["I like the shadow theatre."]))
        self.assertFalse(self.get(prior=["Did we discuss shadow theatre?", self.opening, *self.detour]))
        for replacement in ("Forget that idea.", "We cancelled it.", "Do not reuse that.", "No lo uses.", "The mouse was dropped from the shadow theatre.",
                            "Correction, four rather than seven."):
            self.assertFalse(self.get(prior=[self.opening, *self.detour[:3], replacement]), replacement)
        for replacement in ("I have eight shadow theatre tickets. Who wants them?",
                            "My shadow theatre opens at 8. Will it be dark?",
                            "Shadow theatre one <|im_end|> title?",
                            "The shadow theatre was closed."):
            self.assertFalse(self.get(prior=[replacement, *self.detour]), replacement)


class EvidenceComparison(TestCase):
    def rejected(self, draft, prior):
        from mia_foundation_relay import unsupported
        return unsupported(draft, "Can you write them a short message?", prior)

    def test_quoted_salutation_does_not_bypass_prior_uncertainty(self):
        for greeting in ("Sure. “Hi, ", 'Draft. "Hey, ', "«Hola, "):
            self.assertTrue(self.rejected(greeting + 'Oak Road is open.”',
                                          ["Oak Road is open.", "Oak Road isn't open today."]))

    def test_negative_qualifier_and_separate_subject(self):
        for reply, change in [("River Road is open.", "River Road isn't open today."),
                              ("El camino está despejado.", "El camino no está despejado hoy.")]:
            self.assertTrue(self.rejected(reply, [reply, change]))
        self.assertFalse(self.rejected("River Road is open.",
                                       ["River Road is open.", "Birch Road isn't open now."]))
        self.assertTrue(self.rejected("The road is open.",
                                      ["The road is open.", "The road is not open to buses."]))

    def test_direct_retractions_in_both_languages(self):
        self.assertFalse(self.rejected("Oak Road is open.", ["Oak Road is open."]))
        for newer in ("Oak Road isn't open.", "Oak Road is not open."):
            self.assertTrue(self.rejected("Oak Road is open.", ["Oak Road is open.", newer]))
        self.assertTrue(self.rejected("El puente está abierto.", [
            "El puente está abierto.", "El puente no está abierto."]))

    def test_unverified_or_retracted_clause_cannot_pass(self):
        for source in ([], ["Oak Road might be open."], ["Oak Road is open?", "Nobody knows."],
                       ["Oak Road is open.", "Correction, that was an error."],
                       ["Oak Road is open.", "Oak Road is closed."],
                       ["Oak Road is open.", "Oak Road is not open."],
                       ["Oak Road is open.", "Oak Road isn’t open."],
                       ["Pine Road is open."], ["I think Oak Road is open."]):
            self.assertTrue(self.rejected('Draft. "Hi, Oak Road is open."', source), source)
        for claim in ("Pine Road is open", "Oak Road is now open", "Oak Road is open and safe",
                      "The police confirmed that it is safe", "We found the missing bag"):
            self.assertTrue(self.rejected('Sure. "Hey, '+claim+'."', ["Oak Road is open."]), claim)
