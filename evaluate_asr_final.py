"""4C.4 QA-only Qwen adapter; execute original grader functions unmodified."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import sys
from time import perf_counter
import tempfile
import numpy as np
import evaluate_voice as original
import evaluate_bilingual_speech as strict
from mia_voice import Transcript, MIN_RMS, VoiceSession, transcript_words
from evaluate_asr_candidates import prepare_qwen, QREV, sha
from evaluate_acoustic_diagnosis import waveform,peak_rss_mib
from statistics import median

FIX=Path("4c4-fixtures")
def log(k,v):print(json.dumps({k:v},ensure_ascii=False),flush=True)
def key(voice,text):return hashlib.sha256((voice+"\0"+text).encode()).hexdigest()
def fixture_sample(path,voice,text):
    p=FIX/(key(voice,text)+".npy")
    a=np.load(p,allow_pickle=False)
    assert manifest[key(voice,text)]["pcm"]==waveform(a)
    return a
manifest={}
def prepare_fixtures():
    # Capture the unchanged graders' calls to the original eSpeak sample
    # generator. Dummy adapter here only enumerates fixtures, NOT benchmark.
    FIX.mkdir(exist_ok=True)
    source=original.sample
    class Dummy:
        def __init__(self,*a,**k):self.last_recognition={}
        def load(self,**k):pass
        def transcribe(self,*a,**k):return Transcript("","en",0,())
        def _decode(self,*a,**k):return self.transcribe(),None,0
    def capture(path,voice,text):
        a=source(path,voice,text)
        k=key(voice,text);np.save(FIX/(k+".npy"),a)
        manifest[k]={"voice":voice,"reference":text,"pcm":waveform(a)}
        return a
    original.LocalSpeech=strict.LocalSpeech=Dummy
    original.sample=strict.sample=capture
    with contextlib.redirect_stdout(io.StringIO()):
        original.main();strict.main()
    (FIX/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    log("fixture_generation",{"count":len(manifest),"synthetic":True,"no_inference":True,
         "original_grader_sha256":sha(Path("evaluate_voice.py")),"strict_grader_sha256":sha(Path("evaluate_bilingual_speech.py"))})

def rss():
    if sys.platform=="win32":
        import psutil
        return psutil.Process().memory_info().peak_wset/1048576
    return peak_rss_mib()

class Candidate:
    instance=None
    def __init__(self,*args,**kwargs):
        if Candidate.instance is None:raise RuntimeError("No guarded model loaded")
        self.model=Candidate.instance
        self.last_recognition={}
    def load(self,download=False):assert not download;return self.model
    def _decode(self,a,language="auto",**kwargs):
        t=perf_counter()
        import torch
        # Manual language only when original test/operator requests it.
        selected={"en":"English","es":"Spanish","auto":None}[language]
        with torch.inference_mode():r=self.model.transcribe(audio=(a,16000),language=selected)[0]
        lang={"english":"en","spanish":"es"}.get(str(r.language).lower(),str(r.language).lower())
        # Unknown confidence is not a fabricated calibrated probability.
        result=Transcript(r.text,lang,0.0,tuple(transcript_words(r.text))[:20])
        log("decode",{"requested_language":language,"raw_language":r.language,
                      "language":lang,"text":r.text,"confidence":None,
                      "pcm":waveform(a),"ms":(perf_counter()-t)*1000,"rss_mib":rss()})
        return result,None,0
    def transcribe(self,a,language="auto"):
        self.last_recognition={"decodes":1,"route":"qa_bf16_baseline"}
        result,_,_=self._decode(a,language)
        if np.sqrt(np.mean(a*a))<MIN_RMS:return Transcript("",result.language,0.0)
        return result

def load():
    if sys.platform=="win32":
        from qa_windows_job import attest
        attest()
    else:
        from qa_memory_ceiling import attest
        attest()
    assert sys.version_info[:2]==(3,12)
    sys.addaudithook(original.reject_network)
    start=perf_counter()
    import torch
    from qwen_asr import Qwen3ASRModel
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    assert not torch.cuda.is_available()
    inv=json.loads(Path("qwen-inventory.json").read_text())
    p=Path(inv["path"]);assert inv["revision"]==QREV and all(sha(p/f)==h for f,h in inv["sha256"].items())
    m=Qwen3ASRModel.from_pretrained(str(p),dtype=torch.bfloat16,device_map="cpu",max_inference_batch_size=1,max_new_tokens=256)
    params=list(m.model.parameters())
    assert params and all(x.device.type=="cpu" and x.dtype==torch.bfloat16 for x in params if x.is_floating_point())
    Candidate.instance=m
    log("candidate_load",{"ms":(perf_counter()-start)*1000,"peak_rss_mib":rss(),"parameters":sum(x.numel() for x in params),
        "python":sys.version,"platform":platform.platform(),"cpu_capability":torch.backends.cpu.get_cpu_capability(),
        "torch":torch.__version__,"dtype":"bfloat16","onednn_max_isa":os.getenv("ONEDNN_MAX_CPU_ISA"),
        "aten_capability":os.getenv("ATEN_CPU_CAPABILITY"),"inventory":inv})
    return Candidate()

def grade():
    global manifest
    manifest=json.loads((FIX/"manifest.json").read_text(encoding="utf-8"))
    model=load()
    original.LocalSpeech=strict.LocalSpeech=Candidate
    original.sample=strict.sample=fixture_sample
    # Both original predicates and all exploratory checks, no regrading.
    original_exit=original.main()
    strict_exit=strict.main(experimental=False)
    log("unchanged_gates",{"original_exit":original_exit,"strict_exit":strict_exit,
        "original_sha256":sha(Path("evaluate_voice.py")),"strict_sha256":sha(Path("evaluate_bilingual_speech.py"))})
    # Direct contrast for manual language selection. No automatic rescue or
    # reference-based selection. All original gate outputs remain unchanged.
    for voice,text,lang in [("es","Hola, buenos días.","es"),("es","Abre la ventana.","es"),
            ("es","Guarda veintitrés fotos.","es"),("es","Pana, esa vaina está chévere.","es"),
            ("en-us","Youse are drawlin with that jawn.","en")]:
        a=fixture_sample(None,voice,text)
        for selection in ("auto",lang):
            t=model.transcribe(a,selection)
            log("manual_diagnostic",{"reference":text,"selection":selection,"hypothesis":t.text,"language":t.language})
    # Actual recognized text enters unchanged CLI review with synthetic audio.
    # No recording hardware or production state; no mind inference until approved.
    import sqlite3
    class Mind:
        def __init__(self):self.db=sqlite3.connect(":memory:")
    class Speech(Candidate):
        def record(self,seconds):return fixture_sample(None,"en-us","Close the door.")
    mind=Mind();session=VoiceSession(mind,Speech())
    seen=[]
    handled,accepted=session.handle("/listen 2",ask=lambda _: "/cancel",show=seen.append)
    assert handled and accepted is None
    handled,accepted=session.handle("/listen 2",ask=lambda _: "",show=seen.append)
    assert handled and accepted is not None
    assert mind.db.execute("SELECT count(*) FROM speech_corrections").fetchone()[0]==0
    log("review_control",{"cancel_discard":True,"explicit_accept":accepted,"correction_rows":0,"messages":seen})
    mind.db.close()
    # Exit 0 for completed diagnostic even if existing gates fail; separate
    # acceptance step reads actual unchanged predicate exits and fails CI.
    Path("4c4-gates.json").write_text(json.dumps({"original_exit":original_exit,"strict_exit":strict_exit}),encoding="utf-8")

def coexist():
    # Parent orchestrator handles actual local LLM; this worker does offline
    # ASR while LLM is resident and during a local generation request.
    global manifest
    manifest=json.loads((FIX/"manifest.json").read_text(encoding="utf-8"))
    model=load()
    Path("4c4-asr-ready").write_text("ready")
    import time
    start=time.monotonic()
    while not Path("4c4-coexist-start").exists():
        if time.monotonic()-start>90:raise TimeoutError("LLM controller not ready")
        time.sleep(.05)
    for i in range(2):
        for voice,text in [("en-us","Close the door."),("es","Abre la ventana."),("es","Guarda veintitrés fotos.")]:
            log("coexist_asr_start",{"epoch":time.time(),"case":text,"repeat":i})
            t=model.transcribe(fixture_sample(None,voice,text),"auto")
            log("coexist_asr_end",{"epoch":time.time(),"case":text,"repeat":i,"hypothesis":t.text,"language":t.language})
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["fixtures","prepare","grade","coexist"]);a=p.parse_args()
    if a.mode=="fixtures":prepare_fixtures()
    elif a.mode=="prepare":prepare_qwen()
    elif a.mode=="grade":grade()
    else:coexist()
