"""Matched CPU-pool auditions using installed, integrity-checked synthetic voices."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import resource
import sys
from time import perf_counter, process_time
import wave

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import mia_neural_voice as voice

CASES = (
    ("en", "ordinary", "Good morning. The library opens in half an hour."),
    ("es", "question", "¿Podrías confirmar la cita de Lucía Márquez para el 14 de marzo a las ocho y media?"),
    ("es", "numbers", "¡Qué bueno verte! La referencia es 407 y hay que pagar 12 bolívares con 50 céntimos."),
    ("mixed", "switch", voice.REGIONAL_MIXED_TEXT),
)


def original_engine(name):
    if name == "Dora":
        from kokoro_onnx import Kokoro
        return Kokoro(str(voice.BASE/"kokoro-v1.0.onnx"),str(voice.BASE/"voices-v1.0.bin"))
    from piper import PiperVoice
    return PiperVoice.load(str(voice.BASE/"es_MX-claude-high.onnx"))


def run(output, name, bounded):
    output.mkdir(parents=True,exist_ok=True)
    for asset,_ in voice.ASSETS[name]:
        if not voice.asset_matches(voice.BASE/asset,asset):
            raise ValueError("Unverified asset "+asset)
    started, cpu = perf_counter(), process_time()
    engine = voice.load_engine(name) if bounded else original_engine(name)
    init = {"wall_ms":round((perf_counter()-started)*1000,3),"cpu_ms":round((process_time()-cpu)*1000,3)}
    rows=[]
    engines={name: engine}
    for repetition in range(3):
        for language, case, prompt in CASES:
            started, cpu = perf_counter(), process_time()
            wav = voice.synthesize(prompt,name,language,engines,regional=True)
            prepared = perf_counter()-started
            with wave.open(BytesIO(wav)) as f:
                seconds = f.getnframes()/f.getframerate()
                rate = f.getframerate()
            row={"case":case,"language":language,"synthetic_text":prompt,"seconds":round(seconds,4),"sample_rate":rate,
                 "synthesis_ms":round(prepared*1000,3),"cpu_ms":round((process_time()-cpu)*1000,3),
                 "rtf":round(prepared/seconds,4),"repetition":repetition}
            start=perf_counter()
            row["viseme_changes"]=len(voice.wave_visemes(wav))
            row["viseme_ms"]=round((perf_counter()-start)*1000,3)
            if repetition == 0 and bounded:
                (output/f"{name}-{case}.wav").write_bytes(wav)
            rows.append(row)
    metadata={"voice":name,"bounded_threads":2 if bounded else None,"backend":"ONNX Runtime CPU",
              "init":init,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"rows":rows}
    (output/f"{name}-{'bounded' if bounded else 'stock'}.json").write_text(
        json.dumps(metadata,ensure_ascii=False,indent=2)+"\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("assets",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("voice",choices=("Dora","Claude"))
    p.add_argument("--bounded",action="store_true")
    a=p.parse_args()
    voice.BASE=a.assets
    run(a.output,a.voice,a.bounded)
