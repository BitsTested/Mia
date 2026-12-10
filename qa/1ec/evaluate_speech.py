"""1E-C isolated matched ASR experiment, not production or release acceptance.

Same pinned Base model, waveform, CPU, preprocessing and language auto-detection.
Only beam size differs. All reference text is confined to corpus generation/scoring.
Synthetic clips are not evidence of human accent recognition. No profile writes.
"""
import argparse
from collections import Counter
import hashlib
import importlib.metadata as md
import json
import math
from pathlib import Path
import platform
import re
import resource
from statistics import median
import subprocess
import sys
from time import perf_counter, process_time
import unicodedata
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mia_voice import LocalSpeech, MODEL_NAME, MODEL_CACHE
from evaluate_integrated_speech import PIN, SHA
from evaluate_voice import sample, reject_network
from huggingface_hub import snapshot_download
from faster_whisper import WhisperModel

def words(text):
    return re.findall(r"\w+(?:['’]\w+)*", unicodedata.normalize("NFC", text).casefold().replace("’", "'"))

def distance(a, b):
    row = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(row[j]+1, nxt[-1]+1, row[j-1]+(x!=y)))
        row = nxt
    return row[-1]

def metrics(reference, output):
    a,b=words(reference),words(output)
    ac,bc=" ".join(a)," ".join(b)
    return dict(word_edits=distance(a,b),reference_words=len(a),literal_exact=a==b,
        wer=distance(a,b)/max(1,len(a)),cer=distance(ac,bc)/max(1,len(ac)))

def stats(values):
    a=sorted(values)
    return None if not a else dict(n=len(a),median=median(a),p95=a[math.ceil(.95*len(a))-1],maximum=a[-1])

class BeamProxy:
    """Instrument actual production LocalSpeech.transcribe; only candidate beam changes."""
    def __init__(self, model, beam):
        self.model,self.beam,self.calls=model,beam,0
    def transcribe(self, audio, **kwargs):
        assert kwargs["beam_size"]==5
        assert kwargs["language"] is None
        assert not kwargs.get("initial_prompt") and not kwargs.get("hotwords")
        self.calls+=1
        return self.model.transcribe(audio,**{**kwargs,"beam_size":self.beam})

def save_wave(path, audio):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        w.writeframes((np.clip(audio,-1,1)*32767).astype("<i2").tobytes())

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    audio_dir=out/"audio";audio_dir.mkdir(exist_ok=True)
    bank=Path(__file__).with_name("cases.json")
    cases=json.loads(bank.read_text())["cases"]
    assert Counter(c["group"] for c in cases)==dict(en=10,es=10,mixed=10,personal_numeric=10)
    assert len({c["id"] for c in cases})==40
    # No expected language or reference passed to Whisper. Generate and freeze PCM first.
    signals={}
    for i,c in enumerate(cases):
        parts=[sample(out/"temporary.wav",v,t) for v,t in c["parts"]]
        audio=np.concatenate([a for n,p in enumerate(parts) for a in ((np.zeros(2400,dtype=np.float32),p) if n else (p,))])
        if c["condition"]=="quiet": audio*=.22
        if c["condition"]=="noise": audio+=np.random.default_rng(924+i).normal(0,.009,len(audio)).astype(np.float32)
        path=audio_dir/(c["id"]+".wav");save_wave(path,audio)
        # The exact frozen PCM is what both arms consume.
        with wave.open(str(path),"rb") as w:
            signals[c["id"]]=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
    (out/"temporary.wav").unlink(missing_ok=True)
    cases.append(dict(id="CONTROL-silence",group="control",expected_language=None,reference="",condition="silence"))
    signals["CONTROL-silence"]=np.zeros(32000,dtype=np.float32)
    save_wave(audio_dir/"CONTROL-silence.wav",signals["CONTROL-silence"])
    sys.addaudithook(reject_network)
    assert MODEL_NAME=="base"
    root=Path(snapshot_download(repo_id="Systran/faster-whisper-base",revision=PIN,cache_dir=str(MODEL_CACHE),local_files_only=True))
    assert root.name==PIN and hashlib.sha256((root/"model.bin").read_bytes()).hexdigest()==SHA
    start=perf_counter()
    model=WhisperModel(str(root),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
    load_ms=(perf_counter()-start)*1000
    manifest=dict(source=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        python=sys.version,platform=platform.platform(),model=MODEL_NAME,revision=PIN,model_sha256=SHA,
        bank_sha256=hashlib.sha256(bank.read_bytes()).hexdigest(),model_load_ms=load_ms,
        dependency_versions={p:md.version(p) for p in ("faster-whisper","ctranslate2","numpy","scipy")},
        espeak_version=subprocess.check_output(["espeak-ng","--version"],text=True).strip(),
        cpu_threads=4,backend="CPU int8",fixture="eSpeak-ng synthetic; no human/acoustic acceptance",
        audio_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in audio_dir.glob("*.wav")})
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    speech=LocalSpeech()
    proxies={"baseline":BeamProxy(model,5),"beam1_candidate":BeamProxy(model,1)}
    rows=[]
    # A separate unscored initialization/warm-up, no test utterance.
    speech.model=proxies["baseline"]
    t=perf_counter()
    speech.transcribe(np.zeros(16000,dtype=np.float32),"auto")
    manifest["unscored_warmup_ms"]=(perf_counter()-t)*1000
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    for i,c in enumerate(cases):
        for arm in (("baseline","beam1_candidate") if i%2==0 else ("beam1_candidate","baseline")):
            speech.model=proxies[arm]
            calls=speech.model.calls; t=perf_counter();cpu=process_time()
            row={k:c[k] for k in ("id","group","condition","expected_language","reference")}
            row.update(arm=arm,beam=speech.model.beam,audio_seconds=len(signals[c["id"]])/16000,
                order=i,model_reused=True)
            try:
                tr=speech.transcribe(signals[c["id"]],"auto")
                row.update(status="completed",transcript=tr.text,language=tr.language,
                    language_probability=tr.language_probability,uncertain=list(tr.uncertain),
                    language_correct=None if c["expected_language"] is None else tr.language==c["expected_language"],
                    **metrics(c["reference"],tr.text))
            except Exception as e:
                row.update(status="error",error=type(e).__name__)
            row.update(wall_ms=(perf_counter()-t)*1000,cpu_ms=(process_time()-cpu)*1000,
                process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                decoder_invocations=speech.model.calls-calls)
            rows.append(row)
            with (out/"rows.jsonl").open("a",encoding="utf-8") as f:
                f.write(json.dumps(row,ensure_ascii=False)+"\n");f.flush()
            print(json.dumps(row,ensure_ascii=False),flush=True)
    summary={}
    for arm in proxies:
        summary[arm]={}
        for group in ("all","en","es","mixed","personal_numeric","control"):
            subset=[r for r in rows if r["arm"]==arm and (r["group"]!="control" if group=="all" else r["group"]==group)]
            valid=[r for r in subset if r["status"]=="completed"]
            languages=[r["language_correct"] for r in valid if r["language_correct"] is not None]
            summary[arm][group]=dict(n=len(subset),completed=len(valid),literal_exact=sum(r["literal_exact"] for r in valid),
                literal_micro_wer=sum(r["word_edits"] for r in valid)/max(1,sum(r["reference_words"] for r in valid)),
                language_correct=sum(languages),language_scored=len(languages),
                wall_ms=stats([r["wall_ms"] for r in valid]),cpu_ms=stats([r["cpu_ms"] for r in valid]))
    (out/"summary.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary),flush=True)
    # Collection success is NOT semantic acceptance. All 40 cases and silence each arm required.
    return int(len(rows)!=82 or any(r["status"]!="completed" for r in rows))

if __name__=="__main__":
    raise SystemExit(main())
