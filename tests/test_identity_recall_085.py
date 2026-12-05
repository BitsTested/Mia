"""0.8.5 identity recall candidates; synthetic profile data only."""
from pathlib import Path
import tempfile
import unittest

from mia_desktop_session import DesktopSession


class IdentityRecall085Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "mind.sqlite3"

    def open(self):
        return DesktopSession(self.path, model=object(), speech=object())

    @staticmethod
    def ask(session, text):
        return session.respond(text, lambda _: None)["text"]

    def test_natural_name_and_birthday_after_restart(self):
        session = self.open()
        try:
            self.ask(session, "Remember that my name is Alex Rivera.")
            self.ask(session, "Remember that my birthday is July 14.")
        finally:
            session.close()
        session = self.open()
        try:
            for query in (
                "MIA, do you remember my name?",
                "Can you recall my name?",
                "What did I tell you my name was?",
                "What’s my full name?",
                "¿Recuerdas cómo me llamo?",
                "¿Puedes decirme mi nombre?",
            ):
                with self.subTest(query=query):
                    self.assertIn("Alex Rivera", self.ask(session, query))
            for query in ("Do you remember my birthday?",
                          "Can you tell me when I was born?"):
                with self.subTest(query=query):
                    self.assertIn("July 14", self.ask(session, query))
            guest = session.create_profile("Synthetic guest")["active"]
            self.assertNotIn("Alex Rivera", self.ask(session, "Do you remember my name?"))
            session.switch_profile("owner")
            self.assertIn("Alex Rivera", self.ask(session, "Do you remember my name?"))
        finally:
            session.close()

    def test_no_implicit_recall_for_quoted_or_unrelated_questions(self):
        session = self.open()
        try:
            for text in (
                'Translate "do you remember my name?"',
                "Don't tell me my name",
                "Do you remember my friend's name?",
                "Do you remember my name and how to calculate interest?",
            ):
                with self.subTest(text=text):
                    self.assertIsNone(session.mind._identity_recall(text))
        finally:
            session.close()


if __name__ == "__main__":
    unittest.main()
