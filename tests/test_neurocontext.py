import json
import tempfile
import unittest
from pathlib import Path
from mia_context import terms, rank_records, fit_context, CONTEXT_BYTES, SESSION_LIMIT, model_memories
from mia_cognition import CognitiveMind

class CaptureModel:
    def answer(self, message, context):
        self.context = context
        return "Synthetic unverified answer"

class NeurocontextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "mind.sqlite3"
        self.model = CaptureModel()
        self.mind = CognitiveMind(self.path, self.model)

    def tearDown(self):
        self.mind.close()
        self.tmp.cleanup()

    def test_cross_language_memory_retrieval(self):
        self.mind.respond("/remember My favorite color is blue")
        self.mind.respond("/remember My dog is named Nova")
        self.mind.respond("/chat ¿Cuál es mi color favorito?")
        memories = self.model.context["relevant_memories"]
        self.assertIn("blue", memories[0]["text"])
        self.assertEqual(len(memories), 1)

    def test_cross_language_knowledge_retrieval(self):
        self.mind.respond("/learn garden = contains a silver fountain")
        self.mind.respond("/chat Describe el jardín")
        self.assertEqual(self.model.context["knowledge"][0]["fact"], "contains a silver fountain")

    def test_model_evidence_excludes_wrong_subject_and_unrelated_preferences(self):
        self.mind.respond("Remember that my favorite color is orange.")
        self.mind.respond("Remember that my favorite beverage is hibiscus tea.")
        self.mind.respond("Remember that your favorite beverage is espresso.")
        self.mind.respond("/chat Which drink do I like most?")
        self.assertEqual(model_memories(self.model.context["relevant_memories"]),
                         [{"id":2,"text":"The operator's saved favorite drink: hibiscus tea","subject":"operator","source_speaker":"operator"}])
        self.mind.respond("/chat ¿Cuál es tu bebida favorita?")
        self.assertEqual(model_memories(self.model.context["relevant_memories"]),
                         [{"id":3,"text":"MIA (the assistant)'s saved favorite drink: espresso","subject":"mia","source_speaker":"operator"}])
        self.mind.respond("Forget that my favorite beverage is hibiscus tea.")
        self.mind.respond("/chat Do you know my favorite beverage? If it is unknown, say you don't know.")
        self.assertEqual(self.model.context["relevant_memories"], [])

    def test_common_words_do_not_retrieve_unrelated_facts(self):
        self.mind.respond("/remember I have a cat")
        self.mind.respond("/chat What can you tell me about the moon?")
        self.assertEqual(self.model.context["relevant_memories"], [])

    def test_old_session_detail_retrieved_without_old_assistant_guess(self):
        self.mind.respond("/chat Project Aurora uses a copper compass")
        for i in range(6):
            self.mind.respond("/chat Unrelated filler " + str(i))
        self.mind.respond("/chat What about Aurora?")
        older = self.model.context["recalled_session_turns"]
        self.assertEqual(older, [{"user":"Project Aurora uses a copper compass"}])
        self.assertEqual(len(self.model.context["recent_session_turns"]), 3)
        self.assertNotIn(b"copper compass", self.path.read_bytes())

    def test_session_limit_and_reset(self):
        for i in range(SESSION_LIMIT + 3):
            self.mind.respond("/chat unique item " + str(i))
        self.assertEqual(self.mind.state()["session_turn_count"], SESSION_LIMIT)
        self.mind.respond("/newchat")
        self.assertEqual(self.mind.state()["session_turn_count"], 0)
        self.assertEqual(self.mind.state()["context_stats"], {})

    def test_correction_keeps_id_and_clears_old_context(self):
        self.mind.respond("/remember My favorite color is blue")
        self.mind.respond("/chat What is my favorite color?")
        self.mind.respond("/revise 1 My favorite color is green")
        self.assertEqual(self.mind.state()["session_turn_count"], 0)
        self.mind.respond("/chat ¿Cuál es mi color favorito?")
        self.assertEqual(self.model.context["relevant_memories"], [{"id":1,"text":"My favorite color is green"}])
        self.assertEqual(self.mind.state()["memory_count"], 1)

    def test_verified_result_available_for_followup(self):
        self.mind.respond("What is 7 * 6?")
        self.mind.respond("/chat Explain the previous calculation")
        self.assertIn("42", self.model.context["recent_session_turns"][0]["mia"])

    def test_context_payload_budget(self):
        self.mind.respond("/remember color " + "ñ" * 900)
        for i in range(10):
            self.mind.respond("/chat color " + "á" * 950)
        self.assertLessEqual(len(json.dumps(self.model.context, ensure_ascii=False).encode("utf-8")), CONTEXT_BYTES)
        self.assertIn("bytes", self.mind.state()["context_stats"])
        self.assertIn("identity", self.model.context)

    def test_retrieval_prefers_topic_matches(self):
        records = [{"label":"garden","fact":"blue"},
                   {"label":"blue","fact":"garden"}]
        self.assertEqual(rank_records("jardín", records, "label", "fact")[0]["label"], "garden")
        self.assertEqual(terms("¿Qué color favorito?"), terms("What favorite colour?"))

    def test_diagnostics_do_not_include_private_content(self):
        self.mind.respond("/remember private-copper-token")
        self.mind.respond("/chat private-copper-token")
        self.assertNotIn("private-copper-token", self.mind.respond("/context"))
