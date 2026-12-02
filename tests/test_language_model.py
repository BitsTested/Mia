import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_cognition import CognitiveMind

class EchoModel:
    def __init__(self):
        self.context = {}
    def answer(self, message, context):
        self.context = context
        return "Synthetic response " + message

class LanguageIntegrationTests(unittest.TestCase):
    def test_request_is_local_bounded_and_bilingual(self):
        adapter = LocalModel(DEFAULT_MODEL)
        with patch("mia_mind.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value.read.return_value = json.dumps({
                "message": {"content": "Hola, podemos aprender juntos."}, "eval_count": 7
            }).encode()
            answer = adapter.answer("¿Podemos aprender?", {"language":"es"})
            request = opener.open.call_args.args[0]
            payload = json.loads(request.data)
            self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/chat")
            self.assertEqual(payload["model"], DEFAULT_MODEL)
            self.assertEqual(payload["options"]["num_ctx"], 8192)
            self.assertFalse(payload["stream"])
            self.assertNotIn("tools", payload)
            self.assertIn("¿Podemos aprender?", payload["messages"][1]["content"])
            self.assertIn("Hola", answer)
            self.assertEqual(adapter.last_metrics["eval_count"], 7)

    def test_empty_response_rejected(self):
        adapter = LocalModel(DEFAULT_MODEL)
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value = b'{"message":{"content":""}}'
            with self.assertRaises(ValueError):
                adapter.answer("hello", {})
            self.assertEqual(adapter.last_metrics, {})

    def test_session_context_bounded_and_not_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.sqlite3"
            model = EchoModel()
            mind = CognitiveMind(path, model)
            try:
                for i in range(5):
                    mind.respond("/chat unique_synthetic_turn_" + str(i))
                self.assertEqual(len(model.context["recent_session_turns"]), 3)
                self.assertEqual(mind.state()["session_turn_count"], 3)
                self.assertNotIn(b"unique_synthetic_turn_", path.read_bytes())
                mind.respond("/newchat")
                self.assertEqual(mind.state()["session_turn_count"], 0)
                mind.respond("/chat another_synthetic_turn")
            finally:
                mind.close()
            restarted = CognitiveMind(path, model)
            try:
                self.assertEqual(restarted.state()["session_turn_count"], 0)
            finally:
                restarted.close()

    def test_correction_clears_stale_session_and_preserves_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            mind = CognitiveMind(Path(directory) / "test.sqlite3", EchoModel())
            try:
                mind.respond("/learn sample = red")
                mind.respond("/chat Tell me about sample")
                self.assertEqual(mind.state()["session_turn_count"], 1)
                mind.respond("/correct sample = blue")
                self.assertEqual(mind.state()["session_turn_count"], 0)
                self.assertIn("blue", mind.respond("/ask sample"))
                self.assertEqual(mind.state()["knowledge_count"], 1)
            finally:
                mind.close()

    def test_chat_does_not_dispatch_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            mind = CognitiveMind(Path(directory) / "test.sqlite3", EchoModel())
            try:
                mind.respond("/chat /learn sample = invalid")
                self.assertEqual(mind.state()["knowledge_count"], 0)
                mind.respond("/chat Who are you?")
                self.assertEqual(mind.state()["last_decision"]["outcome"], "generated_unverified")
            finally:
                mind.close()
