"""1D.2: assert response language and evidence independently (synthetic)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from mia_cognition import CognitiveMind


class ResponseLanguage1D2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "owner.sqlite3"
        self.model = Mock()
        self.model.answer.return_value = "Synthetic neural output"
        self.mind = CognitiveMind(self.path, self.model)
        self.addCleanup(lambda: self.mind.close())
        for fact in ("My name is Arden Vale", "My birthday is July 19",
                     "Mi hermana se llama Leda", "My favorite color is green"):
            self.mind.respond("/remember " + fact)

    def check(self, q, prefix, value=None, excluded=(), prior="/en"):
        self.mind.respond(prior)
        count = self.model.answer.call_count
        answer = self.mind.respond(q)
        self.assertTrue(answer.startswith(prefix), (q, answer))
        if value is not None:
            self.assertIn(value, answer)
        for wrong in excluded:
            self.assertNotIn(wrong, answer)
        self.assertEqual(self.model.answer.call_count, count)
        return answer

    def test_identity_language_is_not_previous_turn_or_punctuation(self):
        for q in ("¿Podrías recordarme mi cumpleaños?",
                  "Podrias repetirme mi fecha de nacimiento",
                  "Hi Mia, podrías decirme de nuevo cuando nací"):
            self.check(q, "Tu cumpleaños guardado es ", "July 19")
        self.check("Hola Mia, could you tell me again my birthday?",
                   "Your saved birthday is ", "July 19", prior="/es")
        self.check("Podrías repetirme cómo me llamo",
                   "Me dijiste que tu nombre es ", "Arden Vale")
        self.check("What name do you have for me?", "You told me your name is ",
                   "Arden Vale", prior="/es")
        self.check("Cual es mi nombre y when is my birthday?",
                   "Me dijiste que tu nombre es ", "Tu cumpleaños guardado es July 19")

    def test_relationship_and_preferences_language_and_ambiguity(self):
        self.check("Como se llama mi hermana", "Me dijiste: ", "Leda")
        self.check("What's my sister's name?", "You told me: ", "Leda", prior="/es")
        self.check("Recuerdame mi color favorito", "La preferencia guardada es: ", "verde")
        self.check("Which color do I prefer?", "The saved preference is: ", "green", prior="/es")
        self.check("What is my favorite color? Responde en español.",
                   "La preferencia guardada es: ", "verde")
        self.check("Cual es mi color favorito? Answer in English.",
                   "The saved preference is: ", "green")
        self.check("Cual es su comida favorita", "¿De quién hablas?")
        self.check("Cual es mi comida favorita", "No conozco esa preferencia")
        self.mind.respond("/remember Mi hermana se llama Dalia")
        self.check("Recuerdas como se llama mi hermana",
                   "Tengo información contradictoria", excluded=("Leda", "Dalia"))
        self.mind.respond("/remember My birthday is April 3")
        self.check("Podrias recordarme mi cumpleanos", "Hay fechas guardadas contradictorias",
                   excluded=("July 19", "April 3"))

    def test_correction_restart_and_guest(self):
        self.mind.respond("Correct this saved fact: My favorite color is blue.")
        self.check("Que color me gusta mas", "La preferencia guardada es: ", "azul",
                   excluded=("verde",))
        self.mind.close()
        self.mind = CognitiveMind(self.path, self.model)
        self.check("Podrias recordarme mi nombre", "Me dijiste que tu nombre es ", "Arden Vale")
        self.check("Que color me gusta mas", "La preferencia guardada es: ", "azul")
        guest = CognitiveMind(Path(self.tmp.name) / "guest.sqlite3", self.model, profile_id="guest")
        try:
            guest.respond("/en")
            guest.respond("/remember My name is Orin Lake")
            a = guest.respond("Podrias recordarme mi cumpleaños")
            self.assertTrue(a.startswith("No tengo tu cumpleaños guardado"), a)
            self.assertNotIn("July 19", a)
            a = guest.respond("Podrias repetirme mi nombre")
            self.assertTrue(a.startswith("Me dijiste que tu nombre es "), a)
            self.assertIn("Orin Lake", a)
            self.assertNotIn("Arden Vale", a)
        finally:
            guest.close()
        self.model.answer.assert_not_called()

    def test_forced_session_ignores_unrelated_color_preference(self):
        # Retrieval matches the word color in a saved preference. This is not
        # a competing statement about the explicitly named session object.
        self.mind.remember_turn("The lantern in the attic is amber.", "The lantern is red.")
        a = self.mind.respond("/chat What color was the lantern I mentioned earlier?")
        self.assertEqual(a, "Synthetic neural output")
        evidence = self.model.answer.call_args.args[1]["reasoning_evidence"]
        self.assertEqual(evidence["values"], ["amber"])
        self.mind.clear_context()
        self.mind.respond("/en")
        self.mind.remember_turn("El farol es amarillo.", "El farol es negro.")
        a = self.mind.respond("/chat De que color era el farol que te describi antes")
        self.assertEqual(a, "Synthetic neural output")
        self.assertEqual(self.mind.language, "es")
        evidence = self.model.answer.call_args.args[1]["reasoning_evidence"]
        self.assertEqual(evidence["values"], ["amarillo"])
        self.assertEqual(evidence["language"], "es")
        self.assertEqual(self.model.answer.call_count, 2)

    def test_forced_session_preserves_competing_named_evidence(self):
        self.mind.respond("/remember The lantern color is blue.")
        self.mind.remember_turn("The lantern in the attic is amber.", "The lantern is red.")
        self.mind.respond("/chat What color was the lantern I mentioned earlier?")
        context = self.model.answer.call_args.args[1]
        self.assertTrue(any("lantern" in row["text"].lower() for row in context["relevant_memories"]))
        evidence = context["reasoning_evidence"]
        self.assertEqual(evidence["intent"], "said")
        self.assertEqual(evidence["values"], ["amber"])
        self.assertEqual(evidence["source"], "operator_statement_in_current_session")
        self.assertNotIn("persistent_testimony", evidence)
        self.model.answer.assert_called_once()

    def test_unknown_topic_and_forced_neural(self):
        self.check("Que recuerdas de zeppelin", "No tengo un recuerdo correspondiente")
        self.check("What do you remember about zeppelin?", "I don't have a matching memory", prior="/es")
        self.mind.respond("/en")
        self.assertEqual(self.mind.respond("/chat Podrias recordarme mi cumpleaños"),
                         "Synthetic neural output")
        self.model.answer.assert_called_once()
        self.assertEqual(self.mind.language, "es")


if __name__ == "__main__":
    unittest.main()
