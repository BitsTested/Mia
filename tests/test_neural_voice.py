import tempfile
import sys
import io
import hashlib
import struct
import subprocess
import wave
from threading import Event
from types import SimpleNamespace
from mia_neural_voice import play_audio
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import mia_neural_voice as neural_voice
from mia_neural_voice import selected_engine, speak_neural, wave_visemes
from mia_neural_voice import CLAUDE_ENGLISH_PREVIEW, CLAUDE_ENGLISH_PREVIEW_TEXT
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
        with patch.dict(sys.modules,{"winsound":module}), patch("mia_neural_voice.sys.platform","win32"):
            play_audio(b"test-wave")
        player.assert_called_once_with(b"test-wave",6)

    def test_language_routing(self):
        self.assertEqual(selected_engine("Dora","es"),"Dora")
        self.assertEqual(selected_engine("Dora","en"),"Dora")
        self.assertEqual(selected_engine("Claude","es"),"Claude")
        self.assertEqual(selected_engine("Claude","en"),"Dora")
        self.assertEqual(selected_engine("Claude","en",regional=True),"Claude")
        self.assertEqual(selected_engine("Claude","mixed",regional=True),"Claude")
        self.assertEqual(selected_engine("Windows","en"),"Windows")

    def test_linux_playback_feeds_raw_pcm_to_pipewire_and_wav_to_alsa(self):
        audio = self.speech_wave()
        with patch("mia_neural_voice.sys.platform","linux"), patch("mia_neural_voice.linux_player") as player, \
                patch("mia_neural_voice.subprocess.run") as run:
            player.return_value = "/usr/bin/pw-play"
            play_audio(audio)
            self.assertEqual(run.call_args.args[0],
                ["/usr/bin/pw-play","--raw","--rate","8000","--channels","1","--format","s16","-"])
            with wave.open(io.BytesIO(audio),"rb") as wav:
                self.assertEqual(run.call_args.kwargs["input"],wav.readframes(wav.getnframes()))
            player.return_value = "/usr/bin/aplay"
            play_audio(audio)
            self.assertEqual(run.call_args.args[0],["/usr/bin/aplay","-q","-t","wav"])
            self.assertEqual(run.call_args.kwargs["input"],audio)
            run.side_effect = subprocess.CalledProcessError(1,["aplay"])
            with self.assertRaises(OSError):
                play_audio(audio)

    def test_regional_cache_never_replays_the_installed_pronunciation(self):
        audio = self.speech_wave()
        renderer = Mock()
        renderer.render.return_value = Mock(returncode=0,stdout=audio)
        cache = {"key": ("Hola","Dora","es"), "audio":b"old", "cues":[]}
        with patch("mia_neural_voice.sys.platform","win32"), patch("mia_neural_voice.ready",return_value=True), \
                patch("mia_neural_voice.play_audio"):
            self.assertTrue(speak_neural("Hola","Dora","es",regional=True,cache=cache,renderer=renderer))
            renderer.render.assert_called_once_with("Hola","Dora","es",regional=True)
            self.assertEqual(cache["key"],("Hola","Dora","es","regional"))
            self.assertTrue(speak_neural("Hola","Dora","es",regional=True,cache=cache,renderer=renderer))
            renderer.render.assert_called_once()

    def test_mixed_phonemization_uses_same_voice_for_each_annotated_phrase(self):
        mock = Mock(side_effect=["epa,", "aɪm ɹɛdi.", "bamos a empesaɾ."])
        engine = SimpleNamespace(tokenizer=SimpleNamespace(phonemize=mock))
        groups = neural_voice.regional_phonemes(engine,"Dora",neural_voice.REGIONAL_MIXED_TEXT,"mixed")
        self.assertEqual([params.kwargs["lang"] for params in mock.call_args_list],["es-419","en-us","es-419"])
        self.assertEqual(groups,["epa,","aɪm ɾɛdi.","bamos a empesaɾ."])
        with self.assertRaisesRegex(ValueError,"annotated audition"):
            speak_neural("Arbitrary mixed text","Claude","mixed",regional=True)

    def test_venezuelan_coda_candidate_is_bounded(self):
        from mia_venezuelan_accent import venezuelan_spanish_phones as adapt
        self.assertEqual(adapt("estˈoj listo, las kasas, kasa, sˈola"), "ehtˈoj lihto, lah kasas, kasa, sˈola")
        self.assertEqual(adapt("estˈoj", {"s": 1}), "estˈoj")
        self.assertEqual(adapt("estˈoj", {"s": 1, "h": 2}), "ehtˈoj")
        self.assertEqual(adapt("as a persona"), "as a persona")

    def test_caracas_contextual_pronunciation_preserves_boundaries(self):
        from mia_venezuelan_accent import venezuelan_spanish_phones as adapt
        self.assertEqual(adapt("esˈtamos ˈlistos."),"ehˈtamoh ˈlihtos.")
        self.assertEqual(adapt("ˈlas ˈkasas; las ˈolas."),"ˈlah ˈkasas; las ˈolas.")
        self.assertEqual(adapt("bjen, ˈpan. ˈkon ˈel ˈpan de ˈoj"),"bjeŋ, ˈpaŋ. ˈkon ˈel ˈpan de ˈoj")
        self.assertEqual(adapt("as a, sˈola, kasa, aɲo"),"as a, sˈola, kasa, aɲo")
        self.assertEqual(adapt("estˈoj bjen.", {"s":1,"n":2}),"estˈoj bjen.")
        self.assertEqual(adapt("estˈoj bjen.", {"h":1}),"ehtˈoj bjen.")
        self.assertEqual(adapt("estˈoj bjen.", {"ŋ":1}),"estˈoj bjeŋ.")

    def test_both_voice_engines_use_supported_caracas_phones(self):
        phones="estˈoj bjen. las ˈkasas"
        dora=SimpleNamespace(tokenizer=SimpleNamespace(phonemize=Mock(return_value=phones),vocab={"h":1,"ŋ":2}))
        claude=SimpleNamespace(phonemize=Mock(return_value=[list(phones)]),
                               config=SimpleNamespace(phoneme_id_map={"h":[1],"ŋ":[2]}))
        expected=["ehtˈoj bjeŋ. lah ˈkasas"]
        self.assertEqual(neural_voice.regional_phonemes(dora,"Dora","Estoy bien. Las casas","es"),expected)
        self.assertEqual(neural_voice.regional_phonemes(claude,"Claude","Estoy bien. Las casas","es"),expected)
        dora.tokenizer.vocab={"s":1,"n":2}
        self.assertEqual(neural_voice.regional_phonemes(dora,"Dora","Estoy bien. Las casas","es"),[phones])

    def test_english_accent_profiles_preserve_independent_articulation(self):
        phones="ɹˈɛdi æt wˈɜːk"
        self.assertEqual(neural_voice.regional_english_phones(phones,"Dora"),"ɾˈɛdi at wˈeɾk")
        self.assertEqual(neural_voice.regional_english_phones(phones,"Claude"),"ɹˈɛdi at wˈeɾk")

    def test_strong_venezuelan_english_preserves_critical_boundaries(self):
        from mia_venezuelan_accent import venezuelan_english_phones as adapt
        phones="stˈɑɹt, skˈɪp, ɡˈʊd, kæn. aɪm aʊt, nˈaɪn, ˈsɪks."
        self.assertEqual(adapt(phones),"estˈɑɹt, eskˈip, ɡˈud, kaŋ. aɪm aʊt, nˈaɪŋ, ˈsiks.")
        self.assertEqual(adapt("stˈɑɹt, ɪ ʊ æ n.",{"e"}),"estˈɑɹt, ɪ ʊ æ n.")
        self.assertEqual(adapt(phones,set()),phones)
        self.assertEqual(adapt("kænt. stˈɑp. nˈoʊ."),"kant. estˈɑp. nˈoʊ.")
        self.assertEqual(adapt("ˈspik"),"eˈspik")
        self.assertEqual(adapt("ɪː ʊː aɪ aʊ"),"ɪː ʊː aɪ aʊ")

    def test_both_engines_project_strong_english_and_keep_identity(self):
        phones="skˈɪp, ɹˈɛdi, kæn."
        dora=SimpleNamespace(tokenizer=SimpleNamespace(phonemize=Mock(return_value=phones),vocab=dict.fromkeys("eski p,ɾˈɛdaŋ.")))
        config=SimpleNamespace(espeak_voice="es-419",phoneme_id_map=dict.fromkeys("eski p,ɹˈɛdaŋ."))
        claude=SimpleNamespace(config=config,phonemize=Mock(return_value=[list(phones)]))
        self.assertEqual(neural_voice.regional_phonemes(dora,"Dora","Skip, ready, can.","en"),["eskˈip, ɾˈɛdi, kaŋ."])
        self.assertEqual(neural_voice.regional_phonemes(claude,"Claude","Skip, ready, can.","en"),["eskˈip, ɹˈɛdi, kaŋ."])
        self.assertEqual(config.espeak_voice,"es-419")
        dora.tokenizer.phonemize.assert_called_once_with("Skip, ready, can.",lang="en-us")

    def test_claude_mixed_previews_keep_curated_stress_on_the_short_switch(self):
        phonemize = Mock(side_effect=[[list("ˈepa,")],[list("bˈamos a empesˈaɾ.")]])
        engine = SimpleNamespace(phonemize=phonemize)
        groups = neural_voice.regional_phonemes(engine,"Claude",neural_voice.REGIONAL_MIXED_TEXT,"mixed")
        self.assertEqual(groups,["ˈepa,","ˈaɪm ɹˈɛdi.","bˈamos a empesˈaɾ."])
        self.assertEqual([call.args[0] for call in phonemize.call_args_list],["Epa,","Vamos a empezar."])

    def test_named_claude_preview_bypasses_dora_only_for_the_fixed_audition(self):
        audio = self.speech_wave()
        renderer = Mock()
        renderer.render.return_value = Mock(returncode=0, stdout=audio)
        saved = {"key": (CLAUDE_ENGLISH_PREVIEW_TEXT, "Claude", "en"), "audio": b"existing replay"}
        cache = dict(saved)
        with patch("mia_neural_voice.sys.platform", "win32"), \
                patch("mia_neural_voice.ready", return_value=True) as ready, \
                patch("mia_neural_voice.play_audio") as play:
            self.assertTrue(speak_neural(CLAUDE_ENGLISH_PREVIEW_TEXT, "Claude", "en", renderer=renderer,
                                         preview=CLAUDE_ENGLISH_PREVIEW, cache=cache))
            self.assertEqual(cache, saved)
            ready.assert_called_once_with("Claude")
            renderer.render.assert_called_once_with(CLAUDE_ENGLISH_PREVIEW_TEXT, "Claude", "en",
                                                      preview=CLAUDE_ENGLISH_PREVIEW)
            play.assert_called_once_with(audio)
            self.assertTrue(speak_neural(CLAUDE_ENGLISH_PREVIEW_TEXT, "Claude", "en", renderer=renderer))
            renderer.render.assert_called_with(CLAUDE_ENGLISH_PREVIEW_TEXT, "Dora", "en")

    def test_named_preview_rejects_other_text_routes_and_preview_names_before_startup(self):
        for text, voice, lang, name in (
            ("Read my chat history.", "Claude", "en", CLAUDE_ENGLISH_PREVIEW),
            (CLAUDE_ENGLISH_PREVIEW_TEXT, "Dora", "en", CLAUDE_ENGLISH_PREVIEW),
            (CLAUDE_ENGLISH_PREVIEW_TEXT, "Claude", "es", CLAUDE_ENGLISH_PREVIEW),
            (CLAUDE_ENGLISH_PREVIEW_TEXT, "Claude", "en", "other"),
        ):
            with self.subTest(voice=voice, lang=lang, name=name), patch("mia_neural_voice.ready") as ready, \
                    patch("mia_neural_voice.subprocess.Popen") as launch:
                with self.assertRaises(ValueError):
                    speak_neural(text, voice, lang, preview=name)
                with self.assertRaises(ValueError):
                    neural_voice.WarmVoiceRenderer().render(text, voice, lang, preview=name)
                with self.assertRaises(ValueError):
                    neural_voice.synthesize(text, voice, lang, preview=name)
                ready.assert_not_called()
                launch.assert_not_called()

    def test_named_preview_projects_approved_phoneme_groups_and_restores_spanish(self):
        original = ["ɡˈʊd mˈɔːɹnɪŋ.", "hˌaʊ ɑːɹ juː fˈiːlɪŋ tədˈeɪ?", "aɪm ɹˈɛdi wɛnˌɛvɚ juː ɑːɹ."]
        expected = ["ɡˈʊd mˈɔːɾnɪŋ.", "hˌaʊ ɑːɾ juː fˈiːlɪŋ tədˈeɪ?", "aɪm ɾˈedi wenˌeβeɾ juː ɑːɾ."]
        config = SimpleNamespace(espeak_voice="es-419", phoneme_id_map=dict.fromkeys("".join(expected)))
        engine = SimpleNamespace(config=config)

        def phonemize(text):
            self.assertEqual(config.espeak_voice, "en-us")
            self.assertEqual(text, CLAUDE_ENGLISH_PREVIEW_TEXT)
            return [list(group) for group in original] + [[]]

        engine.phonemize = phonemize
        self.assertEqual(neural_voice.claude_preview_phonemes(engine, CLAUDE_ENGLISH_PREVIEW_TEXT), expected)
        self.assertEqual(config.espeak_voice, "es-419")
        del config.phoneme_id_map["β"]
        with self.assertRaisesRegex(ValueError, "Unsupported phonemes"):
            neural_voice.claude_preview_phonemes(engine, CLAUDE_ENGLISH_PREVIEW_TEXT)
        self.assertEqual(config.espeak_voice, "es-419")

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

    def test_stop_before_synthesis_or_during_playback_never_falls_back(self):
        from threading import Event
        stop=Event()
        cache={}
        stop.set()
        with patch("mia_neural_voice.render_audio") as render:
            self.assertTrue(speak_neural("Hola","Dora","es",stop=stop))
            render.assert_not_called()
        stop.clear()
        audio=self.speech_wave()
        def interrupted(wav,signal):
            self.assertIs(signal,stop)
            stop.set()
            return False
        with patch("mia_neural_voice.sys.platform","win32"),patch("mia_neural_voice.ready",return_value=True),patch("mia_neural_voice.render_audio",return_value=Mock(returncode=0,stdout=audio)),patch("mia_neural_voice.play_audio",side_effect=interrupted):
            self.assertTrue(speak_neural("Hola","Dora","es",cache=cache,stop=stop))
            self.assertEqual(cache,{})
        self.assertFalse(play_audio(audio,stop))

    def test_warm_renderer_reuses_real_child_and_switches_engine(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"mia_neural_voice.py"
            # Real subprocess transport, synthetic PCM. Actual neural synthesis
            # is validated separately using installed models.
            expected = {"text":CLAUDE_ENGLISH_PREVIEW_TEXT, "language":"en", "preview":CLAUDE_ENGLISH_PREVIEW}
            path.write_text(
                "import sys, json, struct\n"
                f"expected = {expected!r}\n"
                "for line in sys.stdin.buffer:\n"
                "    request = json.loads(line)\n"
                "    if request['text'] == expected['text']:\n"
                "        assert request == expected and sys.argv[2] == 'Claude'\n"
                "    else:\n"
                "        assert set(request) == {'text', 'language'}\n"
                f"    data = {self.speech_wave()!r}\n"
                "    sys.stdout.buffer.write(struct.pack('<I', len(data)) + data)\n"
                "    sys.stdout.buffer.flush()\n",
                encoding="utf-8",
            )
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
                    audition=renderer.render(CLAUDE_ENGLISH_PREVIEW_TEXT,"Claude","en",preview=CLAUDE_ENGLISH_PREVIEW)
                    self.assertTrue(renderer.reused)
                    self.assertIs(renderer.process,child)
                    self.assertEqual(audition.stdout,self.speech_wave())
            finally:
                renderer.close()
            self.assertIsNone(renderer.process)
            self.assertIsNotNone(child.poll())

    def test_cancelled_warm_preparation_releases_child_and_can_render_again(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "mia_neural_voice.py"
            marker = Path(folder) / "rendering"
            script.write_text(
                "import json, struct, sys, time\n"
                "from pathlib import Path\n"
                "for line in sys.stdin.buffer:\n"
                "    if json.loads(line)['text'] == 'Cancelled':\n"
                f"        Path({str(marker)!r}).touch()\n"
                "        time.sleep(15)\n"
                f"    audio = {self.speech_wave()!r}\n"
                "    sys.stdout.buffer.write(struct.pack('<I', len(audio)) + audio)\n"
                "    sys.stdout.buffer.flush()\n",
                encoding="utf-8",
            )
            renderer = neural_voice.WarmVoiceRenderer()
            with patch.object(neural_voice,"ROOT",Path(folder)), \
                    patch.object(neural_voice,"env_python",return_value=Path(sys.executable)):
                try:
                    self.assertNotEqual(renderer.render("Cold","Dora","en",warm_only=True).returncode,0)
                    self.assertIsNone(renderer.process)
                    self.assertEqual(renderer.render("First","Dora","en").returncode,0)
                    child = renderer.process
                    cancelled = renderer.render("Cancelled","Dora","en",warm_only=True,cancelled=marker.exists)
                    self.assertNotEqual(cancelled.returncode,0)
                    self.assertTrue(marker.exists())
                    self.assertIsNotNone(child.poll())
                    self.assertEqual(renderer.render("Next","Dora","en").stdout,self.speech_wave())
                finally:
                    renderer.close()

    def test_stop_during_conventional_synthesis_cancels_cold_and_warm_children(self):
        audio = self.speech_wave()
        for route in ("cold", "warm", "standalone"):
            with self.subTest(route=route), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                started = root / "rendering"
                finished = root / "finished"
                (root / "mia_neural_voice.py").write_text(
                    "import json, struct, sys, time\n"
                    "from pathlib import Path\n"
                    "def render(request):\n"
                    "    if json.loads(request)['text'] == 'Cancelled':\n"
                    f"        Path({str(started)!r}).touch()\n"
                    "        time.sleep(2)\n"
                    f"        Path({str(finished)!r}).touch()\n"
                    f"    return {audio!r}\n"
                    "if sys.argv[1] == 'serve':\n"
                    "    for line in sys.stdin.buffer:\n"
                    "        audio = render(line)\n"
                    "        sys.stdout.buffer.write(struct.pack('<I', len(audio)) + audio)\n"
                    "        sys.stdout.buffer.flush()\n"
                    "else:\n"
                    "    sys.stdout.buffer.write(render(sys.stdin.buffer.read()))\n",
                    encoding="utf-8",
                )

                class StopDuringSynthesis(Event):
                    def is_set(self):
                        if started.exists():
                            self.set()
                        return super().is_set()

                stop = StopDuringSynthesis()
                session = DesktopSession(root / "test.sqlite3",object(),object())
                session.set_regional_voice(False)
                session.speech_stop = stop
                session.viseme_sink = Mock()
                on_ready = Mock()
                processes = []

                def speak(text):
                    if route == "standalone":
                        return speak_neural(text,"Dora","es",stop=stop,cache=session.audio_cache,
                                            on_ready=on_ready,emit=session.viseme_sink)
                    return session.say({"text":text,"language":"es","speak":True},on_ready)

                launch = subprocess.Popen
                def record_child(*args, **kwargs):
                    child = launch(*args, **kwargs)
                    processes.append(child)
                    return child

                try:
                    with patch.object(neural_voice,"ROOT",root), \
                            patch.object(neural_voice,"env_python",return_value=Path(sys.executable)), \
                            patch.object(neural_voice.sys,"platform","win32"), \
                            patch.object(neural_voice,"ready",return_value=True) as ready, \
                            patch.object(neural_voice,"play_audio",return_value=True) as play, \
                            patch.object(subprocess,"Popen",side_effect=record_child), \
                            patch("mia_lipsync.speak_with_visemes") as windows:
                        if route == "warm":
                            self.assertTrue(speak("First"))
                            self.assertEqual([call.args[0] for call in ready.call_args_list],["Dora"])
                        prior_cache = dict(session.audio_cache)
                        play.reset_mock()
                        on_ready.reset_mock()
                        session.viseme_sink.reset_mock()
                        ready.reset_mock()

                        self.assertTrue(speak("Cancelled"))
                        self.assertTrue(started.is_file())
                        self.assertTrue(stop.is_set())
                        self.assertFalse(finished.exists())
                        self.assertEqual(len(processes),1)
                        self.assertIsNotNone(processes[0].poll())
                        self.assertIsNone(session.voice_renderer.process)
                        self.assertEqual(session.audio_cache,prior_cache)
                        self.assertIsNone(session.voice_notice)
                        self.assertEqual([call.args[0] for call in ready.call_args_list],[] if route=="warm" else ["Dora"])
                        for callback in (play,on_ready,session.viseme_sink,windows):
                            callback.assert_not_called()

                        started.unlink()
                        stop.clear()
                        ready.reset_mock()
                        self.assertTrue(speak("Next"))
                        self.assertEqual(len(processes),2)
                        self.assertEqual([call.args[0] for call in ready.call_args_list],["Dora"])
                        play.assert_called_once_with(audio,stop)
                        on_ready.assert_called_once_with()
                        session.viseme_sink.assert_called_once()
                        self.assertEqual(session.audio_cache["key"],("Next","Dora","es"))
                finally:
                    session.close()

    def test_cached_fallback_replay_does_not_retry_dora(self):
        with tempfile.TemporaryDirectory() as folder:
            session=DesktopSession(Path(folder)/"mind.sqlite3",object(),object())
            try:
                session.audio_cache["key"]=("Hola","Claude","es","regional")
                with patch("mia_desktop_session.speak_neural",return_value=True) as neural:
                    self.assertTrue(session.say({"text":"Hola","speak":True,"language":"es"}))
                    self.assertEqual(neural.call_args.args[1],"Claude")
                    self.assertEqual(neural.call_count,1)
            finally:
                session.close()

    def test_wave_visemes_follow_the_pcm_and_silence(self):
        self.assertEqual(wave_visemes(self.speech_wave()), [(0,0),(60,5),(120,1),(180,0)])

    def test_stop_during_voice_asset_check_skips_synthesis_and_fallback(self):
        for engine in ("Dora", "Claude"):
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                name = "synthetic.onnx"
                data = b"\x01" * (3 * 1024 * 1024)
                (root / name).write_bytes(data)
                (root / f"{engine}.ready").touch()
                manifest = {name: (len(data), hashlib.sha256(data).hexdigest())}
                hasher = hashlib.sha256()
                digest = Mock(wraps=hasher)
                stop = Event()

                def stop_after_chunk(chunk):
                    hasher.update(chunk)
                    stop.set()

                digest.update.side_effect = stop_after_chunk
                session = DesktopSession(root / "test.sqlite3", object(), object())
                session.speech_stop = stop
                session.viseme_sink = Mock()
                on_ready = Mock()
                try:
                    with patch.object(neural_voice,"BASE",root), \
                            patch.object(neural_voice,"ASSETS",{"Dora":((name, ""),),"Claude":((name, ""),)}), \
                            patch.object(neural_voice,"ASSET_INTEGRITY",manifest), \
                            patch.object(neural_voice,"env_python",return_value=Path(sys.executable)), \
                            patch.object(neural_voice.sys,"platform","win32"), \
                            patch.object(hashlib,"sha256",return_value=digest), \
                            patch.object(session.voice_renderer,"render") as render, \
                            patch("mia_lipsync.speak_with_visemes") as windows:
                        self.assertTrue(session.say({"text":"Hola","language":"es","speak":True},on_ready))
                    digest.update.assert_called_once()
                    for callback in (render, windows, on_ready, session.viseme_sink):
                        callback.assert_not_called()
                    self.assertIsNone(session.voice_notice)
                    self.assertFalse(session.audio_cache)
                finally:
                    session.close()

    def test_stop_during_wave_analysis_abandons_pending_visemes(self):
        stop = Event()
        audio = self.speech_wave()
        sqrt = neural_voice.sqrt
        on_ready, emit = Mock(), Mock()

        def stop_after_window(value):
            stop.set()
            return sqrt(value)

        with patch.object(neural_voice.sys,"platform","win32"), \
                patch.object(neural_voice,"ready",return_value=True), \
                patch.object(neural_voice,"render_audio",return_value=Mock(returncode=0,stdout=audio)), \
                patch.object(neural_voice,"sqrt",side_effect=stop_after_window) as analyze, \
                patch.object(neural_voice,"play_audio") as play:
            self.assertTrue(speak_neural("Hola","Dora","es",stop=stop,emit=emit,on_ready=on_ready))
        analyze.assert_called_once()
        for callback in (on_ready, emit, play):
            callback.assert_not_called()

    def test_stop_at_playback_ready_does_not_emit_visemes_or_start_audio(self):
        stop = Event()
        audio = self.speech_wave()
        prepared = {"key":("Hola","Dora","es"),"audio":audio,"cues":wave_visemes(audio)}
        cache, emit = {}, Mock()
        with patch.object(neural_voice,"play_audio") as play:
            self.assertTrue(neural_voice.play_prepared(prepared,stop=stop,on_ready=stop.set,emit=emit,cache=cache))
        emit.assert_not_called()
        play.assert_not_called()
        self.assertFalse(cache)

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
                    self.assertTrue(all(call.kwargs["regional"] for call in neural.call_args_list))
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
