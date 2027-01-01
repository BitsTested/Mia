"""Synthetic desktop conversations. The native HTTP fixture tests prompts, not Qwen accuracy."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from mia_desktop_session import DesktopSession
from mia_rc_native import NativeModel
from tests import test_foundation


class ProfileMemory(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "mind.sqlite3"
        self.model = NativeModel("fixture", "fixture")
        self.addCleanup(self.model.close)
        self.ui = DesktopSession(self.path, self.model, speech=object())
        self.addCleanup(lambda: self.ui.close())
        self.out = []

    ask = test_foundation.FoundationTests.ask

    def local(self, message):
        with patch.object(self.model, "answer", side_effect=AssertionError(message)) as neural:
            result = self.ui.respond(message, lambda *_: None)["text"]
            neural.assert_not_called()
            return result

    def restart(self):
        self.ui.close()
        self.ui = DesktopSession(self.path, self.model, speech=object())
        self.assertEqual(self.ui.mind.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def saved(self):
        with closing(sqlite3.connect(self.path)) as db:
            return list(db.execute("SELECT id,text FROM memories ORDER BY id"))

    def test_followup_saves_exact_previous_testimony_after_restart(self):
        pairs = [
            ("My name is Samantha Fern.", "Commit this to memory."),
            ("I own a wooden canoe.", "Remember this for next time."),
            ("I work in a bookstore.", "Don't forget this."),
            ("Me llamo Samantha Fern.", "No olvides esto."),
            ("I prefer pears.", "Hard memorize this."),
            ("I have two maps.", "Remember this."),
            ("I live near the beach.", "Memorize this."),
        ]
        for i, (statement, command) in enumerate(pairs, 1):
            self.ask(statement, "Okay.")
            self.assertIn(f"#{i}", self.local(command))
            self.restart()
            self.assertEqual(self.saved()[-1], (i, statement))
        self.assertIn("Samantha Fern", self.local("¿Cómo me llamo?"))
        self.assertIn("wooden canoe", self.local("What did I tell you about my canoe?"))

    def test_no_accidental_saves_or_model_authored_confirmation(self):
        self.assertIn("profile", self.local("Can you memorize things?"))
        self.assertIn("perfil", self.local("¿Puedes memorizar datos?"))
        reply = self.ask("My new notebook is gold.", "I saved that in memory.")
        self.assertIn("no memory changes", reply)
        self.assertEqual(self.saved(), [])
        self.local("Remember this.")
        self.assertEqual(self.saved(), [(1, "My new notebook is gold.")])
        self.assertIn("no memory changes", self.ask("Tell me a little more.", "I cannot memorize anything."))
        self.local("/newchat")
        self.ask("What did the conductor say?", "She said hello.")
        self.assertIn("What would you like", self.local("Commit this to memory."))
        self.local("Cancel")
        self.assertEqual(len(self.saved()), 1)

    def test_named_preferences_cross_language_and_topic(self):
        self.local("Remember that my name is Samantha Fern, but call me Sam.")
        self.local("Remember that my favorite color is blue.")
        self.local("Recuerda que el color favorito de Alex es rojo.")
        self.restart()
        for form in ("Sam", "Samantha", "Fern", "Samantha Fern"):
            self.assertIn("Samantha Fern", self.local(f"¿Quién es {form}?"))
        self.assertIn("Sam.", self.local("¿Cuál es mi apodo?"))
        self.ask("Use my nickname in a greeting.", "Hi Sam.")
        self.assertIn("My nickname is Sam", self.out[0])
        self.assertIn("azul", self.local("¿Cuál es el color favorito de Sam?"))
        self.assertIn("red", self.local("What is Alex's favorite color?"))
        self.assertIn("azul", self.local("¿Y el mío?"))
        self.assertIn("blue", self.local("Do you remember my favorite color?"))
        self.ui.create_profile("Fixture guest")
        self.assertNotIn("blue", self.local("What's Sam's favorite color?"))
        self.assertNotIn("Samantha", self.local("Who am I?"))
        self.ui.switch_profile("owner")
        self.local("Remember that Sam's favorite color is green.")
        self.assertIn("green", self.local("What's Sam's favorite color?"))
        self.assertIn("blue", self.local("What is my favorite color?"))

    def test_ambiguous_short_form_and_repeated_choices_not_written(self):
        self.local("Remember that my name is Samantha Fern.")
        self.assertIn("someone else", self.local("Who is Sama?"))
        self.ask("I chose apple tea.", "How did you like it?")
        self.ask("I ordered apple tea.", "How was it?")
        self.assertIn("apple tea", self.local("¿Qué suelo elegir?"))
        self.restart()
        self.assertNotIn("apple tea", self.local("What do I usually choose?"))
        self.assertEqual(self.saved(), [(1, "my name is Samantha Fern.")])

    def test_confirm_exact_revision_and_forget(self):
        self.local("Remember this: My favorite drink is coffee.")
        self.assertIn("coffee", self.local("Actually, update what you remember about that."))
        self.assertIn("coffee", self.local("Actualiza lo que recuerdas de eso: Mi bebida favorita es té."))
        self.assertIn("Corregí", self.local("Sí"))
        self.restart()
        self.assertEqual(self.saved(), [(1, "Mi bebida favorita es té.")])
        self.assertIn("té", self.local("¿Te acuerdas de mi bebida favorita?"))
        self.assertIn("té", self.local("Forget what I previously told you."))
        self.local("No")
        self.assertEqual(len(self.saved()), 1)
        self.assertIn("exact text", self.local("Forget what I previously told you."))
        self.local("What did you last save?")
        self.local("Forget what I previously told you.")
        self.local("Yes")
        self.restart()
        self.assertEqual(self.saved(), [])
        self.assertNotIn("té", self.local("¿Recuerdas mi bebida favorita?"))

    def test_ambiguous_requests_cannot_mutate_another_record(self):
        self.local("Remember this: My bike is red.")
        self.local("Remember this: My bike is green.")
        self.local("What did I tell you about my bike?")
        self.assertIn("exact text", self.local("Forget what I previously told you."))
        self.local("What did you last save?")
        self.local("Forget what I previously told you.")
        self.ui.mind.db.execute("UPDATE memories SET text='changed' WHERE id=2")
        self.ui.mind.db.commit()
        self.assertIn("changed", self.local("yes"))
        self.assertEqual(len(self.saved()), 2)

    def test_implicit_correction_requires_consent_and_keeps_same_id(self):
        self.local("Commit this to memory my favorite color is green.")
        self.assertIn("Replace", self.local("Actually, my favorite color is red."))
        self.assertIn("green", self.saved()[0][1])
        self.local("No")
        self.assertIn("green", self.local("What's my favorite color?"))
        self.assertIn("Reemplazo", self.local("En realidad, mi color favorito es azul."))
        self.local("Sí")
        self.restart()
        self.assertEqual(self.saved(), [(1, "mi color favorito es azul.")])
        self.assertIn("blue", self.local("What color do I like most?"))

    def test_session_bound_confirmations_and_temporary_names(self):
        self.local("Remember that my name is Samantha Finch, and you can call me Sam.")
        self.assertIn("Samantha Finch", self.local("Who is Sam?"))
        self.local("What did you last save?")
        self.local("Forget what I previously told you.")
        self.local("/newchat")
        self.ask("Yes", "Okay.")
        self.assertEqual(len(self.saved()), 1)
        self.local("What did you last save?")
        self.local("Forget what I previously told you.")
        self.restart()
        self.ask("Yes", "Okay.")
        self.assertEqual(len(self.saved()), 1)

    def test_new_private_request_cannot_inherit_pending_shared_scope(self):
        self.local("Save this to general memory")
        self.local("Remember that my name is Sky Blue.")
        self.local("Guarda esto en la memoria general")
        self.local("Recuerda que mi color favorito es verde.")
        self.assertIn("private profile", self.local("Save this to general memory: Call me Skye."))
        self.restart()
        self.assertIn("Sky Blue", self.local("Who am I?"))
        self.assertIn("green", self.local("What is my favorite color?"))
        self.ui.create_profile("Fixture guest")
        self.assertEqual(self.ui.mind.shared.records(None), [])
        self.assertNotIn("Sky Blue", self.local("Show general memory"))

    def test_failed_metadata_write_cannot_commit_on_next_turn(self):
        with patch.object(self.ui.mind.memory_metadata, "save", side_effect=sqlite3.OperationalError):
            with self.assertRaises(sqlite3.OperationalError):
                self.local("Remember this: My notebook is yellow.")
        self.local("What do you know about me?")
        self.restart()
        self.assertEqual(self.saved(), [])

    def test_native_prompt_only_gets_relevant_committed_data(self):
        self.local("Remember that my name is Estelle Rain.")
        self.local("Remember that my dog is called Juniper.")
        self.restart()
        self.ask("Use my saved name in a short greeting.", "Hi Estelle.")
        self.assertIn("Estelle Rain", self.out[0])
        self.assertIn("No write this turn", self.out[0])
        self.assertNotIn("Juniper", self.out[0])
        self.local("/forget 1")
        self.ask("Use my saved name in a greeting.", "What name should I use?")
        self.assertNotIn("Estelle", self.out[0])
        self.ask("Hi, how are you?", "Good, thanks.")
        self.assertNotIn("No write this turn", self.out[0])
