import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_desktop_session import DesktopSession
from mia_voice import Transcript

class Model:
    def answer(self,message,context):
        self.context=context
        return "Test neural answer"

class Speech:
    def __init__(self):
        self.model=None
        self.device=None
        self.records=0
    def microphones(self):
        return [(5,"Realtek"),(6,"Realtek")]
    def load(self,download=False):
        if download:
            raise AssertionError("No download allowed")
        self.model=object()
    def record(self,seconds):
        self.records+=1
        return None
    def transcribe(self,audio,language):
        return Transcript("Hola MIA","es",0.5,("MIA",))

class DesktopSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"mind.sqlite3"
        self.speech=Speech()
        self.model=Model()
        self.session=DesktopSession(self.path,self.model,self.speech)
        self.progress=[]
    def tearDown(self):
        self.session.close()
        self.tmp.cleanup()
    def test_no_recording_or_download_at_launch(self):
        self.assertEqual(self.speech.records,0)
        self.assertIsNone(self.speech.model)
        self.assertFalse(self.session.preferences()["spoken"])
    def test_shared_database_and_settings_persist(self):
        self.session.respond("Remember that the test color is blue",self.progress.append)
        self.session.configure("es",True,"5: Realtek")
        self.session.close()
        self.session=DesktopSession(self.path,self.model,self.speech)
        self.assertIn("blue",self.session.respond("/memory",self.progress.append)["text"])
        self.assertEqual(self.session.preferences(),{"language":"es","spoken":True,"microphone":"5: Realtek"})
    def test_transcript_confirmation_and_progress(self):
        self.session.configure("es",True,"5: Realtek")
        review=self.session.listen(self.progress.append)
        self.assertEqual(review["original"],"Hola MIA")
        self.assertEqual(review["uncertain"],["MIA"])
        self.assertEqual(self.speech.device,5)
        self.assertEqual(self.session.mind.state()["decisions_recorded"],0)
        reply=self.session.confirm("Hola",self.progress.append)
        self.assertIn("Hola",reply["text"])
        self.assertEqual(reply["language"],"es")
        self.assertTrue(reply["speak"])
        self.assertIn("MIA is thinking...",self.progress)
    def test_discard_and_command_protection(self):
        self.session.listen(self.progress.append)
        self.session.discard()
        with self.assertRaises(ValueError):
            self.session.confirm("Hola",self.progress.append)
        self.session.listen(self.progress.append)
        with self.assertRaises(ValueError):
            self.session.confirm("/remember forbidden",self.progress.append)
        self.assertEqual(self.session.mind.state()["memory_count"],0)
    def test_missing_saved_microphone_does_not_record(self):
        self.session.configure("auto",False,"5: Realtek")
        self.speech.microphones=lambda:[(6,"Realtek")]
        with self.assertRaises(ValueError):
            self.session.listen(self.progress.append)
        self.assertEqual(self.speech.records,0)
    def test_spoken_reply_uses_selected_language(self):
        self.session.configure("auto",True,None)
        self.session.listen(self.progress.append)
        reply=self.session.confirm("Hola",self.progress.append)
        with patch("mia_desktop_session.speak_local",return_value=True) as speak:
            self.assertTrue(self.session.say(reply))
            speak.assert_called_once_with(reply["text"],"es")
