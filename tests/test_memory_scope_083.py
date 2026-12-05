"""Scoped memory requests, restart and character continuity (synthetic data only)."""
import tempfile
import unittest
from pathlib import Path

from mia_cognition import CognitiveMind
from mia_memory import GeneralMemory


class NoInference:
    def answer(self, message, context):
        raise AssertionError("A deterministic memory or identity request must not call inference")


class ScopedMemoryTests(unittest.TestCase):
    def test_profile_and_general_scope_restart_and_model_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shared = GeneralMemory(root / "memory" / "general" / "memory.sqlite3")
            owner = CognitiveMind(root / "owner.sqlite3", NoInference(), shared=shared)
            try:
                self.assertIn("active profile", owner.respond("Memorize this: My project is Cedar."))
                self.assertIn("general memory", owner.respond("Memorize this to general memory: Cedar is a tree."))
                self.assertIn("What exactly", owner.respond("Save this to general memory"))
                self.assertIn("general memory", owner.respond("A violin has strings."))
                self.assertIn("private profile", owner.respond("Memorize this to general memory: My favorite color is green."))
                self.assertEqual(owner.state()["memory_count"], 1)
                self.assertEqual(len(shared.records(None)), 2)
                owner.respond("Save this to general memory")
                self.assertIn("didn't save", owner.respond("Do not save this"))
                owner.respond("Save this to general memory")
                self.assertIn("didn't save", owner.respond("Never mind"))
                self.assertEqual(len(shared.records(None)), 2)
            finally:
                owner.close()
            owner = CognitiveMind(root / "owner.sqlite3", shared=shared)
            other = CognitiveMind(root / "other.sqlite3", NoInference(), profile_id="synthetic", shared=shared)
            try:
                self.assertIn("My project is Cedar.", owner.respond("Show my memories"))
                self.assertIn("Cedar is a tree.", other.respond("Show general memory"))
                self.assertNotIn("My project is Cedar.", other.respond("Show my memories"))
                self.assertIn("Only the Owner", other.respond("Memorize this to general memory: A flute is an instrument."))
                self.assertIn("active profile", other.respond("Memorize this to profile memory: My project is Birch."))
                self.assertNotIn("Birch", owner.respond("Show my memories"))
                self.assertEqual(len(shared.records(None)), 2)
                self.assertIn("Cedar is a tree.", other.respond("What do you remember from general memory about Cedar?"))
                self.assertIn("Cedar is a tree.", other.respond("¿Qué recuerdas de la memoria general sobre Cedar?"))
            finally:
                owner.close()
                other.close()

    def test_bilingual_preference_paraphrases_use_verified_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.sqlite3"
            mind = CognitiveMind(path, NoInference())
            try:
                mind.respond("Remember that my favorite color is blue.")
                mind.respond("Remember that your favorite color is green.")
                mind.respond("Remember that my favorite beverage is hibiscus tea.")
                mind.respond("Remember that your favorite beverage is espresso.")
                mind.respond("Remember that my favorite exercise is the bench press.")
            finally:
                mind.close()
            mind = CognitiveMind(path, NoInference())
            try:
                self.assertEqual(mind.respond("¿Cuál es mi color favorito? Responde en español."), "La preferencia guardada es: azul.")
                self.assertEqual(mind.respond("¿Cuál es tu color favorito ahora?"), "La preferencia guardada es: verde.")
                self.assertIn("hibiscus tea", mind.respond("Which beverage is my favorite?"))
                self.assertIn("espresso", mind.respond("¿Qué bebida te gusta más?"))
                self.assertIn("bench press", mind.respond("What is my favorite exercise?"))
                self.assertIn("blue", mind.respond("¿Cuál es mi color favorito? Answer in English."))
                mind.respond("Correct this saved fact: My favorite color is red.")
                self.assertIn("rojo", mind.respond("¿Cuál es mi color favorito ahora?"))
                self.assertIn("verde", mind.respond("¿Cuál es tu color favorito?"))
                self.assertIn("My favorite color is red.", mind.respond("Show my memories"))
            finally:
                mind.close()

    def test_bare_request_and_character(self):
        with tempfile.TemporaryDirectory() as tmp:
            mind = CognitiveMind(Path(tmp) / "profile.sqlite3")
            try:
                mind.respond("My favorite color is violet.")
                self.assertIn("Saved", mind.respond("Memorize this"))
                self.assertIn("violet", mind.respond("What is my favorite color?"))
                self.assertEqual(mind.state()["memory_count"], 1)
                identity = mind.respond("Who are you?")
                self.assertIn("Metacognitive Intelligent Architecture", identity)
                self.assertNotIn("conscious", identity.lower())
                self.assertEqual(mind.state()["memory_count"], 1)
                self.assertIn("conciencia", mind.respond("¿Eres consciente?"))
            finally:
                mind.close()


if __name__ == "__main__":
    unittest.main()
