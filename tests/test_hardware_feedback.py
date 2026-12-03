"""Owner-reported 0.7.2 hardware regressions; no private records."""
import tempfile
import unittest
from pathlib import Path
from mia_atlas_cleanup import clean_atlas, clean_cell, decode_indexed
from mia_character import GBA_ASSET,GBA_INDEX,WIDTH,HEIGHT,COLUMNS
from mia_cognition import CognitiveMind, requested_language, conversational_language
from mia_desktop_session import DesktopSession
from mia_voice import Transcript

class Speech:
    model=True
    device=None
    def record(self,seconds,progress=None,stop=None):
        return "synthetic audio"
    def transcribe(self,audio,language):
        return Transcript("please open ola ma","en",.6,("ola","ma"))

class Model:
    def answer(self,message,context):
        self.context=context
        return "Synthetic reply"
    def repair_transcript(self,text,language,uncertain,context):
        self.repair_context=context
        return "Please open Ollama"

class HardwareFeedbackTests(unittest.TestCase):
    def test_only_disconnected_edge_fragments_are_removed(self):
        cell=bytearray(20*20)
        for y in range(5,15):
            for x in range(2,12):
                cell[y*20+x]=1
        cell[2*20+19]=1
        cell[4*20+2]=1 # connected part is preserved
        result,count=clean_cell(cell,20,20,{0})
        self.assertEqual(count,1)
        self.assertEqual(result[4*20+2],1)
        self.assertEqual(result[2*20+19],0)
    def test_real_atlas_cleanup(self):
        original=GBA_ASSET.read_bytes()
        indices=list(GBA_INDEX.values())
        clean,removed=clean_atlas(original,WIDTH,HEIGHT,indices)
        self.assertTrue(removed,"Expected actual owner-observed stray edge fragments")
        self.assertTrue(any(i in removed for (clip,frame),i in GBA_INDEX.items() if clip=="squats"))
        self.assertTrue(any(i in removed for (clip,frame),i in GBA_INDEX.items() if clip=="stationary_cycling"))
        print("Actual GBA edge fragment pixels removed:",removed)
        w,h,_,_,alpha,old=decode_indexed(original)
        _,_,_,_,_,new=decode_indexed(clean)
        self.assertEqual(sum(a!=b for a,b in zip(old,new)),sum(removed.values()))
        for i,(a,b) in enumerate(zip(old,new)):
            if a!=b:
                self.assertEqual(alpha[b],0)
                self.assertIn((i//w//HEIGHT)*COLUMNS+(i%w//WIDTH),indices)
    def test_switch_naturally_and_use_correct_reply_language(self):
        with tempfile.TemporaryDirectory() as d:
            session=DesktopSession(Path(d)/"mind.sqlite3",Model(),Speech())
            try:
                for phrase in ("Speak with me in Spanish, please.","with me in Spanish, please.","Hablemos en español."):
                    reply=session.respond(phrase,lambda _:None,"en")
                    self.assertEqual(reply["language"],"es")
                    self.assertIn("español",reply["text"])
                    self.assertTrue(reply["speak"])
                reply=session.respond("Please speak English",lambda _:None,"es")
                self.assertEqual(reply["language"],"en")
                self.assertIn("English",reply["text"])
                session.respond("Necesito ayuda para preparar una comida.",lambda _:None)
                self.assertEqual(session.model.context["language"],"es")
                session.respond("Could you tell me what you think?",lambda _:None)
                self.assertEqual(session.model.context["language"],"en")
            finally:
                session.close()
    def test_repair_only_suggests_and_never_persists_unconfirmed(self):
        with tempfile.TemporaryDirectory() as d:
            session=DesktopSession(Path(d)/"mind.sqlite3",Model(),Speech())
            try:
                review=session.listen(lambda _:None)
                self.assertEqual(review["original"],"please open ola ma")
                self.assertEqual(review["suggestion"],"Please open Ollama")
                self.assertTrue(review["model_suggested"])
                self.assertEqual(session.mind.state()["decisions_recorded"],0)
                self.assertEqual(session.mind.state()["memory_count"],0)
                session.discard()
                self.assertEqual(session.mind.session_turns,[])
            finally:
                session.close()

    def test_language_retry_preserves_first_pass_and_review(self):
        with tempfile.TemporaryDirectory() as d:
            session=DesktopSession(Path(d)/"mind.sqlite3",Model(),Speech())
            try:
                session.speech.transcribe=lambda audio, language: (
                    Transcript("bonjour Ada","fr",.61) if language=="auto" else Transcript("Hello Ada","en",.8))
                review=session.listen(lambda _:None)
                self.assertEqual(review["original"],"bonjour Ada")
                self.assertEqual(review["suggestion"],"Hello Ada")
                self.assertTrue(review["recognition_retry"])
                self.assertFalse(review["model_suggested"])
                self.assertEqual(session.mind.state()["decisions_recorded"],0)
                self.assertIn("transcription_ms",session.voice_timings)
                session.discard()
            finally:
                session.close()
