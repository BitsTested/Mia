import tempfile
import sys
import io
import hashlib
import struct
import subprocess
import wave
from types import SimpleNamespace
from mia_neural_voice import play_audio
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import mia_neural_voice as neural_voice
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

    def test_reply_ready_before_playback_and_replay_uses_cached_wave(self):
        audio = self.speech_wave()
        events, cache, timings = [], {}, {}
        def render(*args):
            events.append("render")
            return Mock(returncode=0, stdout=audio)
        with patch("mia_neural_voice.ready",return_value=True),patch("mia_neural_voice.sys.platform","win32"),patch("mia_neural_voice.render_audio",side_effect=render) as synth,patch("mia_neural_voice.play_audio",side_effect=lambda _: events.append("play")):
            def speak(text):
                return speak_neural(text,"Dora","es",emit=lambda _: events.append("viseme"),
                                    on_ready=lambda: events.append("ready"),cache=cache,timings=timings)
            self.assertTrue(speak("Hola"))
            self.assertEqual(events, ["render","ready","viseme","play"])
            self.assertFalse(timings["neural_audio_cache_hit"])
            events.clear()
            self.assertTrue(speak("Hola"))
            self.assertEqual(events, ["ready","viseme","play"])
            self.assertTrue(timings["neural_audio_cache_hit"])
            self.assertEqual(timings["Dora_synthesis_ms"],0.0)
            synth.assert_called_once()
            events.clear()
            self.assertTrue(speak("Otra respuesta"))
            self.assertEqual(events, ["render","ready","viseme","play"])
            self.assertEqual(cache["key"],("Otra respuesta","Dora","es"))

    def test_warm_renderer_reuses_real_child_and_switches_engine(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"mia_neural_voice.py"
            # Real subprocess transport, synthetic PCM. Actual neural synthesis
            # is validated separately using installed models.
            path.write_text("import sys, json, struct\nfor line in sys.stdin.buffer:\n p=json.loads(line); data="+repr(self.speech_wave())+"; sys.stdout.buffer.write(struct.pack('<I',len(data))+data); sys.stdout.buffer.flush()\n",encoding="utf-8")
            renderer=neural_voice.WarmVoiceRenderer()
            try:
                with patch.object(neural_voice,"ROOT",Path(folder)),patch.object(neural_voice,"env_python",return_value=Path(sys.executable)):
                    first=renderer.render("Hola","Dora","es")
                    self.assertFalse(renderer.reused)
                    child=renderer.process
                    second=renderer.render("Hello","Dora","en")
                    self.assertTrue(renderer.reused)
                    self.assertIs(renderer.process,child)
                    self.assertEqual(first.stdout,self.speech_wave())
                    self.assertEqual(second.stdout,first.stdout)
                    renderer.render("Hola","Claude","es")
                    self.assertFalse(renderer.reused)
                    self.assertIsNot(renderer.process,child)
                    self.assertIsNotNone(child.poll())
                    child=renderer.process
            finally:
                renderer.close()
            self.assertIsNone(renderer.process)
            self.assertIsNotNone(child.poll())

    def test_cached_fallback_replay_does_not_retry_dora(self):
        with tempfile.TemporaryDirectory() as folder:
            session=DesktopSession(Path(folder)/"mind.sqlite3",object(),object())
            try:
                session.audio_cache["key"]=("Hola","Claude","es")
                with patch("mia_desktop_session.speak_neural",return_value=True) as neural:
                    self.assertTrue(session.say({"text":"Hola","speak":True,"language":"es"}))
                    self.assertEqual(neural.call_args.args[1],"Claude")
                    self.assertEqual(neural.call_count,1)
            finally:
                session.close()

    def test_wave_visemes_follow_the_pcm_and_silence(self):
        self.assertEqual(wave_visemes(self.speech_wave()), [(0,0),(60,5),(120,1),(180,0)])

    def test_install_reuses_verified_asset_and_rejects_bad_replacement(self):
        class Download(io.BytesIO):
            def geturl(self):
                return "https://example.com/model"

        name = "test-voice.onnx"
        valid = b"known local model"
        bad = b"x" * len(valid)
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            target = base / name
            target.write_bytes(valid)
            manifest = {name: (len(valid), hashlib.sha256(valid).hexdigest())}
            with patch.object(neural_voice,"BASE",base), patch.object(neural_voice,"ASSET_INTEGRITY",manifest), patch.object(neural_voice,"urlopen") as urlopen:
                neural_voice.download(name,"https://example.com/model")
                urlopen.assert_not_called()
                target.write_bytes(bad)
                urlopen.return_value = Download(bad)
                with self.assertRaisesRegex(ValueError, "integrity check"):
                    neural_voice.download(name,"https://example.com/model")
                self.assertEqual(target.read_bytes(),bad)
                self.assertEqual(list(base.iterdir()),[target])
                urlopen.return_value = Download(valid)
                neural_voice.download(name,"https://example.com/model")
                self.assertEqual(target.read_bytes(),valid)

    def test_integrity_rechecks_same_metadata_and_size(self):
        # Reproduce Windows coarse/cached timestamps deterministically on every OS.
        valid = b"verified asset"
        bad = b"x" * len(valid)
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "asset.onnx"
            target.write_bytes(valid)
            unchanged = target.stat()
            manifest = {target.name: (len(valid), hashlib.sha256(valid).hexdigest())}
            with patch.object(neural_voice, "ASSET_INTEGRITY", manifest), patch.object(Path, "stat", return_value=unchanged):
                self.assertTrue(neural_voice.asset_matches(target, target.name))
                target.write_bytes(bad)
                self.assertFalse(neural_voice.asset_matches(target, target.name))
                target.write_bytes(valid)
                self.assertTrue(neural_voice.asset_matches(target, target.name))

    def test_installed_claude_backup_is_used_for_spanish_conversation_only(self):
        with tempfile.TemporaryDirectory() as folder:
            session = DesktopSession(Path(folder) / "mind.sqlite3", object(), object())
            reply = {"text":"Hola","speak":True,"language":"es"}
            try:
                with patch("mia_desktop_session.ready",return_value=True),patch("mia_desktop_session.speak_neural",side_effect=[None,True,None]) as neural,patch("mia_desktop_session.speak_local") as fallback:
                    self.assertTrue(session.say(reply))
                    self.assertEqual([call.args[1] for call in neural.call_args_list],["Dora","Claude"])
                    self.assertFalse(session.say(dict(reply,audition=True)))
                    self.assertEqual(neural.call_count,3)
                    fallback.assert_not_called()
            finally:
                session.close()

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

    def test_named_voice_previews_use_the_requested_engine_without_changing_conversation(self):
        with tempfile.TemporaryDirectory() as folder:
            session = DesktopSession(Path(folder) / "mind.sqlite3", object(), object())
            reply = {"text": "Hola", "speak": True, "language": "es", "audition": True}
            cache = {"key": ("Earlier reply", "Dora", "en")}
            session.audio_cache.update(cache)
            timings = {"Dora_synthesis_ms": 123.0}
            session.voice_timings.update(timings)
            try:
                with patch("mia_desktop_session.speak_neural", return_value=True) as neural, \
                        patch("mia_desktop_session.speak_local", return_value=True) as windows, \
                        patch("mia_desktop_session.prepare") as prepare:
                    self.assertTrue(session.say(dict(reply, audition_voice="Claude")))
                    self.assertEqual(neural.call_args.args, ("Hola", "Claude", "es"))
                    self.assertIsNone(neural.call_args.kwargs["cache"])
                    self.assertIsNone(neural.call_args.kwargs["timings"])
                    neural.return_value = None
                    self.assertFalse(session.say(dict(reply, audition_voice="Claude")))
                    self.assertIn("Claude", session.voice_notice)
                    windows.assert_not_called()

                    with self.assertRaisesRegex(ValueError, "supported by the voice preview"):
                        session.say(dict(reply, audition_voice="Claude", language="en"))
                    self.assertEqual(neural.call_count, 2)
                    self.assertTrue(session.say(dict(reply, audition_voice="Windows")))
                    windows.assert_called_once_with("Hola", "es")
                    prepare.assert_not_called()
                self.assertEqual(session.preferences()["voice"], "Dora")
                self.assertEqual(session.audio_cache, cache)
                self.assertEqual(session.voice_timings, timings)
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
