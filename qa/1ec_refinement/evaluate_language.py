"""1E-C bounded language recovery comparison; QA only, no production changes.
Recover existing audio by hash. Policy sees only model language scores, never reference.
An unsupported or ambiguous result must be reviewed or rejected, not sent to memory.
"""
import argparse,hashlib,json,sys,wave
from pathlib import Path
from time import perf_counter
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"qa/1ec")]
from evaluate_speech import metrics
from evaluate_voice import reject_network
from mia_voice import LocalSpeech,MODEL_CACHE
from evaluate_integrated_speech import PIN,SHA
from huggingface_hub import snapshot_download
from faster_whisper import WhisperModel

class Capture:
    def __init__(self,model): self.model=model; self.info=None
    def transcribe(self,audio,**kw):
        assert not kw.get("initial_prompt") and not kw.get("hotwords")
        segments,self.info=self.model.transcribe(audio,**kw)
        return segments,self.info

def supported_retry(text,language,scores,duration):
    # Conservative hypothesis fixed before evaluation, not calibrated confidence.
    if not text or duration<.25: return None
    if language in ("en","es"): return None
    ranked=sorted(((l,float(scores.get(l,0))) for l in ("en","es")),key=lambda x:x[1],reverse=True)
    (best,p),(_,other)=ranked
    if p>=.20 and p>=2*other and p>=.5*max(scores.values(),default=1): return best
    return None

def main():
    a=argparse.ArgumentParser();a.add_argument("--original",type=Path,required=True);a.add_argument("--output",type=Path,required=True)
    args=a.parse_args();out=args.output;out.mkdir(exist_ok=True,parents=True)
    bank=json.loads((ROOT/"qa/1ec/cases.json").read_text())["cases"]
    manifest=json.loads((args.original/"manifest.json").read_text())
    assert manifest["source"]=="05dd13690b854599294fc15109e90ed1ac1ead2b"
    assert hashlib.sha256((ROOT/"qa/1ec/cases.json").read_bytes()).hexdigest()==manifest["bank_sha256"]
    for name,digest in manifest["audio_sha256"].items():
        assert hashlib.sha256((args.original/"audio"/name).read_bytes()).hexdigest()==digest
    # Test all original inputs, then additional independent synthetic phrases.
    held=[
      ("H1","es","es-419","Buenos días, abre la libreta."),
      ("H2","es","es-419","Pana, vamos para la casa."),
      ("H3","es","es-419","Chama, se me perdió la cartera."),
      ("H4","es","es-419","No guardes quince archivos."),
      ("H5","en","en-us","Hello, leave the door open."),
      ("H6","en","en-us","Keep the green notebook."),
      ("H7","es","es-419","Mi nombre es Renata Flores."),
      ("H8","es","es-419","La cita es mañana a las cinco."),
      ("H9","en","en-us","My name is Julian Cross."),
      ("H10","en","en-us","The code is zero four eight."),
      ("H11","unsupported","fr","Bonjour, comment allez-vous aujourd'hui?"),
      ("H12","unsupported","de","Guten Morgen, wie geht es Ihnen heute?"),
    ]
    from evaluate_voice import sample
    from evaluate_speech import save_wave
    for id,l,v,t in held:
        path=out/(id+".wav")
        save_wave(path,sample(out/"temp.wav",v,t))
        bank.append(dict(id=id,expected_language=l,reference=t,group="heldout"))
    (out/"temp.wav").unlink(missing_ok=True)
    bank.append(dict(id="CONTROL-silence",expected_language=None,reference="",group="control"))
    sys.addaudithook(reject_network)
    root=Path(snapshot_download(repo_id="Systran/faster-whisper-base",revision=PIN,cache_dir=str(MODEL_CACHE),local_files_only=True))
    assert hashlib.sha256((root/"model.bin").read_bytes()).hexdigest()==SHA
    speech=LocalSpeech();speech.model=Capture(WhisperModel(str(root),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True))
    def decode(audio,lang):
        t=perf_counter();r=speech.transcribe(audio,lang)
        return dict(text=r.text,language=r.language,probability=r.language_probability,uncertain=list(r.uncertain),ms=(perf_counter()-t)*1000)
    for c in bank:
        path=out/(c["id"]+".wav") if c["group"]=="heldout" else args.original/"audio"/(c["id"]+".wav")
        with wave.open(str(path),"rb") as w:
            audio=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
        auto=decode(audio,"auto");info=speech.model.info
        scores=dict(info.all_language_probs or [])
        choice=supported_retry(auto["text"],auto["language"],scores,float(info.duration_after_vad))
        needs_retry=not auto["text"] or auto["language"] not in ("en","es")
        retries={}
        if needs_retry:
            # Run existing fallback for both possible previous conversation languages;
            # candidate uses one of these identical operations, or abstains.
            for lang in ("en","es"): retries[lang]=decode(audio,lang)
        def routed(r):
            return r if r["text"] and r["language"] in ("en","es") else None
        def evaluate(r):
            if r is None: return None
            return {**r,**metrics(c["reference"],r["text"])}
        result=dict(id=c["id"],group=c["group"],reference=c["reference"],expected_language=c["expected_language"],
                    auto=auto,all_language_probs=scores,duration_after_vad=info.duration_after_vad,
                    retry_required=needs_retry,choice=choice,forced_retries=retries,
                    prior_en=evaluate(routed(retries["en"] if needs_retry else auto)),
                    prior_es=evaluate(routed(retries["es"] if needs_retry else auto)),
                    candidate=evaluate(routed(retries[choice]) if needs_retry and choice else None if needs_retry else routed(auto)),
                    review_required=True)
        print(json.dumps(result,ensure_ascii=False),flush=True)
        with (out/"rows.jsonl").open("a",encoding="utf-8") as f: f.write(json.dumps(result,ensure_ascii=False)+"\n")
    (out/"policy.json").write_text(json.dumps({"minimum_supported_probability":.20,"ratio":2,"fraction_of_top":.5,
        "min_vad_seconds":.25,"empty_abstains":True,"source_run":48492518622,"rows_expected":53,
        "scope":"QA only; counterfactual retry selection shares identical real decode outputs; not latency comparison or acceptance"},indent=2))
if __name__=="__main__": main()
