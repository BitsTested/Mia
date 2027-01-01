import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from mia_desktop_session import DesktopSession
from mia_voice import Transcript

class Model:
    def __init__(self):
        self.repair_transcript=Mock(return_value="Please close the blue notebook.")
    def answer(self,message,context):
        return "Synthetic answer."

class Speech:
    model=object()
    device=None
    def record(self,*args,**kw): return None
    def transcribe(self,audio,language):
        return Transcript("Please close the blue note.", "en", .88, ("note.",))

class ReviewFirstTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"mind.sqlite3"
        self.model=Model()
        self.session=DesktopSession(self.path,self.model,Speech(),review_first=True)
    def tearDown(self):
        self.session.close();self.tmp.cleanup()
    def test_review_first_defers_neural_and_preserves_confirmation(self):
        review=self.session.listen(lambda _:None)
        self.assertEqual(review["original"],"Please close the blue note.")
        self.assertEqual(review["uncertain"],["note."])
        self.assertFalse(review["model_suggested"])
        self.assertTrue(self.session.pipeline_timings["repair_deferred"])
        self.assertEqual(self.session.pipeline_timings["repair_attempts"],0)
        self.model.repair_transcript.assert_not_called()
        self.assertIsNotNone(self.session.pending)
        self.session.confirm("Please close the blue notebook.",lambda _:None)
        self.assertIsNone(self.session.pending)
    def test_default_keeps_legacy_repair(self):
        self.session.close()
        self.session=DesktopSession(self.path,self.model,Speech())
        self.session.listen(lambda _:None)
        self.model.repair_transcript.assert_called_once()
        self.assertEqual(self.session.pipeline_timings["repair_attempts"],1)
    def test_profile_switch_discards_review(self):
        self.session.listen(lambda _:None)
        self.session.create_profile("Synthetic guest")
        with self.assertRaises(ValueError):self.session.confirm("Please close the blue notebook.",lambda _:None)
        self.model.repair_transcript.assert_not_called()
    def test_sensitive_transcript_not_auto_submitted(self):
        self.session.speech.transcribe=lambda *a:Transcript("My birthday is May 19, 1922.","en",.91,("1922.",))
        review=self.session.listen(lambda _:None)
        self.assertEqual(review["original"],"My birthday is May 19, 1922.")
        self.assertIsNotNone(self.session.pending)
        self.model.repair_transcript.assert_not_called()
        self.session.discard()
        with self.assertRaises(ValueError):self.session.confirm(review["original"],lambda _:None)
