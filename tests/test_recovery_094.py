import json
from unittest import TestCase
from unittest.mock import patch

from mia_context import everyday_check_in
from mia_mind import DEFAULT_MODEL, LocalModel


class OrdinaryContextTests(TestCase):
    response = b'{"message":{"content":"A complete reply."},"done_reason":"stop"}'

    def test_check_in_matches_a_whole_request(self):
        self.assertEqual(everyday_check_in("Hey MIA, good morning! How’s it going?"), "social_check_in")
        self.assertEqual(everyday_check_in("Hola MIA, ¿me oyes?"), "message_check_in")
        for question in ("Can you hear me and read my saved notes?", "MIA, did you get that?",
                         "¿Me escuchas por el micrófono externo?", '"Can you hear me?"',
                         "Hello, [can you hear me]", "Can you hear me and what is my name?"):
            with self.subTest(question=question):
                self.assertIsNone(everyday_check_in(question))

    def test_check_in_uses_channel_without_private_or_hardware_data(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            for channel, label in (("typed", "typed message"), ("confirmed_voice", "reviewed transcript")):
                model.answer("Hello, can you hear me?", {
                    "language": "en",
                    "self_model": {"input_mode": channel, "host_device": "DO NOT SEND DEVICE"},
                    "active_operator_profile": "DO NOT SEND PROFILE",
                    "recent_session_turns": [{"user": "DO NOT SEND HISTORY"}],
                })
                wire = json.loads(send.call_args.args[0].data)
                self.assertEqual(len(wire["messages"]), 2)
                self.assertIn(label, wire["messages"][-1]["content"])
                self.assertIn("Never claim to hear live audio", wire["messages"][0]["content"])
                self.assertNotIn("DO NOT SEND", str(wire["messages"]))
                self.assertEqual(model.last_metrics["context_scope"], "message_check_in")
                self.assertEqual(model.last_metrics["prompt_input_bytes"]["environment"], 0)
                self.assertEqual(wire["options"]["num_predict"], 256)

    def test_public_question_and_followup_keep_complete_exchange(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        question = "¿Por qué se empañan los lentes al entrar en un lugar cálido?"
        reference = {"language": "es", "active_operator_profile": "Synthetic Profile"}
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            model.answer(question, reference)
            self.assertEqual(model.last_metrics["context_scope"], "fresh_standalone")
            prior = {"user": question, "mia": "El vapor se condensa en la superficie fría.",
                     "status": "unverified"}
            followup = "¿Y qué cambia si el aire está más seco?"
            reference["recent_session_turns"] = [prior]
            model.answer(followup, reference)
            wire = json.loads(send.call_args.args[0].data)
            self.assertEqual([turn["content"] for turn in wire["messages"][1:]],
                             [question, prior["mia"], followup])
            self.assertEqual(model.last_metrics["context_scope"], "standalone_followup")
            self.assertGreater(model.last_metrics["prompt_input_bytes"]["history"], 0)
            reference["relevant_memories"] = [{"text": "Guarded synthetic testimony."}]
            model.answer(followup, reference)
            self.assertIn("Guarded synthetic testimony.", json.loads(send.call_args.args[0].data)["messages"][-1]["content"])
            self.assertEqual(model.last_metrics["context_scope"], "unchanged")
            self.assertGreater(model.last_metrics["prompt_input_bytes"]["retrieval"], 0)
