"""Native speech may overlap playback only after a complete approved answer."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
import wave

from mia_desktop_session import DesktopSession
import mia_neural_voice as neural

HEAD = "The tree blocks the sunlight and casts a shadow on the ground beside the little path."
TAIL = " The shadow moves as the sun crosses the sky."


def audio(sample):
    data = BytesIO()
    with wave.open(data, "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", ""))
        stream.writeframes(sample.to_bytes(2, "little") * 6400)
    return data.getvalue()


class NativeSpeechTests(TestCase):
    def setUp(self):
        home = self.enterContext(TemporaryDirectory())
        self.session = DesktopSession(Path(home)/"fixture.db", model=SimpleNamespace(native_rc=True))
        self.addCleanup(self.session.close)
        self.session.speech_stop = self.stop = Event()
        self.session.viseme_sink = self.sink = Mock()
        self.reply = dict(text=HEAD+TAIL, language="en", speak=True, model_status="responded",
                          replayable=True, inference_failure=None)
        self.first, self.tail = audio(800), audio(2400)
        self.enterContext(patch.object(neural.sys, "platform", "win32"))
        renderer = self.session.voice_renderer
        self.enterContext(patch.object(renderer, "is_verified_warm", return_value=True))
        self.render = self.enterContext(patch.object(renderer, "render", side_effect=self.generate))
        self.play = self.enterContext(patch.object(neural, "play_audio", return_value=True))

    def generate(self, text, *args, **kw):
        return SimpleNamespace(stdout=self.tail if text == TAIL else self.first, returncode=0)

    def test_overlap_is_ordered_replay_is_exact_and_faster_playback_uses_its_own_cues(self):
        started, release = Event(), Event()
        def render(text, *args, **kw):
            if text == TAIL:
                started.set()
                release.wait(5)
            return self.generate(text)
        def play(data, stop):
            if data == self.first:
                self.assertTrue(started.wait(3))
                release.set()
            return True
        self.render.side_effect = render
        self.play.side_effect = play
        ready = Mock()
        self.assertTrue(self.session.say(self.reply, ready))
        ready.assert_called_once()
        self.assertEqual([c.args[0] for c in self.render.call_args_list], [HEAD, TAIL])
        self.assertTrue(self.render.call_args_list[1].kwargs["warm_only"])
        self.assertTrue(self.session.say(self.reply))
        self.assertEqual([c.args[0] for c in self.play.call_args_list], [self.first, self.tail]*2)
        self.session.configure("auto", True, None, speech_rate="2×")
        self.assertTrue(self.session.say(self.reply))
        self.assertEqual(self.render.call_count, 2)
        waves = [c.args[0] for c in self.play.call_args_list]
        self.assertLess(len(waves[-1]), len(self.tail))
        self.assertEqual([c.args[0]["wave_visemes"] for c in self.sink.call_args_list
                          if "wave_visemes" in c.args[0]], [neural.wave_visemes(w) for w in waves])

    def test_stop_or_uncertain_first_playback_reaps_continuation_without_fallback(self):
        for stopping in (True, False):
            self.stop.clear()
            ended = Event()
            started = Event()
            def render(text, *args, **kw):
                if text == TAIL:
                    started.set()
                    for _ in range(1000):
                        if kw["cancelled"]():
                            ended.set()
                            break
                        self.stop.wait(.005)
                    return None
                return self.generate(text)
            def play(data, stop):
                self.assertTrue(started.wait(3))
                if stopping:
                    stop.set()
                    return False
                raise OSError("uncertain")
            self.play.reset_mock()
            self.play.side_effect = play
            self.render.side_effect = render
            self.assertEqual(self.session.say(self.reply), stopping)
            self.assertTrue(ended.is_set())
            self.assertFalse(self.session.audio_cache)
            self.play.assert_called_once()

    def test_failed_continuation_recovers_only_unspoken_text(self):
        self.render.side_effect = [self.generate(HEAD), None, self.generate(TAIL)]
        self.assertTrue(self.session.say(self.reply))
        self.assertEqual([c.args[0] for c in self.render.call_args_list], [HEAD, TAIL, TAIL])
        self.assertEqual([c.args[0] for c in self.play.call_args_list], [self.first, self.tail])

    def test_failed_first_render_falls_back_once_with_the_entire_reply(self):
        self.render.side_effect = [None, self.generate(HEAD)]
        self.assertTrue(self.session.say(dict(self.reply, language="es")))
        self.assertEqual([c.args for c in self.render.call_args_list],
                         [(HEAD, "Dora", "es"), (HEAD+TAIL, "Claude", "es")])
        self.play.assert_called_once()

    def test_replayed_whole_clip_does_not_block_next_typed_or_confirmed_reply(self):
        from mia_voice import Transcript
        prompt = "Why does a tree cast a shadow?"
        self.session.model.answer = Mock(return_value=HEAD+TAIL)
        for confirmed in (False, True):
            self.render.reset_mock()
            short = dict(self.reply, text="You're welcome.")
            self.assertTrue(self.session.say(short))
            self.assertTrue(self.session.say(short))
            self.render.assert_called_once()
            self.assertIn("key", self.session.audio_cache)
            if confirmed:
                self.session.pending = (Transcript(prompt, "en", .99), prompt)
                result = self.session.confirm(prompt, Mock())
            else:
                result = self.session.respond(prompt, Mock())
            self.assertFalse(self.session.audio_cache)
            self.assertTrue(self.session.say(dict(result, replayable=True)))
            self.assertEqual([c.args[0] for c in self.render.call_args_list[1:]], [HEAD, TAIL])

    def test_suppression_and_conventional_paths_stay_intact(self):
        self.assertTrue(self.session.say(dict(self.reply, speak=False, replayable=False)))
        self.render.assert_not_called()
        for changes in (dict(text=HEAD), dict(text=HEAD+" *"+TAIL), dict(audition=True),
                        dict(replayable=False), dict(model_status="unchecked")):
            self.session.audio_cache.clear()
            self.render.reset_mock()
            reply = dict(self.reply, **changes)
            self.assertTrue(self.session.say(reply))
            self.render.assert_called_once()
            self.assertEqual(self.render.call_args.args[0], reply["text"])
        self.session.model.native_rc = False
        self.session.audio_cache.clear()
        self.render.reset_mock()
        self.assertTrue(self.session.say(self.reply))
        self.render.assert_called_once()

    def test_verified_prose_group_finds_a_balanced_boundary_without_changing_text(self):
        examples = (
            ("I'm doing well, thanks for asking.", " How is your morning going?"),
            ("El viento ayuda a secar la ropa y mantiene el aire en movimiento cerca de las prendas húmedas."
             " Deja espacio entre ellas.", " El aire pasará mejor y tardarán menos tiempo en secarse en un cuarto con buena ventilación."),
            ("You should ask for the address of Dr. Rivera before leaving.", " He works at two different locations."),
        )
        for head, tail in examples:
            with self.subTest(head=head):
                self.render.reset_mock()
                self.assertTrue(self.session.say(dict(self.reply, text=head+tail)))
                self.assertEqual([call.args[0] for call in self.render.call_args_list], [head, tail])

    def test_native_recognition_defaults_to_english_until_explicitly_configured(self):
        session = self.session
        self.assertEqual(session.preferences()["language"], "en")
        session.configure("auto", False, None)
        session.choose_voice("Dora", False, Mock(), regional=True)
        self.assertEqual(session.preferences()["language"], "auto")
        other = session.create_profile("Example")["active"]
        self.assertEqual(session.preferences()["language"], "en")
        session.configure("es", False, None)
        session.switch_profile("owner")
        self.assertEqual(session.preferences()["language"], "auto")
        session.switch_profile(other)
        self.assertEqual(session.preferences()["language"], "es")

    def test_abbreviation_structured_output_small_tail_or_draft_never_create_short_groups(self):
        from mia_stream_speech import early_group
        ordinary = "Thanks for letting me know today."
        self.assertIsNone(early_group(ordinary+" What should we cook tonight?"))
        for text in ("We need to get in touch with Dr. Ruiz for the travel dates.",
                     "We should be visiting the U.S. office some time next month.",
                     ordinary+" That helps.",
                     ordinary+" Another sentence that is much longer than the first.",
                     ordinary+" *A list in the next sentence.*"):
            with self.subTest(text=text):
                self.assertIsNone(early_group(text, verified=True))

    def test_implicit_legacy_auto_survives_switch_and_restart(self):
        home = self.enterContext(TemporaryDirectory())
        path = Path(home)/"legacy.db"
        old = DesktopSession(path, model=SimpleNamespace(native_rc=False))
        self.assertEqual(old.preferences()["language"], "auto")
        key = old.create_profile("Legacy")["active"]
        old.close()
        for _ in range(2):
            current = DesktopSession(path, model=SimpleNamespace(native_rc=True))
            try:
                self.assertEqual(current.preferences()["language"], "auto")
                current.switch_profile(key)
                self.assertEqual(current.preferences()["language"], "auto")
                self.assertIsNone(current.mind.db.execute(
                    "SELECT value FROM desktop_preferences WHERE key='language'").fetchone())
            finally:
                current.close()

    def test_new_recognition_default_persists_and_never_executes_an_unconfirmed_draft(self):
        from mia_voice import Transcript
        home = self.enterContext(TemporaryDirectory())
        path = Path(home)/"fresh.db"
        model = SimpleNamespace(native_rc=True, answer=Mock(), repair_transcript=Mock())
        first = DesktopSession(path, model=model, review_first=True)
        first.close()
        speech = SimpleNamespace(model=object(), record=Mock(return_value=object()),
                                 transcribe=Mock(return_value=Transcript("Don't cancel the ride.", "en", .91)))
        second = DesktopSession(path, model=model, speech=speech, review_first=True)
        try:
            draft = second.listen(Mock())
            self.assertEqual(speech.transcribe.call_args.args[1], "en")
            self.assertEqual(draft["original"], "Don't cancel the ride.")
            second.discard()
            self.assertFalse(second.mind.session_turns)
            model.answer.assert_not_called()
            model.repair_transcript.assert_not_called()
        finally:
            second.close()
