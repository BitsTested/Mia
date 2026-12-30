"""Live model validation: install explicitly, then generate local audition WAVs.
Fixed test phrases only; never includes private conversation data.
"""
import argparse
import hashlib
from itertools import groupby
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter
import wave
import mia_neural_voice as voice

SAMPLES=(("Dora","es","Hola, soy Mia. Estoy lista para conversar contigo."),
         ("Dora","en","Hello, I'm Mia. I'm ready to talk whenever you are."),
         ("Claude","es","Hola, soy Mia. Estoy lista para conversar contigo."),
         ("Claude","en",voice.CLAUDE_ENGLISH_PREVIEW_TEXT))
REGIONAL_SAMPLES = tuple((name,lang,text) for name in ("Dora","Claude")
                         for lang,text in voice.REGIONAL_PREVIEW_TEXT.items())

def preview_options(name, lang):
    return {"preview": voice.CLAUDE_ENGLISH_PREVIEW} if (name, lang) == ("Claude", "en") else {}

def prohibit_network(event,args):
    if event in ("socket.connect","socket.getaddrinfo","socket.gethostbyname","socket.gethostbyname_ex"):
        raise RuntimeError("Network disabled during offline voice validation.")

def generate(voice_name,lang,out):
    sample=next(text for name,language,text in SAMPLES if name==voice_name and language==lang)
    sys.addaudithook(prohibit_network)
    audio=voice.synthesize(sample,voice_name,lang,**preview_options(voice_name,lang))
    out.write_bytes(audio)

def evaluate(folder,prepare=False,play=False):
    folder.mkdir(parents=True,exist_ok=True)
    for name in ("Dora","Claude"):
        if prepare:
            voice.prepare(name,print)
        if not voice.ready(name):
            raise RuntimeError(name+" isn't ready. Use --prepare once.")
    results=[]
    for name,lang,text in SAMPLES:
        out=folder/(name.lower()+"-"+lang+".wav")
        started = perf_counter()
        rendered = voice.render_audio(text, name, lang, **preview_options(name,lang))
        synthesis_ms = (perf_counter() - started) * 1000
        rendered.check_returncode()
        out.write_bytes(rendered.stdout)
        assert any(viseme for _, viseme in voice.wave_visemes(rendered.stdout)), (name, lang, "No mouth cues")
        with wave.open(str(out),"rb") as wav:
            duration=wav.getnframes()/wav.getframerate()
            assert .5<duration<60, (name,lang,duration)
            assert wav.getsampwidth()==2 and wav.getnchannels()==1
            data=wav.readframes(wav.getnframes())
            import array
            samples=array.array("h")
            samples.frombytes(data)
            if sys.byteorder!="little":
                samples.byteswap()
            peak=max(abs(x) for x in samples)
            assert peak>=100, (name,lang,"Silent waveform")
            if preview_options(name, lang):
                assert wav.getframerate() == 22050 and peak <= 26214, (name, lang, "Unexpected greeting PCM")
                gaps = [sum(1 for _ in group) for silent, group in groupby(samples, key=lambda x: x == 0) if silent]
                assert sum(gap >= round(wav.getframerate() * 0.16) for gap in gaps) >= 2, "Missing silent greeting pauses"
        result={"voice":name,"language":lang,"seconds":round(duration,2),"peak":peak,
                "synthesis_ms":round(synthesis_ms, 3),
                "sha256":hashlib.sha256(out.read_bytes()).hexdigest()}
        if play:
            started = perf_counter()
            voice.play_audio(rendered.stdout)
            result["playback_ms"] = round((perf_counter() - started) * 1000, 3)
        results.append(result)
        print(json.dumps(result),flush=True)
    # Exercise the production persistent process with real installed models,
    # keeping the original cold-start gates and recording warm latency separately.
    warm_results=[]
    renderer=voice.WarmVoiceRenderer()
    try:
        for name,lang,text in SAMPLES:
            for attempt in ("first","repeat"):
                started=perf_counter()
                rendered=renderer.render(text,name,lang,**preview_options(name,lang))
                elapsed=round((perf_counter()-started)*1000,3)
                rendered.check_returncode()
                assert any(v for _,v in voice.wave_visemes(rendered.stdout)), (name,lang,"No warm mouth cues")
                if attempt=="repeat":
                    assert renderer.reused, (name,lang,"Voice process was not retained")
                entry={"voice":name,"language":lang,"attempt":attempt,
                       "engine_reused":renderer.reused,"synthesis_ms":elapsed}
                warm_results.append(entry)
                print(json.dumps(entry),flush=True)
        for name,lang,text in REGIONAL_SAMPLES:
            started = perf_counter()
            rendered = renderer.render(text,name,lang,regional=True)
            elapsed = round((perf_counter() - started) * 1000, 3)
            rendered.check_returncode()
            assert any(v for _,v in voice.wave_visemes(rendered.stdout)), (name,lang,"No regional mouth cues")
            path=folder/f"{name.lower()}-regional-{lang}.wav"
            path.write_bytes(rendered.stdout)
            entry={"voice":name,"language":lang,"regional":True,"engine_reused":renderer.reused,
                   "synthesis_ms":elapsed,"sha256":hashlib.sha256(rendered.stdout).hexdigest()}
            warm_results.append(entry)
            print(json.dumps(entry),flush=True)
    finally:
        renderer.close()
    (folder/"warm-render-timings.json").write_text(json.dumps(warm_results,indent=2),encoding="utf-8")
    (folder/"report.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
    print("Four installed voice checks and six regional audition checks passed. Speaker audibility requires human confirmation.")

if __name__=="__main__":
    if len(sys.argv)==5 and sys.argv[1]=="--generate":
        generate(sys.argv[2],sys.argv[3],Path(sys.argv[4]))
    else:
        parser=argparse.ArgumentParser()
        parser.add_argument("--prepare",action="store_true",help="Explicit consent to install and download models")
        parser.add_argument("--play",action="store_true",help="Play the fixed test samples on Windows")
        parser.add_argument("--output",type=Path,default=Path("voice-auditions"))
        args=parser.parse_args()
        evaluate(args.output,args.prepare,args.play)
