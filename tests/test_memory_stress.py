"""Deterministic memory load test with synthetic records only."""
import tempfile
import unittest
from pathlib import Path
from mia_cognition import CognitiveMind
from mia_desktop_session import DesktopSession
from mia_context import CONTEXT_BYTES
import json

class CaptureModel:
    def answer(self,message,context):
        self.context=context
        return "Synthetic reply"

class MemoryStressTests(unittest.TestCase):
    def test_full_store_and_restart_cycles(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"mind.sqlite3"
            model=CaptureModel()
            mind=CognitiveMind(path,model)
            try:
                mind.respond("MIA, memorize this: you were created by Example Alpha and Example Beta.")
                for i in range(998):
                    mind.respond("/remember Synthetic record number "+str(i)+" for the archive.")
                mind.respond("/remember My favorite color is emerald.")
                self.assertEqual(mind.state()["memory_count"],1000)
                self.assertIn("limit",mind.respond("/remember overflow").lower())
            finally:
                mind.close()
            for cycle in range(10):
                mind=CognitiveMind(path,model)
                try:
                    for _ in range(10):
                        self.assertIn("Example Alpha and Example Beta",mind.respond("Who are your creators?"))
                        mind.respond("/newchat")
                        self.assertIn("emerald",mind.respond("What is my favorite color?"))
                        mind.respond("/chat What is my favorite color?")
                        self.assertEqual(model.context["relevant_memories"][0]["text"],"My favorite color is emerald.")
                        self.assertLessEqual(len(json.dumps(model.context,ensure_ascii=False).encode()),CONTEXT_BYTES)
                    self.assertEqual(mind.state()["memory_count"],1000)
                    self.assertLessEqual(mind.state()["decisions_recorded"],1000)
                finally:
                    mind.close()
            mind=CognitiveMind(path,model)
            try:
                mind.respond("/revise 1 you were created by Example Gamma.")
                self.assertIn("Example Gamma",mind.respond("What is your origin?"))
                self.assertNotIn("Example Alpha",mind.respond("Who created you?"))
                mind.respond("/forget 1")
                self.assertNotIn("Example Gamma",mind.respond("Who created you?"))
                self.assertEqual(mind.state()["memory_count"],999)
            finally:
                mind.close()

    def test_profile_switch_and_confirmed_voice(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"mind.sqlite3"
            session=DesktopSession(path,CaptureModel(),object())
            try:
                session.respond("Remember that you were created by Example Owner.",lambda _:None)
                session.create_profile("Test guest")
                guest=session.active_profile
                session.respond("Remember that you were created by Example Guest.",lambda _:None)
                for _ in range(25):
                    for key,expected,excluded in (("owner","Example Owner","Example Guest"),
                                                   (guest,"Example Guest","Example Owner")):
                        session.switch_profile(key)
                        answer=session.respond("Who created you?",lambda _:None,voice_language="en")["text"]
                        self.assertIn(expected,answer)
                        self.assertNotIn(excluded,answer)
                        self.assertEqual(session.mind.awareness.input_mode,"confirmed_voice")
                        self.assertEqual(session.mind.state()["memory_count"],1)
            finally:
                session.close()

    def test_explicit_save_and_forgotten_fact_context(self):
        with tempfile.TemporaryDirectory() as d:
            model=CaptureModel()
            mind=CognitiveMind(Path(d)/"mind.sqlite3",model)
            try:
                mind.respond("MIA, memorize this")
                mind.respond("My dog is named Example Nova.")
                mind.respond("MIA, memorize this: My dog is named Example Nova.")
                self.assertEqual(mind.state()["memory_count"],1)
                for _ in range(30):
                    # Preserve the original actual model-context assertion on
                    # the explicit diagnostic path, and separately exercise the
                    # new natural read-only path with zero additional calls.
                    self.assertIn("Example Nova",mind.respond("What is my dog's name?"))
                    mind.respond("/chat What is my dog's name?")
                    self.assertIn("Example Nova",model.context["relevant_memories"][0]["text"])
                    captured=model.context
                    self.assertIn("Example Nova",mind.respond("What is my dog's name?"))
                    self.assertIs(model.context,captured)
                mind.respond("/forget 1")
                self.assertNotIn("Example Nova",mind.respond("What is my dog's name?"))
                mind.respond("/chat What is my dog's name?")
                self.assertNotIn("Example Nova",json.dumps(model.context))
                self.assertEqual(mind.state()["memory_count"],0)
            finally:
                mind.close()
