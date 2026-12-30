"""1E-C existing production voice audition and residency measurements (Windows CI).
No human pronunciation/identity rating, physical playback, or redistribution approval.
Only synthetic phrases. Existing assets validated by production prepare.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
from time import perf_counter
import wave
import psutil

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import mia_neural_voice as voice

PHRASES=[
    ("en","Hello, I am ready to help you with your notebook."),
    ("en","My name is Nora Vale. The appointment is at seven fifteen."),
    ("es","Epa, pana, esa vaina está chévere."),
    ("es","Me llamo Lucía Rivas. Mi cumpleaños es el catorce de noviembre."),
    ("mixed",voice.REGIONAL_MIXED_TEXT),
]
def process_stats(renderer):
    if renderer.process is None: return None
    p=psutil.Process(renderer.process.pid)
    cpu=p.cpu_times()
    return dict(rss_bytes=p.memory_info().rss,cpu_seconds=cpu.user+cpu.system)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args();out=args.output;out.mkdir(parents=True,exist_ok=True)
    for name in ("Dora","Claude"):
        voice.prepare(name,print)
        assert voice.ready(name)
    assets={name:{"bytes":size,"sha256":digest} for name,(size,digest) in voice.ASSET_INTEGRITY.items()}
    (out/"manifest.json").write_text(json.dumps({"assets":assets,"packages":voice.PACKAGES,
        "scope":"production voices, synthetic text, Windows hosted CPU, no audible verification",
        "mixed_limit":"only existing fixed annotated mixed text accepted",
        "runtime":sys.version},indent=2))
    rows=[]
    for persona in ("Dora","Claude"):
        for index,(lang,text) in enumerate(PHRASES):
            for regional in ((True,) if lang=="mixed" else (False,True)):
                engine=voice.selected_engine(persona,lang,regional=regional)
                renderer=voice.WarmVoiceRenderer()
                try:
                    for attempt in ("cold","repeat"):
                        before=process_stats(renderer);timing={}
                        start=perf_counter()
                        row=dict(persona=persona,engine=engine,language=lang,text=text,
                            regional=regional,attempt=attempt,case=index,
                            engine_reused_before=renderer.is_warm(engine),before=before)
                        try:
                            prepared=voice.prepare_neural(text,persona,lang,regional=regional,renderer=renderer,timings=timing)
                            if prepared is None: raise RuntimeError("production prepare returned no audio")
                            audio=prepared["audio"]
                            with wave.open(io.BytesIO(audio),"rb") as w:
                                assert w.getnframes()>100 and w.getsampwidth()==2 and w.getnchannels()==1
                                duration=w.getnframes()/w.getframerate()
                            row.update(status="completed",audio_seconds=duration,audio_sha256=hashlib.sha256(audio).hexdigest(),
                                cue_count=len(prepared["cues"]))
                            # Only synthetic output; no voice weights included in evidence.
                            (out/f"{persona}-{index}-{regional}-{attempt}.wav").write_bytes(audio)
                        except Exception as e:
                            row.update(status="error",error=type(e).__name__,detail=str(e))
                        row.update(wall_ms=(perf_counter()-start)*1000,timings=timing,after=process_stats(renderer))
                        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
                        with (out/"rows.jsonl").open("a",encoding="utf-8") as f:
                            f.write(json.dumps(row,ensure_ascii=False)+"\n")
                finally:
                    renderer.close()
    # Preserve unsupported arbitrary mixed synthesis as explicit blocked coverage.
    for persona in ("Dora","Claude"):
        try:
            voice.validate_voice_request("Epa, please close la puerta.",persona,"mixed",None,True)
            result="unexpectedly_allowed"
        except ValueError:
            result="rejected_as_designed"
        row=dict(persona=persona,case="arbitrary_mixed",status=result)
        rows.append(row)
        with (out/"rows.jsonl").open("a",encoding="utf-8") as f: f.write(json.dumps(row)+"\n")
    return int(any(r["status"] not in ("completed","rejected_as_designed") for r in rows))
if __name__=="__main__": raise SystemExit(main())
