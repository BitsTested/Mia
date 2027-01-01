import io
import unittest
from unittest.mock import patch
import wave
import mia_bilingual_voice as b

def make_wave(rate=22050):
    buf=io.BytesIO()
    with wave.open(buf,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate)
        w.writeframes(b"\x00\x10"*1000)
    return buf.getvalue()

class AnnotatedVoiceTests(unittest.TestCase):
    def setUp(self):
        self.parts=[("es","Epa, pana. "),("en","Please close the door.")]
        self.text="".join(p for _,p in self.parts)
        self.renderer=object()
    @patch("mia_bilingual_voice.wave_visemes",return_value=[(0,1)])
    @patch("mia_bilingual_voice.prepare_neural")
    def test_complete_same_engine(self,prepare,cues):
        prepare.return_value={"audio":make_wave()}
        r=b.prepare_annotated_reply(self.text,self.parts,"Claude",renderer=self.renderer)
        self.assertEqual(r["text"],self.text)
        self.assertEqual([c.args[:3] for c in prepare.call_args_list],
                         [(self.parts[0][1],"Claude","es"),(self.parts[1][1],"Claude","en")])
        self.assertTrue(all(c.kwargs["regional"] and c.kwargs["renderer"] is self.renderer for c in prepare.call_args_list))
        with wave.open(io.BytesIO(r["audio"]),"rb") as w:self.assertEqual(w.getnframes(),2000)
        cues.assert_called_once()
    @patch("mia_bilingual_voice.prepare_neural")
    def test_exact_coverage_and_locale(self,prepare):
        for text,parts in [(self.text+"!",self.parts),(self.text,[("auto",self.text)]),
                           (self.text,[("es",""),("en",self.text)])]:
            with self.assertRaises(ValueError):b.prepare_annotated_reply(text,parts,"Dora",renderer=self.renderer)
        prepare.assert_not_called()
    @patch("mia_bilingual_voice.wave_visemes")
    @patch("mia_bilingual_voice.prepare_neural")
    def test_failure_and_format_mismatch_discard_all(self,prepare,cues):
        for second in (None,{"audio":make_wave(24000)},{"audio":b"bad"}):
            prepare.side_effect=[{"audio":make_wave()},second]
            self.assertIsNone(b.prepare_annotated_reply(self.text,self.parts,"Dora",renderer=self.renderer))
        cues.assert_not_called()
    @patch("mia_bilingual_voice.wave_visemes")
    @patch("mia_bilingual_voice.prepare_neural")
    def test_cancel_after_first_fragment(self,prepare,cues):
        stop=[False]
        def render(*a,**kw):
            stop[0]=True;return {"audio":make_wave()}
        prepare.side_effect=render
        self.assertIsNone(b.prepare_annotated_reply(self.text,self.parts,"Claude",renderer=self.renderer,cancelled=lambda:stop[0]))
        prepare.assert_called_once();cues.assert_not_called()
