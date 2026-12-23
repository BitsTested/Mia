"""Hosted CPU synthesis from synthetic accepted prose. No playback or neural chat."""
import hashlib
import io
import json
import resource
import sys
from threading import Event
from time import perf_counter
import wave

from cognitive_lab.engine import Completion
from cognitive_lab.monitor import Monitor
from cognitive_lab.speech import avatar_cue, prepared_parts
from cognitive_lab.trial import respond
from cognitive_lab.workspace import Workspace
import mia_neural_voice as tts


def ms(t):
    return round((perf_counter()-t)*1000,3)


class Synthetic:
    def __init__(self, reply):
        self.reply = reply

    def generate(self, *args):
        return Completion(self.reply, {"calls":0,"done_reason":"stop"})


def main(voice):
    sys.addaudithook(tts.prohibit_network)
    t = perf_counter()
    if not tts.ready(voice):
        raise RuntimeError("Missing verified voice")
    verify = ms(t)
    t = perf_counter()
    engines = {voice:tts.load_engine(voice,threads=1)}
    load = ms(t)
    stop = Event()

    def render(text, language, *, cancelled):
        t = perf_counter()
        wave_bytes = tts.synthesize(text,voice,language,engines=engines)
        synthesis = ms(t)
        if cancelled():
            return None
        cues = tts.wave_visemes(wave_bytes, cancelled=cancelled)
        if not cues:
            return None
        return dict(audio=wave_bytes,cues=cues,synthesis_ms=synthesis,total_ms=ms(t))

    for lang, q, replies in [
        ("en","How should I store a book?",[
            "Keep the book dry. A cool shelf away from sunlight helps protect the cover.",
            "Try a cloth bag. It can keep dust off the cover while you travel."]),
        ("es","¿Dónde guardo el libro?",[
            "Busca lugares secos. La sombra ayuda a proteger la cubierta del libro.",
            "Usa bolsas de tela. Así evitas que la portada se llene de polvo durante el viaje."])
    ]:
        if lang=="en" and voice=="Claude":
            continue
        for i, reply in enumerate(replies):
            result = respond(Synthetic(reply),Workspace(phase2=True),None,Monitor(),q,stop)
            assert result.answer==reply and result.metrics["audit"]["language"] == lang
            for split in (bool(i), not bool(i)):
                start = perf_counter()
                timings = []
                parts = []
                for item in prepared_parts(result,render,cancelled=stop.is_set,split=split):
                    timings.append(ms(start))
                    parts.append(item)
                assert len(parts)==1+int(split)
                records = []
                for item in parts:
                    speeds = []
                    for rate in (1,1.5,2):
                        t = perf_counter()
                        prepared = tts.retime_prepared(item,rate,cancelled=stop.is_set)
                        duration = ms(t)
                        cues = prepared["cues"]
                        with wave.open(io.BytesIO(prepared["audio"])) as wav:
                            length = round(1000*wav.getnframes()/wav.getframerate(),3)
                        assert all(avatar_cue("speaking",played_ms=x,visemes=cues)["mouth"]==y for x,y in cues)
                        assert all(avatar_cue("idle",played_ms=x,visemes=cues)["mouth"]==0 for x,y in cues)
                        speeds.append(dict(rate=rate,cues=len(cues),retime_ms=duration,pcm_ms=length,
                                           sha256=hashlib.sha256(prepared["audio"]).hexdigest()))
                    records.append(dict(synthesis_ms=item["synthesis_ms"],ready_ms=item["total_ms"],speeds=speeds))
                print(json.dumps(dict(voice=voice,language=lang,text=reply,split=split,
                    verify_ms=verify,load_ms=load,first_ms=timings[0],all_ms=timings[-1],
                    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,parts=records,
                    first_audible_ms=None,playback_complete_ms=None),ensure_ascii=False),flush=True)


if __name__=="__main__":
    main(sys.argv[1])
