"""Matched original regional 0.8.2 versus coda candidate WAVs."""
import argparse, io, json, sys, wave
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
import mia_neural_voice as voice
import mia_venezuelan_accent as accent
from evaluate_voice_identity import inspect_wave
from tools.analyze_venezuelan_reference import measure
import soundfile as sf

def main():
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for v in ("Dora","Claude"):
        for name,url in voice.ASSETS[v]: voice.download(name,url)
    sys.addaudithook(voice.prohibit_network)
    samples=("Epa, ¿cómo estás? Estoy lista para conversar.",
             "Después del descanso, vamos a entrenar los músculos.",
             "Es importante descansar después de hacer ejercicio.",
             "No envíes catorce mensajes antes del viernes.")
    report=[]
    for v in ("Dora","Claude"):
        engines={}
        for i,text in enumerate(samples):
            for label in ("baseline","candidate"):
                fn=(lambda phones,supported=None:phones) if label=="baseline" else accent.venezuelan_spanish_phones
                with patch.object(accent,"venezuelan_spanish_phones",fn):
                    start=perf_counter()
                    audio=voice.synthesize(text,v,"es",engines,regional=True)
                    elapsed=perf_counter()-start
                rate,seconds=inspect_wave(audio)
                path=args.output/f"{v.lower()}-{i+1}-{label}.wav";path.write_bytes(audio)
                data,rate=sf.read(io.BytesIO(audio))
                report.append({"voice":v,"sample":i+1,"mode":label,"text":text,"seconds":seconds,
                               "synthesis_s":round(elapsed,3),"metrics":measure(data,rate),"wav":path.name})
    (args.output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
