"""Profile fixtures and assertions made entirely from synthetic data."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from mia_desktop_session import DesktopSession
from mia_memory import general_path
from mia_profiles import ProfileRegistry


class StructuredMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "mind.sqlite3"

    def open(self):
        return DesktopSession(self.path, model=object(), speech=object())

    def speak(self, session, text):
        return session.respond(text, lambda _: None)["text"]

    def create_legacy(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE memories(id INTEGER PRIMARY KEY AUTOINCREMENT,text TEXT NOT NULL)")
            db.execute("INSERT INTO memories(id,text) VALUES(27,?)", (text,))

    def test_migration_snapshots_every_profile_and_is_idempotent(self):
        registry = ProfileRegistry(self.path)
        family = registry.create("Synthetic family")
        self.create_legacy(self.path, "I am your creator.")
        self.create_legacy(registry.path(family), "My favorite color is orange.")
        for _ in range(2):
            session = self.open()
            try:
                record, = session.mind.memory_metadata.records("created_by")
                self.assertEqual(record["memory_id"], 27)
                self.assertEqual((record["scope"], record["subject"], record["source_profile"]), ("profile", "mia", "owner"))
                self.assertEqual((record["actor"], record["verification"]), ("speaker", "unverified"))
                self.assertIsNone(record["created_at"])
                session.switch_profile(family)
                self.assertIn("orange", self.speak(session, "What is my favorite color?"))
                self.assertEqual(session.mind.memory_metadata.records("favorite_color")[0]["source_profile"], family)
            finally:
                session.close()
        snapshots, = (self.root/"backups"/"memory-migration").iterdir()
        owner_copy, = snapshots.glob("*.sqlite3")
        family_copy, = (snapshots/"profiles"/family).glob("*.sqlite3")
        for path, expected in ((owner_copy,"I am your creator."),(family_copy,"My favorite color is orange.")):
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT id,text FROM memories").fetchone(), (27,expected))
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='memory_metadata'").fetchone())
        self.assertFalse(general_path(self.path).exists())

    def test_bad_profile_blocks_activation_and_leaves_sources(self):
        registry = ProfileRegistry(self.path)
        family = registry.create("Synthetic family")
        self.create_legacy(self.path, "I am your creator.")
        profile_path = registry.path(family)
        profile_path.parent.mkdir(parents=True)
        profile_path.write_bytes(b"damaged synthetic SQLite file")
        original = self.path.read_bytes()
        with self.assertRaises(sqlite3.DatabaseError):
            self.open()
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse((self.root/"memory"/"profile-schema-v1").exists())

    def test_attribution_clarification_correction_and_restart(self):
        session = self.open()
        try:
            session.rename_profile("Alex Rivera")
            for prompt in ("Remember that I am your creator.", "Remember that my favorite color is blue.",
                           "Recuerda que tu color favorito es verde.", "Remember that Jordan's favorite color is amber.",
                           "Remember that his favorite color is scarlet."):
                self.speak(session, prompt)
            answer = self.speak(session, "Tell me about your origins.")
            self.assertIn("Alex Rivera identified themself as my creator",answer)
            self.assertNotIn("I created myself",answer)
            self.assertEqual(self.speak(session, "Which color do I like most?"), "The saved preference is: blue.")
            self.assertEqual(self.speak(session, "¿Cuál es tu color favorito?"), "La preferencia guardada es: verde.")
            self.assertEqual(self.speak(session, "What is Jordan's favorite color?"), "The saved preference is: amber.")
            self.assertEqual(self.speak(session, "What is his favorite color?"), "The saved preference is: amber.")
            self.assertIn("conflicts", self.speak(session, "Remember that my favorite color is yellow."))
            self.speak(session, 'Replace the memory "my favorite color is blue" with "my favorite color is violet".')
            row, = [row for row in session.mind.memory_metadata.records("favorite_color") if row["subject"] == "operator"]
            self.assertEqual((row["value"],row["provenance"]),("violet","explicit_user_correction"))
            self.assertIsNotNone(row["created_at"])
            self.assertIsNotNone(row["modified_at"])
        finally:
            session.close()
        session = self.open()
        try:
            self.assertIn("Alex Rivera",self.speak(session, "¿Quién te creó?"))
            self.assertIn("their name",self.speak(session, "What is his favorite color?"))
            self.assertEqual(self.speak(session, "What is my favorite color now?"), "The saved preference is: violet.")
            self.speak(session, "Forget that my favorite color is violet.")
            self.assertIn("don't know",self.speak(session, "What is my favorite color?"))
            self.assertEqual(self.speak(session, "Mateo's favorite food is tacos."), "I’ll keep that in mind for this conversation.")
            self.assertIn("tacos", self.speak(session, "What is his favorite food?"))
            for _ in range(4):
                self.speak(session, "Hello")
            self.assertIn("their name",self.speak(session, "What is his favorite food?"))
            self.speak(session, "new chat")
            self.assertIn("their name",self.speak(session, "What is his favorite food?"))
        finally:
            session.close()

    def test_shared_origin_and_profile_links_never_merge_private_records(self):
        session = self.open()
        try:
            session.rename_profile("Synthetic operator")
            family = session.create_profile("Synthetic family")["active"]
            self.assertIn("Only the Owner",self.speak(session, "Remember for everyone that the greenhouse is blue."))
            self.speak(session, "Remember that my favorite food is tamales.")
            session.switch_profile("owner")
            self.assertIn("for all profiles",self.speak(session, "Remember for everyone that the project owner and ChatGPT collaborated in your creation."))
            self.assertIn("in a private profile",self.speak(session, "Remember for everyone that my favorite color is violet."))
            self.assertIn("kept both profiles separate",self.speak(session, 'Confirm that profiles "Synthetic operator" and "Synthetic family" belong to the same person.'))
            session.switch_profile(family)
            self.assertIn("El propietario del proyecto y ChatGPT",self.speak(session, "¿Quién colaboró en tu creación?"))
            self.assertIn("tamales",self.speak(session, "What is my favorite food?"))
            self.assertNotIn("violet",self.speak(session, "Show shared memories"))
            session.switch_profile("owner")
            self.assertIn("don't know",self.speak(session, "What is my favorite food?"))
            self.speak(session, "Forget shared memory the project owner and ChatGPT collaborated in your creation.")
            # Deleting shared testimony must not delete maintainer-defined project history.
            self.assertEqual(session.shared.records("created_by"),[])
            self.assertIn("project owner and ChatGPT",self.speak(session, "Who created you?"))
        finally:
            session.close()
