"""Regression for hardware-observed saved-memory denial in natural conversation."""
import tempfile
import unittest
from pathlib import Path
from mia_cognition import CognitiveMind
from mia_context import rank_records

class DenyingModel:
    def answer(self,message,context):
        return "I don't have any memories."

class OriginRecallTests(unittest.TestCase):
    def test_saved_origin_after_restart_and_new_chat(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"mind.sqlite3"
            mind=CognitiveMind(path,DenyingModel())
            try:
                mind.respond("Remember that you were created by Alex and Sam.")
                mind.respond("Remember that I am your creator.")
            finally:
                mind.close()
            mind=CognitiveMind(path,DenyingModel())
            try:
                for query in ("Who are your creators? That was saved to your memory. Can you recall?",
                              "What is your origin? Who programs you?",
                              "MIA, who created you?",
                              "¿Quién te creó?"):
                    mind.respond("/newchat")
                    self.assertIn("Alex and Sam",mind.respond(query))
                self.assertEqual(mind.state()["memory_count"],2)
                mind.respond("/revise 1 you were created by Taylor.")
                answer=mind.respond("Who created you?")
                self.assertIn("Taylor",answer)
                self.assertNotIn("Alex",answer)
                mind.respond("/forget 1")
                self.assertNotIn("Taylor",mind.respond("Who created you?"))
            finally:
                mind.close()
            separate=CognitiveMind(Path(directory)/"other.sqlite3",DenyingModel())
            try:
                self.assertNotIn("Alex",separate.respond("Who created you?"))
                answer=separate.respond("Who created you?")
                self.assertIn("Christopher Heinberg and ChatGPT",answer)
                self.assertNotIn("Sam",answer)
                self.assertNotIn("Taylor",answer)
                self.assertEqual(separate.state()["memory_count"],0)
            finally:
                separate.close()

    def test_origin_alias_retrieval(self):
        rows=[{"text":"You were created by Alex."},{"text":"I have a cat."}]
        for question in ("Who are your creators?","What is your origin?","¿Quién es tu creador?"):
            self.assertEqual(rank_records(question,rows,"text"),[rows[0]])

    def test_question_does_not_create_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            mind=CognitiveMind(Path(directory)/"mind.sqlite3",DenyingModel())
            try:
                mind.respond("Who created you?")
                self.assertEqual(mind.state()["memory_count"],0)
            finally:
                mind.close()
