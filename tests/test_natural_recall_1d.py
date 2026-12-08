"""1D direct natural recall; synthetic data only. No network or real model."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from mia_cognition import CognitiveMind, relationship_query, relationship_statement, identity_clauses, session_color_statement


class NaturalRecall1DTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"owner.sqlite3"
        self.model=Mock()
        self.model.answer.return_value="Synthetic neural fallback"
        self.mind=CognitiveMind(self.path,self.model)
        self.addCleanup(lambda:self.mind.close())

    def test_compound_identity_natural_paraphrase_and_restart(self):
        self.mind.respond("Remember that my name is Elara Finch and my birthday is March 17.")
        self.assertIn("Elara Finch",self.mind.respond("Hi Mia, who am I?"))
        self.assertIn("Elara Finch",self.mind.respond("Can you repeat back to me what my name is?"))
        self.assertIn("March 17",self.mind.respond("Could you remind me of my birthday?"))
        self.assertIn("Elara Finch",self.mind.respond("¿Podrías recordarme mi nombre?"))
        self.mind.close()
        self.mind=CognitiveMind(self.path,self.model)
        self.assertIn("March 17",self.mind.respond("¿Puedes recordarme cuándo nací?"))
        self.assertIn("retrieval_ms",self.mind.context_stats)
        self.model.answer.assert_not_called()

    def test_compound_correction_preserves_other_fact(self):
        self.mind.respond("/remember My name is Elara Finch and my birthday is March 17.")
        before=self.mind.state()["memory_count"]
        reply=self.mind.respond("Correct this saved fact: My name is Elara North.")
        self.assertIn("combined memory",reply)
        self.assertEqual(self.mind.state()["memory_count"],before)
        self.mind.respond("/revise 1 My name is Elara North and my birthday is March 17.")
        self.assertIn("Elara North",self.mind.respond("What is my name?"))
        self.assertIn("March 17",self.mind.respond("When is my birthday?"))
        self.model.answer.assert_not_called()

    def test_relationship_recall_conflict_correction_and_isolation(self):
        self.mind.respond("/remember My dog is named Bramble.")
        self.mind.respond("/remember Mi hija se llama Liora.")
        self.assertIn("Bramble",self.mind.respond("What's my dog's name?"))
        self.assertIn("Liora",self.mind.respond("¿Cómo se llama mi hija?"))
        self.mind.respond("/remember My dog is called Tansy.")
        self.assertIn("conflicting",self.mind.respond("What is the name of my dog?"))
        self.mind.respond("/forget 3")
        self.mind.respond("/revise 1 My dog's name is Sorrel.")
        self.assertIn("Sorrel",self.mind.respond("Can you recall my dog's name?"))
        self.assertNotIn("Bramble",self.mind.respond("What is my dog's name?"))
        other=CognitiveMind(Path(self.temp.name)/"other.sqlite3",self.model,profile_id="guest")
        try:
            other.respond("/remember My dog is named Cedar.")
            answer=other.respond("What is my dog's name?")
            self.assertIn("Cedar",answer)
            self.assertNotIn("Sorrel",answer)
        finally:
            other.close()
        self.model.answer.assert_not_called()

    def test_session_user_attribution_and_reset(self):
        self.mind.remember_turn("The lantern in the fictional workshop is copper-colored.","The lantern is blue.")
        self.assertIn("copper",self.mind.respond("What color was the lantern I described earlier?"))
        self.model.answer.assert_not_called()
        self.mind.clear_context()
        self.assertEqual(self.mind.respond("What color was the lantern I described earlier?"),"Synthetic neural fallback")
        self.model.answer.assert_called_once()

    def test_forced_chat_not_intercepted(self):
        self.mind.respond("/remember My cat is named Pippin.")
        self.assertEqual(self.mind.respond("/chat What is the name of my cat?"),"Synthetic neural fallback")
        self.model.answer.assert_called_once()

    def test_no_unsafe_identity_or_relation_inference(self):
        for text in ("Don't tell me my name","Translate 'what is my name?'",
                     "What is my friend's name and the time?","If I asked, what is my dog's name?",
                     "What is her dog's name?","What is my dog's name? Explain arithmetic."):
            self.assertIsNone(relationship_query(text))
            self.assertIsNone(self.mind._identity_recall(text))
        for text in ("My dog is named not Bramble","My cat is named Fox and maybe Cedar",
                     "My cat is named X. My son is named Y.","If my dog is named Bramble"):
            self.assertIsNone(relationship_statement(text))
        self.assertFalse(identity_clauses("My name is Elara and maybe Finch"))
        self.assertFalse(identity_clauses("If my name is Elara"))
        self.assertEqual(identity_clauses("My full name is Alex J. O'Neil.")[0].value,"Alex J. O'Neil")
        self.assertIsNone(session_color_statement("The lantern is not red.","lantern"))

    def test_persona_reads_actual_character_and_capability(self):
        result=self.mind.respond("Describe your fictional character and what you can actually observe, in two sentences.")
        for part in ("fictional","35","Venezuelan","fitness","local clock"):
            self.assertIn(part,result)
        self.assertNotIn("available device information",result)
        self.model.answer.assert_not_called()


if __name__=="__main__":
    unittest.main()
