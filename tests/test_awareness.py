import json
import tempfile
import unittest
from pathlib import Path
from mia_cognition import CognitiveMind

class StubModel:
    def answer(self, message, context):
        self.context = context
        return "Unverified generated response"

class FailedModel:
    def answer(self, message, context):
        raise OSError("unavailable")

class AwarenessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "mind.sqlite3"
        self.mind = CognitiveMind(self.path)
    def tearDown(self):
        self.mind.close()
        self.tmp.cleanup()

    def test_awareness_reports_actual_state_and_limits(self):
        self.mind.respond("/remember My favorite color is green")
        self.mind.respond("/learn project = local AI")
        self.mind.respond("/goal practice Spanish")
        data = json.loads(self.mind.respond("/awareness"))
        self.assertEqual(data["model_status"], "not_configured")
        self.assertEqual(data["memory_count"], 1)
        self.assertEqual(data["knowledge_count"], 1)
        self.assertEqual(data["active_goals"], 1)
        self.assertIn("not subjective consciousness", data["awareness_type"])
        self.assertNotIn("favorite color", json.dumps(data))

    def test_verified_and_taught_answer_provenance(self):
        self.mind.respond("What is 7 * 6?")
        self.assertEqual(json.loads(self.mind.respond("/why"))["status"], "verified_rule")
        self.mind.respond("/learn code = green")
        self.mind.respond("/ask code")
        self.assertEqual(json.loads(self.mind.respond("/why"))["status"], "operator_testimony")
        self.mind.respond("/ask unknown")
        self.assertEqual(json.loads(self.mind.respond("/why"))["status"], "unknown")

    def test_model_state_observed_not_assumed(self):
        self.mind.close()
        stub = StubModel()
        self.mind = CognitiveMind(self.path, stub)
        self.assertEqual(self.mind.awareness.model_status, "configured_unchecked")
        self.mind.respond("/remember My favorite color is blue")
        self.mind.respond("/chat What is my favorite color?")
        self.assertEqual(self.mind.awareness.model_status, "responded")
        last = json.loads(self.mind.respond("/why"))
        self.assertEqual(last["status"], "unverified")
        self.assertEqual(last["evidence"]["operator_memories"], 1)
        self.assertIn("source_rules", stub.context["self_model"])

    def test_unavailable_model_reported(self):
        self.mind.close()
        self.mind = CognitiveMind(self.path, FailedModel())
        self.mind.respond("/chat Hello there")
        self.assertEqual(self.mind.awareness.model_status, "last_call_failed")
        self.assertEqual(json.loads(self.mind.respond("/why"))["status"], "unavailable")

    def test_rating_persistence_no_double_count_and_no_transcript(self):
        self.mind.respond("What is 6 * 9?")
        self.mind.respond("/rate correct")
        self.assertIn("already", self.mind.respond("/rate incorrect"))
        self.assertEqual(self.mind.awareness.snapshot()["operator_ratings"], {"correct":1})
        self.mind.close()
        self.mind = CognitiveMind(self.path)
        self.assertEqual(self.mind.awareness.snapshot()["operator_ratings"], {"correct":1})
        self.assertIn("no new answer", self.mind.respond("/rate correct"))
        self.assertNotIn(b"What is 6 * 9", self.path.read_bytes())

    def test_growth_priority_uses_recorded_weakness(self):
        self.mind.respond("/calculate 1/0")
        result = json.loads(self.mind.respond("/growth"))
        self.assertEqual(result["priority"], "arithmetic")
        self.assertEqual(result["successes"], 0)

    def test_input_modes_are_observed(self):
        self.mind.awareness.observe_input("confirmed_voice")
        self.assertEqual(json.loads(self.mind.respond("/awareness"))["input_mode"], "confirmed_voice")
        self.mind.awareness.observe_input("typed")
        self.assertEqual(self.mind.awareness.snapshot()["input_mode"], "typed")
        with self.assertRaises(ValueError):
            self.mind.awareness.observe_input("camera")

    def test_bilingual_self_description(self):
        self.assertIn("consciousness", self.mind.respond("Are you conscious?"))
        self.assertIn("conciencia subjetiva", self.mind.respond("¿Eres consciente?"))
        self.assertIn("not_configured", self.mind.respond("¿Qué puedes hacer?"))

    def test_context_reset_clears_last_answer(self):
        self.mind.respond("What is 3 + 4?")
        self.mind.respond("/newchat")
        self.assertIsNone(self.mind.awareness.last_answer)
        self.assertEqual(self.mind.awareness.snapshot()["operator_ratings"], {})
