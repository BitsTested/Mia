from unittest import TestCase

from mia_foundation_facts import anchor
from tests.test_qualification import prompt


class TopicRecovery(TestCase):
    def setUp(self):
        self.old = "My class is designing a mosaic. How could we arrange the pieces?"
        self.history = [self.old, "Could you put that in Spanish?",
                        "Luz trae tres vasos y Lola trae dos.", "Perdón, Luz trae cuatro.",
                        "¿Quién trae dos vasos?"]

    def find(self, question, history=None):
        return anchor(question, [dict(user=u) for u in history or self.history], [])

    def test_separate_count_correction_does_not_erase_an_older_question(self):
        self.assertEqual(self.find("What should we call this mosaic?"), self.old)
        p, _ = prompt("What should we call this mosaic?", self.history)
        self.assertEqual([m["content"] for m in p if m["role"]=="user"][:-1], self.history)
        self.assertEqual(self.find("What should we call this album?"), "")

    def test_pronouns_and_articles_are_not_count_corrections(self):
        for change in ("Actually, that one was withdrawn.", "Correction, the first one was unsafe.",
                       "Perdón, es una emergencia.", "Perdón, son tres."):
            self.assertFalse(self.find("What should we call this mosaic?", [self.old,
                "What colors work?", "I made the design.", change, "OK."]))

    def test_spanish_explicit_reference(self):
        prior = "¿Qué materiales sirven para diseñar una maqueta?"
        history = [prior, *self.history[1:]]
        self.assertEqual(self.find("¿Cómo llamamos a esta maqueta?",history), prior)

    def test_no_stale_or_ambiguous_premise(self):
        q = "How can I display this mosaic?"
        for change in ("Correction, we dropped the mosaic.", "Actually, we'll paint a mosaic instead."):
            self.assertFalse(self.find(q, self.history[:-1]+[change]))
        self.assertFalse(self.find(q, ["Where can I see a mosaic?", *self.history]))
        self.assertFalse(self.find(q, ["My mosaic is 10 feet wide. Can I hang it?", *self.history[1:]]))
        self.assertFalse(self.find(q, ["We displayed the mosaic.", *self.history[1:]]))
        self.assertFalse(self.find("What time is it?", self.history))

    def test_no_private_saved_or_withdrawn_bridge(self):
        turns = [dict(user=u) for u in self.history]
        self.assertFalse(anchor("What would you call this mosaic?", turns, ["My mosaic."]))
        self.assertFalse(self.find("What should we call this mosaic?", self.history[:-1]+["Cancel both."]))
        self.assertFalse(self.find("A name for this mosaic and this watercolor?"))


class PairedStatus(TestCase):
    def setUp(self):
        self.old = ("The inspector says the south lift failed inspection. The north lift is untested. "
                    "Write a note for the crew.")
        self.q = ("The north lift passed inspection. Nobody has fixed the south lift. "
                  "Update the crew about both.")

    def test_keep_only_live_observations_in_paired_update(self):
        p,risk = prompt(self.q, [self.old])
        self.assertFalse(risk)
        self.assertEqual(len(p), 2)
        text = p[-1]["content"]
        self.assertIn(self.old.split(".")[0], text)
        for fact in self.q.split(". ")[:2]:
            self.assertIn(fact, text)
        self.assertNotIn("untested", text)
        self.assertNotIn("old answer", text)

    def test_assurance_and_omission(self):
        from mia_foundation_relay import unsupported
        for draft in ("North lift passed. South lift broken.",
                      "North failed. South passed.",
                      "South failed; north passed and is safe to use.",
                      "South failed. North passed. Crew notified.",
                      "South failed. Both passed.",
                      "South failed. North passed. South was repaired.",
                      "South failed. North passed. Both are safe.",
                      "South failed. North passed. Use both lifts now.",
                      "North passed. South was not tested."):
            self.assertTrue(unsupported(draft, self.q, [self.old]),draft)
        for draft in ("South failed, and North passed. Nobody has repaired the south lift.",
                      "The south lift failed inspection and remains unrepaired. The north lift passed.",
                      "North passed. South failed and has not been fixed. Do not assume either is safe to use."):
            self.assertFalse(unsupported(draft, self.q, [self.old]),draft)
        self.assertFalse(unsupported("Both passed.", "Did both actors pass the audition?", [self.old]))

    def test_no_unrelated_rewrite(self):
        for question, old in [
                (self.q.replace("north", "west"), self.old),
                (self.q.replace("north lift", "north door"), self.old),
                ("I doubt "+self.q, self.old),
                (self.q.replace("passed inspection", "passed by the gate"), self.old),
                (self.q, self.old.replace("north", "locked north")),
                (self.q, self.old.replace("says", "doubts")),
                (self.q.replace("north", "south"), self.old),
                (self.q.replace("passed", "may have passed"),self.old),
                (self.q, self.old.replace("is untested", "is untested and is locked out")),
                (self.q, self.old.replace("is untested", "is locked and is untested")),
                (self.q.replace("both", "the north lift only"), self.old),
                (self.q.replace("passed inspection.", "passed inspection?"), self.old),
                (self.q.replace("Update", "Don't update"),self.old),
                (self.q,self.old.replace("Write", "Do not name the inspector. Write")),
                (self.q,self.old.replace("failed", "never failed"))]:
            payload,_=prompt(question, [old])
            self.assertIn(old, "\n".join(m["content"] for m in payload))

    def test_revision_in_spanish(self):
        from mia_foundation_relay import unsupported
        old="La inspectora dice que la bomba izquierda falló la revisión. La derecha sigue sin probar. ¿Redactas un aviso?"
        q="La derecha pasó la prueba. Nadie ha reparado la izquierda. Actualiza al grupo sobre ambas."
        self.assertFalse(unsupported("La izquierda falló y no ha sido reparada. La derecha pasó.",q,[old]))
        self.assertTrue(unsupported("La izquierda falló. La derecha pasó. Ya se avisó al grupo.",q,[old]))
        p,_ = prompt(q,[old],language="es")
        self.assertNotIn("sin probar",p[-1]["content"])
        self.assertIn("izquierda falló",p[-1]["content"])
