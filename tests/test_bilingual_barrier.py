import unittest
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock,patch
from mia_bilingual_barrier import compose_trusted_plan,play_coordinated_annotated

class BilingualBarrierTests(unittest.TestCase):
    def setUp(self):
        self.stop=Event()
        self.plan=compose_trusted_plan("owner",[("es","Buenos días. "),("en","How are you?")],turn_token=self.stop)
        self.result=dict(text=self.plan.text,speak=True,language="en",model_status="responded")
        self.prefix=Mock()
        self.ready=Mock()
        self.session=SimpleNamespace(active_profile="owner",speech_stop=self.stop,
            preferences=lambda:dict(spoken=True,regional_voice=True,voice="Claude"),
            voice_renderer=Mock(),voice_timings={},say=Mock(return_value=True),play_stream_audio=Mock(return_value=True))
    def play(self,plan=None):
        return play_coordinated_annotated(self.session,self.result,self.plan if plan is None else plan,
            self.prefix,self.ready,self.stop)
    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_complete_barrier_and_no_provisional_audio(self,prep):
        def render(*a,**kw):
            self.prefix.finish.assert_called_once_with(discard=True)
            self.session.play_stream_audio.assert_not_called()
            self.ready.assert_not_called()
            return dict(text=self.plan.text,voice="Claude",audio=b"wave",cues=[(0,1)])
        prep.side_effect=render
        def play(audio,on_ready):
            self.assertEqual(audio["key"],(self.plan.text,"Claude","mixed","annotated"))
            on_ready();return True
        self.session.play_stream_audio.side_effect=play
        self.assertTrue(self.play())
        self.ready.assert_called_once()
        self.session.say.assert_not_called()
    @patch("mia_bilingual_barrier.prepare_annotated_reply",return_value=None)
    def test_failed_preparation_falls_back_before_playback(self,prep):
        self.assertTrue(self.play())
        self.session.say.assert_called_once_with(self.result,on_ready=self.ready)
        self.session.play_stream_audio.assert_not_called()
    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_text_mismatch_uses_existing_fallback(self,prep):
        self.result["text"]+="!"
        self.assertTrue(self.play())
        prep.assert_not_called()
        self.session.say.assert_called_once()
    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_stale_profile_never_plays_or_falls_back(self,prep):
        self.session.active_profile="different"
        self.assertTrue(self.play())
        prep.assert_not_called()
        self.session.say.assert_not_called()
        self.session.play_stream_audio.assert_not_called()
    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_cancel_during_preparation_discards_everything(self,prep):
        def render(*a,**kw):
            self.stop.set()
            self.assertTrue(kw["cancelled"]())
            return dict(text=self.plan.text,voice="Claude",audio=b"wave",cues=[(0,1)])
        prep.side_effect=render
        self.assertTrue(self.play())
        self.session.say.assert_not_called()
        self.session.play_stream_audio.assert_not_called()
        self.ready.assert_not_called()
    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_playback_failure_does_not_replay_or_fallback(self,prep):
        prep.return_value=dict(text=self.plan.text,voice="Claude",audio=b"wave",cues=[(0,1)])
        self.session.play_stream_audio.return_value=False
        self.assertFalse(self.play())
        self.session.say.assert_not_called()
    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_untrusted_metadata_is_not_a_plan(self,prep):
        self.assertTrue(self.play({"text":self.plan.text,"segments":self.plan.segments}))
        prep.assert_not_called()
        self.session.say.assert_called_once()
    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_unsupported_voice_uses_fallback(self,prep):
        self.session.preferences=lambda:dict(spoken=True,regional_voice=True,voice="Windows")
        self.assertTrue(self.play())
        prep.assert_not_called()
        self.session.say.assert_called_once()
    def test_invalid_annotation(self):
        for parts in ([("en","Hello"),("es","")],[("en","Hello"),("auto","Hola")],
            [("en","Hello"),("en","World")]):
            with self.assertRaises(ValueError):compose_trusted_plan("owner",parts,turn_token=self.stop)

    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_same_profile_stale_turn_dropped(self,prep):
        self.session.speech_stop=Event()
        self.assertTrue(play_coordinated_annotated(self.session,self.result,self.plan,None,self.ready,self.session.speech_stop))
        prep.assert_not_called()
        self.session.say.assert_not_called()
        self.session.play_stream_audio.assert_not_called()

    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_duplicate_same_turn_dropped(self,prep):
        prep.return_value=dict(text=self.plan.text,voice="Claude",audio=b"wave",cues=[(0,1)])
        self.assertTrue(self.play())
        self.assertTrue(self.play())
        prep.assert_called_once()
        self.session.play_stream_audio.assert_called_once()

    @patch("mia_bilingual_barrier.prepare_annotated_reply")
    def test_turn_replacement_during_synthesis(self,prep):
        def render(*a,**kw):
            self.session.speech_stop=Event()
            self.assertTrue(kw["cancelled"]())
            return dict(text=self.plan.text,voice="Claude",audio=b"wave",cues=[(0,1)])
        prep.side_effect=render
        self.assertTrue(self.play())
        self.session.say.assert_not_called()
        self.session.play_stream_audio.assert_not_called()
