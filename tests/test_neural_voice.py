import tempfile
import sys
import io
import struct
import subprocess
import wave
from types import SimpleNamespace
from mia_neural_voice import play_audio
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from mia_neural_voice import selected_engine, speak_neural, wave_visemes
from mia_desktop_session import DesktopSession

class NeuralVoiceTests(unittest.TestCase):
    @staticmethod
    def speech_wave():
        audio = io.BytesIO()
        with wave.open(audio, "wb") as wav:
            wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            wav.writeframes(b"".join(struct.pack("<h", level) * 480 for level in (0, 800, 4000, 0)))
        return audio.getvalue()

    def test_python312_playback_without_snd_sync(self):
        # Python 3.12 does not expose SND_SYNC. Synchronous is the default.
        player=Mock()
        module=SimpleNamespace(SND_MEMORY=4,SND_NODEFAULT=2,PlaySound=player)
        with patch.dict(sys.modules,{"winsound":module}):
            play_audio(b"test-wave")
        player.assert_called_once_with(b"test-wave",6)

    def test_language_routing(self):
        self.assertEqual(selected_engine("Dora","es"),"Dora")
        self.assertEqual(selected_engine("Dora","en"),"Dora")
        self.assertEqual(selected_engine("Claude","es"),"Claude")
        self.assertEqual(selected_engine("Claude","en"),"Dora")
        self.assertEqual(selected_engine("Windows","en"),"Windows")

    def test_no_download_during_normal_speech(self):
        with patch("mia_neural_voice.ready",return_value=False),patch("mia_neural_voice.sys.platform","win32"),patch("mia_neural_voice.run") as run:
            self.assertIsNone(speak_neural("Hola","Dora","es"))
            run.assert_not_called()

    def test_fallback_only_before_playback(self):
        audio = self.speech_wave()
        messages = []
        with patch("mia_neural_voice.ready",return_value=True),patch("mia_neural_voice.sys.platform","win32"),patch("mia_neural_voice.run") as run,patch("mia_neural_voice.play_audio") as play:
            for status in (3,4,1):
                run.return_value=Mock(returncode=status)
                self.assertIsNone(speak_neural("Hola","Dora","es",diagnostic=messages.append))
                self.assertIn("synthesis failed", messages[-1])
            run.side_effect = subprocess.TimeoutExpired("render", 300)
            self.assertIsNone(speak_neural("Hola","Dora","es",diagnostic=messages.append))
            self.assertIn("synthesis timed out", messages[-1])
            run.side_effect = None
            run.return_value = Mock(returncode=0, stdout=b"no audio")
            self.assertIsNone(speak_neural("Hola","Dora","es",diagnostic=messages.append))
            play.assert_not_called()
            run.return_value.stdout = audio
            cues = []
            play.side_effect = lambda wav: self.assertEqual(cues, [{"wave_visemes": wave_visemes(wav)}])
            self.assertTrue(speak_neural("Hola","Dora","es",emit=cues.append))
            play.assert_called_once_with(audio)
            play.side_effect = RuntimeError("no audio device")
            self.assertFalse(speak_neural("Hola","Dora","es",diagnostic=messages.append))
            self.assertIn("playback failed", messages[-1])

    def test_wave_visemes_follow_the_pcm_and_silence(self):
        self.assertEqual(wave_visemes(self.speech_wave()), [(0,0),(60,5),(120,1),(180,0)])

    def test_default_and_saved_backup(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"mind.sqlite3"
            session=DesktopSession(path,object(),object())
            try:
                self.assertEqual(session.preferences()["voice"],"Dora")
                with patch("mia_desktop_session.prepare") as prepare:
                    session.choose_voice("Claude",False,lambda _:None)
                    prepare.assert_not_called()
                self.assertEqual(session.preferences()["voice"],"Claude")
                with self.assertRaises(ValueError):
                    session.choose_voice("unknown",False,lambda _:None)
            finally:
                session.close()
            session=DesktopSession(path,object(),object())
            try:
                self.assertEqual(session.preferences()["voice"],"Claude")
                session.create_profile("Test user")
                self.assertEqual(session.preferences()["voice"],"Dora")
            finally:
                session.close()

    def test_failed_setup_preserves_voice_selection(self):
        with tempfile.TemporaryDirectory() as d:
            session=DesktopSession(Path(d)/"mind.sqlite3",object(),object())
            try:
                with patch("mia_desktop_session.ready",return_value=False),patch("mia_desktop_session.prepare",side_effect=RuntimeError("setup failed")):
                    with self.assertRaises(RuntimeError):
                        session.choose_voice("Claude",True,lambda _:None)
                self.assertEqual(session.preferences()["voice"],"Dora")
            finally:
                session.close()

    def test_no_repetition_after_partial_playback(self):
        with tempfile.TemporaryDirectory() as d:
            session=DesktopSession(Path(d)/"mind.sqlite3",object(),object())
            try:
                with patch("mia_desktop_session.speak_neural",return_value=False),patch("mia_desktop_session.speak_local") as fallback:
                    self.assertFalse(session.say({"text":"Hola","speak":True,"language":"es"}))
                    fallback.assert_not_called()
                with patch("mia_desktop_session.speak_neural",return_value=None),patch("mia_desktop_session.speak_local",return_value=True) as fallback:
                    self.assertTrue(session.say({"text":"Hola","speak":True,"language":"es"}))
                    fallback.assert_called_once_with("Hola","es")
                    self.assertIn("Dora",session.voice_notice)
            finally:
                session.close()
