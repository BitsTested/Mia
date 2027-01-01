"""Profile-safe dated recall and pitch-preserving reply/replay regressions."""
from array import array
from datetime import date, datetime, time, timezone
from io import BytesIO
from math import pi, sin
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch
import wave

from mia_desktop_session import DesktopSession
from mia_lipsync import play_windows_faster
from mia_memory import dated_recall_request
from mia_neural_voice import play_prepared, wave_visemes
from mia_speech_rate import faster_wav


def tone_wav():
    samples = array("h",(round(9000*sin(2*pi*223*i/16000)) for i in range(16000)))
    data = BytesIO()
    with wave.open(data,"wb") as wav:
        wav.setparams((1,2,16000,0,"NONE","not compressed"))
        wav.writeframes(samples.tobytes())
    return data.getvalue()


class PlaybackTests(TestCase):
    def test_time_changes_at_fixed_sample_rate_and_fundamental(self):
        audio = tone_wav()
        self.assertIs(faster_wav(audio,1),audio)
        for rate in (1.5,2.0):
            with self.subTest(rate=rate), wave.open(BytesIO(faster_wav(audio,rate))) as wav:
                self.assertEqual(wav.getframerate(),16000)
                self.assertEqual(wav.getnframes(),round(16000/rate))
                pcm = array("h")
                pcm.frombytes(wav.readframes(wav.getnframes()))
            crossings = sum(a<=0<b for a,b in zip(pcm[1:],pcm[2:]))
            self.assertAlmostEqual(crossings*16000/len(pcm),223,delta=6)

    def test_stop_before_rate_preparation_and_while_playing(self):
        audio = tone_wav()
        prepared = {"key":("Example","Dora","en"),"audio":audio,"cues":wave_visemes(audio)}
        stop=Event()
        events=[]
        cache={}
        with patch("mia_neural_voice.play_audio") as playback:
            stop.set()
            self.assertTrue(play_prepared(prepared,rate=2,stop=stop,emit=events.append))
            playback.assert_not_called()
            stop.clear()
            def halt(wav, token):
                self.assertIs(token,stop)
                self.assertEqual(events,[{"wave_visemes":wave_visemes(wav)}])
                stop.set()
                return False
            playback.side_effect=halt
            self.assertTrue(play_prepared(prepared,rate=1.5,stop=stop,emit=events.append,cache=cache))
            playback.assert_called_once()
            self.assertEqual(cache,{})
        cancelled=iter((False,False,True))
        self.assertIsNone(faster_wav(audio,1.5,cancelled=lambda: next(cancelled)))

    def test_accelerated_windows_uses_pcm_and_stop_without_original_speaker(self):
        import base64
        rendered = subprocess.CompletedProcess([],0,stdout=base64.b64encode(tone_wav()))
        stop=Event()
        events=[]
        with (patch("mia_lipsync.sys.platform","win32"),
              patch("mia_neural_voice.run_cancellable",return_value=rendered) as prepare,
              patch("mia_neural_voice.play_audio",return_value=True) as audio):
            self.assertTrue(play_windows_faster("Sample","en",events.append,2.0,stop))
            self.assertIn(b'"prepare": true',prepare.call_args.args[1])
            with wave.open(BytesIO(audio.call_args.args[0])) as clip:
                self.assertEqual(clip.getnframes(),8000)
            self.assertTrue(events[0]["wave_visemes"])
            audio.reset_mock()
            prepare.return_value=None
            self.assertTrue(play_windows_faster("Sample","en",events.append,2.0,stop))
            audio.assert_not_called()

    def test_live_and_replay_use_current_profile_rate(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"local.sqlite3"
            session=DesktopSession(path,model=object(),speech=object())
            try:
                self.assertEqual(session.preferences()["speech_rate"],"1×")
                session.configure("en",True,None,speech_rate="2×")
                alt=session.create_profile("Synthetic B")["active"]
                self.assertEqual(session.preferences()["speech_rate"],"1×")
                session.configure("es",True,None,speech_rate="1.5×")
                with self.assertRaises(ValueError):
                    session.configure("es",True,None,speech_rate="3×")
            finally:
                session.close()
            session=DesktopSession(path,model=object(),speech=object())
            try:
                reply={"text":"A complete answer.","language":"en","speak":True}
                with patch("mia_desktop_session.speak_neural",return_value=True) as speak:
                    self.assertTrue(session.say(reply))
                    self.assertTrue(session.say(dict(reply)))
                    self.assertEqual([call.kwargs["rate"] for call in speak.call_args_list],[2.0,2.0])
                    session.switch_profile(alt)
                    self.assertTrue(session.say(reply))
                    self.assertEqual(speak.call_args.kwargs["rate"],1.5)
            finally:
                session.close()


class DatedRecallTests(TestCase):
    def test_local_dates_and_unfamiliar_bilingual_forms(self):
        today=date(2026,7,4)
        self.assertEqual(dated_recall_request("Could you remind me what I mentioned last Thursday?",today),
                         (date(2026,7,2),"en"))
        self.assertEqual(dated_recall_request("¿De qué te hablé el jueves pasado?",today),
                         (date(2026,7,2),"es"))
        self.assertEqual(dated_recall_request("¿Qué te conté hace 2 días?",today),(date(2026,7,2),"es"))
        self.assertEqual(dated_recall_request("What did I say on 2026-02-30?",today),(None,"en"))
        self.assertEqual(dated_recall_request("What did I say earlier today?",today),(today,"en"))
        self.assertEqual(dated_recall_request("¿Qué te comenté hoy temprano?",today),(today,"es"))
        self.assertIsNone(dated_recall_request("What did I say about last Thursday?",today))

    def test_saved_dates_restart_isolation_misses_explicit_recall_and_us_holiday(self):
        class Clock(datetime):
            @classmethod
            def now(cls,tz=None):
                return cls(2026,7,4,12,tzinfo=tz)

        with TemporaryDirectory() as temp, patch("mia_cognition.datetime",Clock):
            path=Path(temp)/"local.sqlite3"
            session=DesktopSession(path,model=object(),speech=object())
            try:
                def save_on(statement, day):
                    session.respond("/remember "+statement,lambda _:None)
                    instant=datetime.combine(day,time(hour=12)).astimezone(timezone.utc)
                    stamp=instant.strftime("%Y-%m-%d %H:%M:%S")
                    with session.mind.db:
                        session.mind.db.execute(
                            "UPDATE memory_metadata SET created_at=?,modified_at=? WHERE original_statement=?",
                            (stamp,stamp,statement))
                save_on("The puppet rehearsal uses a yellow backdrop.",date(2026,7,2))
                save_on("The weekend prop is a wooden star.",date(2026,7,3))
                alt=session.create_profile("Synthetic B")["active"]
                save_on("El ensayo usa un telón violeta.",date(2026,7,2))
            finally:
                session.close()
            session=DesktopSession(path,model=object(),speech=object())
            try:
                ask=lambda text: session.respond(text,lambda _:None)["text"]
                english=ask("Could you remind me what I mentioned last Thursday?")
                self.assertIn("yellow backdrop",english)
                self.assertNotIn("wooden star",english)
                self.assertIn("wooden star",ask("/recall wooden star"))
                self.assertIn("no saved entries",ask("What did I share last Monday?"))
                self.assertIn("Independence Day",ask("Is today a holiday?"))
                holiday = ask("What is the federal holiday on July 4, 2026?")
                self.assertIn("Independence Day (2026-07-04)", holiday)
                self.assertIn("observance: 2026-07-03", holiday)
                observed = ask("¿Qué feriado federal observado es el 31 de diciembre de 2021?")
                self.assertIn("Año Nuevo (2022-01-01)", observed)
                self.assertIn("Observancia federal: 2021-12-31", observed)
                self.assertIn("fecha válida", ask("¿Qué feriado es el 2026-02-30?"))
                session.switch_profile(alt)
                spanish=ask("¿De qué te hablé el jueves pasado?")
                self.assertIn("telón violeta",spanish)
                self.assertNotIn("yellow backdrop",spanish)
                self.assertIn("No tengo recuerdos guardados",ask("¿Qué te conté el 2026-07-03?"))
                self.assertIn("calendario personal",ask("¿Qué citas tengo hoy?"))
            finally:
                session.close()
