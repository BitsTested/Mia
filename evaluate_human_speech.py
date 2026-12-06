"""4C.2 human speech QA only. No changes to runtime models or acceptance gates.
Public FLEURS held-out test samples; reference used for fixture selection/scoring only.
Concatenated human speech is a cross-language transition proxy, not spontaneous code switching.
"""
import argparse
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path
from time import perf_counter
from statistics import median
from math import gcd
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from evaluate_acoustic_diagnosis import waveform, peak_rss_mib
from evaluate_voice import reject_network
from evaluate_bilingual_speech import words, wer
from mia_voice import LocalSpeech, MODEL_CACHE
from faster_whisper import WhisperModel
from huggingface_hub import snapshot_download
from num2words import num2words

REV="1cca811bb8ea4d370345f108f00518167040282c"
SOURCE="https://huggingface.co/datasets/FluidInference/fleurs-full/resolve/"+REV+"/"
MODELS={
    "base":("Systran/faster-whisper-base","ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66","d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"),
    "small":("Systran/faster-whisper-small","536b0662742c02347bc0e980a01041f333bce120","3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"),
}
ARMS=(("auto_multi","auto",True),("auto_single","auto",False),
      ("explicit_multi","explicit",True),("explicit_single","explicit",False))
ROOT=Path("human-fixtures")
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""): h.update(b)
    return h.hexdigest()
def get(url,p):
    if not p.exists():
        req=urllib.request.Request(url,headers={"User-Agent":"MIA-public-speech-QA/1"})
        with urllib.request.urlopen(req,timeout=60) as response:
            p.write_bytes(response.read())
    return p
def normalize(text,lang):
    # Expand digits to words, not guessed corrections. Numeric punctuation
    # is deliberately not treated as semantic equivalence for decimals.
    text=re.sub(r"\b[0-9]+\b",lambda m:num2words(int(m.group()),lang=lang).replace("-"," "),text)
    return " ".join(words(text))
def numwer(ref,hyp,lang):
    return wer(normalize(ref,lang),normalize(hyp,lang))
def load_wav(p):
    rate,a=wavfile.read(p)
    if a.ndim!=1: raise ValueError("Expected mono: "+str(p))
    if a.dtype.kind=="i": a=a.astype(np.float32)/float(2**(a.dtype.itemsize*8-1))
    elif a.dtype==np.uint8: a=(a.astype(np.float32)-128)/128
    else: a=a.astype(np.float32)
    if rate!=16000:
        g=gcd(rate,16000)
        a=resample_poly(a,16000//g,rate//g).astype(np.float32)
    if not len(a) or not np.isfinite(a).all() or np.max(np.abs(a))>1.05:
        raise ValueError("Bad PCM: "+str(p))
    return a,rate
def prepare():
    ROOT.mkdir(exist_ok=True)
    fixtures=[]
    for code,lang in [("en_us","en"),("es_419","es")]:
        p=get(SOURCE+code+"/"+code+".trans.txt",ROOT/(code+".txt"))
        entries=[]
        for line in p.read_text(encoding="utf-8").splitlines():
            parts=line.strip().split(maxsplit=1)
            if len(parts)==2:
                fid,ref=parts
                if not re.fullmatch(r"[A-Za-z0-9_.-]+",fid): continue
                entries.append((fid,ref))
        assert len(entries)>=100,(code,len(entries))
        # Fixed pre-decode selection, deterministic sorted IDs. Pick shortest
        # ordinary sentence and shortest explicit numeric / negation sentence,
        # preferring both markers when present. Never inspect hypotheses.
        sorted_entries=sorted(entries,key=lambda x:(len(words(x[1])),x[0]))
        neg=r"\b(?:not|never|no|nunca|sin)\b"
        number=r"\b(?:[0-9]+|one|two|three|four|five|six|seven|eight|nine|ten|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\b"
        ordinary=next(x for x in sorted_entries if len(words(x[1]))>=3)
        numeric=next((x for x in sorted_entries if x!=ordinary and re.search(neg,x[1].lower()) and re.search(number,x[1].lower())),None)
        if numeric is None: numeric=next(x for x in sorted_entries if x!=ordinary and re.search(number,x[1].lower()))
        negative=next(x for x in sorted_entries if x not in (ordinary,numeric) and re.search(neg,x[1].lower()))
        for kind,(fid,ref) in zip(("short","quantity","negation"),(ordinary,numeric,negative)):
            file=fid if fid.endswith(".wav") else fid+".wav"
            url=SOURCE+code+"/"+file
            dest=get(url,ROOT/file)
            pcm,rate=load_wav(dest)
            assert 0.25<=len(pcm)/16000<=20,(file,len(pcm))
            row={"id":lang+"_"+kind,"language":lang,"reference":ref,"source":url,
                 "source_revision":REV,"original_dataset":"https://huggingface.co/datasets/google/fleurs",
                 "license":"CC-BY-4.0","speaker_basis":code+" test locale; individual regional accent unknown",
                 "reference_file_sha256":sha(p),"file_sha256":sha(dest),"source_rate":rate,
                 "file":dest.name,"pcm":waveform(pcm),"kind":kind}
            fixtures.append(row)
            print(json.dumps({"fixture":row},ensure_ascii=False),flush=True)
    (ROOT/"manifest.json").write_text(json.dumps(fixtures,ensure_ascii=False,indent=2),encoding="utf-8")
    for name,(repo,rev,expected) in MODELS.items():
        path=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE)))
        assert path.name==rev and sha(path/"model.bin")==expected,(name,path)
        # Disposable hosted QA cache only: unchanged evaluators resolve model names via main.
        alias=path.parent.parent/"refs"/"main"
        alias.parent.mkdir(exist_ok=True)
        alias.write_text(rev,encoding="utf-8")
        print(json.dumps({"prepared_model":name,"revision":rev,"model_sha256":expected}),flush=True)
def fixtures():
    manifest=json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))
    cases=[]
    for row in manifest:
        p=ROOT/row["file"]
        assert sha(p)==row["file_sha256"]
        a,_=load_wav(p)
        assert waveform(a)==row["pcm"]
        cases.append((row,a))
    # Deterministic 10 dB SNR additive white-noise proxy, no actual noisy microphone.
    for row,a in list(cases):
        if row["kind"]!="short": continue
        n=np.random.default_rng(421).normal(0,1,len(a)).astype(np.float32)
        n*=np.sqrt(np.mean(a*a)/(10*np.mean(n*n)))
        b=np.clip(a+n,-1,1).astype(np.float32)
        cases.append(({**row,"id":row["id"]+"_noise10","kind":"noise10","derived":"seed 421, 10dB SNR white noise before clipping"},b))
    en,es=cases[0],cases[3]
    a=np.concatenate((en[1],np.zeros(4800,np.float32),es[1]))
    cases.append(({"id":"joined_en_es","language":None,"reference":en[0]["reference"]+" "+es[0]["reference"],
                   "kind":"joined_proxy","derived":"two different human clips + 300ms pause; not natural code-switching",
                   "source_ids":[en[0]["id"],es[0]["id"]]},a))
    cases.append(({"id":"silence","language":None,"reference":"","kind":"silence","derived":"2s digital zeros"},np.zeros(32000,np.float32)))
    return cases
def score(row,hyp):
    ref=row["reference"];lang=row["language"]
    # Exact normalized transcript for the selected quantity/negation fixtures
    # (conservative proxy; not a command/action semantic validator).
    strict=None
    if row["kind"] in ("quantity","negation"): strict=normalize(ref,lang)==normalize(hyp,lang)
    if row["kind"]=="silence": strict=not hyp.strip()
    return {"raw_wer":wer(ref,hyp),"numeral_wer":numwer(ref,hyp,lang) if lang else None,
            "exact_quantity_negation_or_silence":strict}
def run(name,repeat):
    sys.addaudithook(reject_network)
    repo,rev,expected=MODELS[name]
    path=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE),local_files_only=True))
    assert path.name==rev and sha(path/"model.bin")==expected
    speech=LocalSpeech(name,experimental_adaptive=False)
    start=perf_counter()
    speech.model=WhisperModel(str(path),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
    header={"model":name,"repeat":repeat,"revision":rev,"model_sha256":expected,"load_ms":(perf_counter()-start)*1000,
            "load_rss_mib":peak_rss_mib(),"engine":"faster-whisper 1.2.1","beam":5,"threads":4}
    print(json.dumps({"header":header}),flush=True)
    cases=fixtures()
    if repeat==1: cases=list(reversed(cases))
    results=[]
    for i,(row,a) in enumerate(cases):
        # For mixed and silence, explicit mode is deliberately fixed English;
        # it is not an oracle language choice. For monolingual clips explicit
        # selection simulates an operator choosing the known input language.
        order=list(ARMS)
        if repeat==1: order.reverse()
        k=i%len(order);order=order[k:]+order[:k]
        for arm,lang,multi in order:
            selected=(row["language"] or "en") if lang=="explicit" else "auto"
            t0=perf_counter()
            t,info,_=speech._decode(a,selected,vad=True,multilingual=multi,beam=5)
            ms=(perf_counter()-t0)*1000
            r={"model":name,"repeat":repeat,"case":row["id"],"kind":row["kind"],"arm":arm,
               "selected":selected,"multilingual":multi,"reference":row["reference"],"hypothesis":t.text,
               "reported_language":t.language,"expected_language":row["language"],
               "language_probability":t.language_probability,"uncertain":list(t.uncertain),
               "flag":bool(t.uncertain or t.language_probability<.75),
               "decode_ms":ms,"first_decode":not results,"rss_mib":peak_rss_mib(),
               "pcm":waveform(a),"duration_after_vad":getattr(info,"duration_after_vad",None),**score(row,t.text)}
            results.append(r)
            print(json.dumps({"trial":r},ensure_ascii=False),flush=True)
    Path(f"{name}-{repeat}-human.json").write_text(json.dumps({"header":header,"rows":results},ensure_ascii=False,indent=2),encoding="utf-8")
def compare():
    reports=[json.loads(Path(f"{m}-{r}-human.json").read_text()) for r in (0,1) for m in MODELS]
    baseline={(r["case"],r["arm"]):r["pcm"]["sha256"] for r in reports[0]["rows"]}
    assert len(baseline)==40
    for report in reports: assert {(r["case"],r["arm"]):r["pcm"]["sha256"] for r in report["rows"]}==baseline
    for model in MODELS:
        rows=[r for p in reports for r in p["rows"] if r["model"]==model]
        for arm,_,_ in ARMS:
            rs=[r for r in rows if r["arm"]==arm];spoken=[r for r in rs if r["kind"]!="silence"]
            mono=[r for r in rs if r["expected_language"]]
            exact=[r for r in rs if r["exact_quantity_negation_or_silence"] is not None]
            bad=[r for r in spoken if r["raw_wer"]>0]
            print(json.dumps({"summary":{"model":model,"arm":arm,"trials":len(rs),
                "mean_raw_wer":sum(r["raw_wer"] for r in spoken)/len(spoken),
                "mean_numeral_wer":sum(r["numeral_wer"] for r in mono)/len(mono),
                "strict_proxy_pass":sum(r["exact_quantity_negation_or_silence"] for r in exact),
                "strict_proxy_total":len(exact),"language_errors":sum(r["reported_language"]!=r["expected_language"] for r in mono) if arm.startswith("auto") else None,
                "language_total":len(mono),"nonexact_flagged":sum(r["flag"] for r in bad),"nonexact_total":len(bad),
                "warm_median_ms":median(r["decode_ms"] for r in rs if not r["first_decode"]),
                "peak_rss_mib":max(r["rss_mib"] for r in rs)}}),flush=True)
    print("Matched PCM across models and repeats. Diagnostic only; not acceptance.")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["prepare","run","compare"])
    p.add_argument("--model",choices=MODELS)
    p.add_argument("--repeat",type=int,choices=[0,1],default=0)
    args=p.parse_args()
    if args.mode=="prepare": prepare()
    elif args.mode=="compare": compare()
    else: run(args.model,args.repeat)
