"""Offline context probes. No generated reply or accuracy credit."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from mia_cognition import CognitiveMind
from mia_foundation import messages, prepare
from qa.conversation.continuity import adjust


class Continuity(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.mind = CognitiveMind(Path(tmp.name) / "test.db")
        self.addCleanup(self.mind.close)

    def context(self, question):
        base, _ = prepare(self.mind, question)
        original = deepcopy(base)
        result = adjust(self.mind, question, base)
        self.assertEqual(base, original)
        return result

    def test_live_plural_recall_with_distraction_deletion_and_language_change(self):
        fact = "I made a copper bowl and gave it to Tia."
        self.mind.respond("/remember " + fact)
        self.mind.respond("/remember I own a telescope.")
        first = "Who owns the bowls, from what I told you?"
        self.assertEqual(prepare(self.mind, first)[0]["relevant_memories"], [])
        self.assertEqual([x["text"] for x in self.context(first)["relevant_memories"]], [fact])
        self.mind.remember_turn(first, "I made them.")
        q = "¿A quién se los devuelvo?"
        self.assertEqual(self.context(q)["relevant_memories"][0]["text"], fact)
        self.mind.db.execute("DELETE FROM memories")
        self.assertEqual(self.context(q)["relevant_memories"], [])

    def test_ambiguous_matches_do_not_supply_a_winner(self):
        for name in ("Ana", "Paz"):
            self.mind.respond(f"/remember {name} me prestó un cuaderno.")
        self.assertEqual(self.context("¿De quién son los cuadernos que te mencioné?")["relevant_memories"], [])

    def test_access_recall_rejects_unrelated_step(self):
        fact = "Our guest requires step-free access."
        self.mind.respond("/remember " + fact)
        self.mind.respond("/remember I count every step.")
        self.mind.respond("/remember My flight leaves at five.")
        q = "¿Nos sirven las escaleras según lo que te conté?"
        self.assertEqual([r["text"] for r in self.context(q)["relevant_memories"]], [fact])
        q = "Do two flights of stairs work, given what I told you?"
        self.assertEqual([r["text"] for r in self.context(q)["relevant_memories"]], [fact])
        self.assertEqual(self.context("How many stairs are there?")["relevant_memories"], [])

    def test_reciprocal_loans_and_correction_keep_user_wording(self):
        users = ["I lent Ana my camera.", "Ana lent me her guitar."]
        for u in users:
            self.mind.remember_turn(u, "I lent Ana both.")
        q = "¿Qué tiene que devolver cada uno?"
        prompt, _ = messages(q, self.context(q))
        self.assertEqual([x["content"] for x in prompt[1:]], users + [q])
        self.assertIn("camera: user -> Ana", prompt[0]["content"])
        self.assertIn("guitar: Ana -> user", prompt[0]["content"])
        users.append("Correction, I borrowed the guitar from Luis.")
        self.mind.remember_turn(users[-1], "Ana owns it.")
        prompt, _ = messages(q, self.context(q))
        self.assertEqual([x["content"] for x in prompt[1:]], users + [q])
        self.assertNotIn("Ana -> user", prompt[0]["content"])

    def test_no_unrelated_recall_after_subject_change(self):
        self.mind.respond("/remember Pat has a red wallet.")
        self.mind.remember_turn("Whose wallets did I mention earlier?", "Pat.")
        q = "Can you compare both Mars and Venus for a class?"
        self.assertEqual(self.context(q)["relevant_memories"], [])

    def test_no_extra_lookup_or_prompt_change_on_controls(self):
        self.mind.remember_turn("I lent Ana my camera.", "Here is a draft.")
        for q in ("Hi!", "Please translate to English: ¿Quién tiene las llaves?",
                  "New topic. What is the capital of Italy?", "Make that draft shorter."):
            base, _ = prepare(self.mind, q)
            with patch.object(self.mind, "retrieve", side_effect=AssertionError("Private lookup")):
                self.assertEqual(adjust(self.mind, q, base), base)
