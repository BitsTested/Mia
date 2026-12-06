"""4C.2 supplemental short spoken instruction and controlled-noise QA.
DOWIS: Do What I Say (Züfle et al., 2026, arXiv:2603.09881), CC BY 4.0.
Only public test audio; no new ASR models and no runtime changes.
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from time import perf_counter
from statistics import median
import numpy as np
from faster_whisper import WhisperModel
from huggingface_hub import snapshot_download
from evaluate_human_speech import MODELS, ARMS, get, sha, load_wav, normalize
from evaluate_acoustic_diagnosis import waveform, peak_rss_mib
from evaluate_voice import reject_network
from evaluate_bilingual_speech import wer
from mia_voice import LocalSpeech, MODEL_CACHE

ROOT=Path("instruction-fixtures")
DATASET="meetween/dowis"
API="https://datasets-server.huggingface.co/"
def api(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"MIA-public-QA/1"}),timeout=60) as res:
        return json.load(res)
def query(route,**kwargs):
    return api(API+route+"?"+urllib.parse.urlencode({"dataset":DATASET,"config":"default","split":"test",**kwargs}))
def pick(lang):
    # Select first documented short spoken summarization command, never based
    # on ASR output. Dataset-server revision is checked before/after acquisition
    # and exact selected audio SHA-256 and row metadata are recorded.
    cols=("audio_prompt_female_1","audio_prompt_male_1","audio_prompt_female_2","audio_prompt_male_2")
    def find(rows):
        for entry in rows:
            row=entry["row"]
            if (row.get("language"),row.get("task"),row.get("prompt_type"))!=(lang,"ssum","short"):continue
            for col in cols:
                v=row.get(col)
                if isinstance(v,list) and v and isinstance(v[0],dict) and v[0].get("src"):
                    return entry["row_idx"],row,col,v[0]["src"]
                if isinstance(v,dict) and v.get("src"):return entry["row_idx"],row,col,v["src"]
        return None
    try:
        q=query("filter",where=f'"language"=\'{lang}\' AND "task"=\'ssum\' AND "prompt_type"=\'short\'',offset=0,length=10)
        match=find(q["rows"])
        if match:return match
    except Exception as exc: print("Filter unavailable; deterministic rows fallback:",type(exc).__name__,flush=True)
    for offset in range(0,1400,100):
        q=query("rows",offset=offset,length=100)
        match=find(q["rows"])
        if match:return match
    raise RuntimeError("No public audio for "+lang)
def prepare():
    ROOT.mkdir(exist_ok=True)
    rev=api("https://huggingface.co/api/datasets/"+DATASET)["sha"]
    manifest=[]
    for lang in ("en","es"):
        idx,row,col,url=pick(lang)
        p=get(url,ROOT/(lang+".source"))
        out=ROOT/(lang+".wav")
        subprocess.run(["ffmpeg","-v","error","-y","-i",str(p),"-ac","1","-ar","16000","-c:a","pcm_s16le",str(out)],check=True)
        a,rate=load_wav(out)
        assert 0.25<=len(a)/16000<=20
        reference=row["text_prompt"]
        # Lock explicit action markers at acquisition, before any decode.
        action=r"\b(?:summari[sz]e|summary)\b" if lang=="en" else r"\b(?:resume|resuma|resumir|resumen|resumelo|resumala)\b"
        forbidden=r"\b(?:translate|transcribe)\b" if lang=="en" else r"\b(?:traduce|traducir|transcribe|transcribir)\b"
        assert re.search(action,normalize(reference,lang)),(lang,reference)
        item={"case":lang+"_instruction","language":lang,"reference":reference,"source_dataset":"https://huggingface.co/datasets/"+DATASET,
              "dataset_revision_at_acquisition":rev,"row_index":idx,"audio_column":col,"license":"CC-BY-4.0",
              "speaker_basis":"DOWIS human-recorded language label; regional accent unspecified",
              "source_file_sha256":sha(p),"file_sha256":sha(out),"file":out.name,"pcm":waveform(a),
              "action_regex":action,"forbidden_regex":forbidden}
        manifest.append(item);print(json.dumps({"instruction_fixture":item},ensure_ascii=False),flush=True)
    assert api("https://huggingface.co/api/datasets/"+DATASET)["sha"]==rev,"Dataset changed during acquisition"
    (ROOT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    for name,(repo,rev,expected) in MODELS.items():
        p=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE)))
        assert p.name==rev and sha(p/"model.bin")==expected
def run(name,repeat):
    sys.addaudithook(reject_network)
    repo,rev,expected=MODELS[name]
    p=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE),local_files_only=True))
    assert p.name==rev and sha(p/"model.bin")==expected
    speech=LocalSpeech(name,experimental_adaptive=False)
    start=perf_counter()
    speech.model=WhisperModel(str(p),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
    print(json.dumps({"instruction_model":name,"repeat":repeat,"revision":rev,"load_ms":(perf_counter()-start)*1000,
                      "load_rss_mib":peak_rss_mib()}),flush=True)
    cases=[]
    for row in json.loads((ROOT/"manifest.json").read_text()):
        p=ROOT/row["file"];assert sha(p)==row["file_sha256"]
        a,_=load_wav(p);assert waveform(a)==row["pcm"]
        cases.append((row,a))
        n=np.random.default_rng(422).normal(0,1,len(a)).astype(np.float32)
        n*=np.sqrt(np.mean(a*a)/(10*np.mean(n*n)))
        cases.append(({**row,"case":row["case"]+"_noise10"},np.clip(a+n,-1,1).astype(np.float32)))
    if repeat:cases.reverse()
    rows=[]
    for i,(row,a) in enumerate(cases):
        arms=list(ARMS)
        if repeat:arms.reverse()
        arms=arms[i:]+arms[:i]
        for arm,mode,multi in arms:
            lang=row["language"];selected=lang if mode=="explicit" else "auto"
            start=perf_counter()
            t,info,_=speech._decode(a,selected,vad=True,multilingual=multi,beam=5)
            ms=(perf_counter()-start)*1000
            n=normalize(t.text,lang)
            result={"model":name,"repeat":repeat,"case":row["case"],"arm":arm,"reference":row["reference"],"hypothesis":t.text,
                    "raw_wer":wer(row["reference"],t.text),"numeral_wer":wer(normalize(row["reference"],lang),n),
                    "action_pass":bool(re.search(row["action_regex"],n) and not re.search(row["forbidden_regex"],n)),
                    "exact":n==normalize(row["reference"],lang),"expected_language":lang,"reported_language":t.language,
                    "flag":bool(t.uncertain or t.language_probability<.75),"uncertain":list(t.uncertain),
                    "language_probability":t.language_probability,"decode_ms":ms,"first_decode":not rows,
                    "rss_mib":peak_rss_mib(),"pcm":waveform(a)}
            rows.append(result);print(json.dumps({"instruction_trial":result},ensure_ascii=False),flush=True)
    Path(f"{name}-{repeat}-instruction.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
def compare():
    rows=[];hashes=None
    for repeat in (0,1):
        for model in MODELS:
            r=json.loads(Path(f"{model}-{repeat}-instruction.json").read_text())
            m={(x["case"],x["arm"]):x["pcm"]["sha256"] for x in r}
            assert len(m)==16 and (hashes is None or hashes==m)
            hashes=m;rows+=r
    for model in MODELS:
        for arm,_,_ in ARMS:
            a=[x for x in rows if x["model"]==model and x["arm"]==arm]
            print(json.dumps({"instruction_summary":{"model":model,"arm":arm,"n":len(a),
                  "mean_raw_wer":sum(x["raw_wer"] for x in a)/len(a),"mean_numeral_wer":sum(x["numeral_wer"] for x in a)/len(a),
                  "action_pass":sum(x["action_pass"] for x in a),"exact":sum(x["exact"] for x in a),
                  "failed_action_flagged":sum(not x["action_pass"] and x["flag"] for x in a),
                  "warm_median_ms":median(x["decode_ms"] for x in a if not x["first_decode"]),
                  "peak_rss_mib":max(x["rss_mib"] for x in a)}}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["prepare","run","compare"])
    p.add_argument("--model",choices=MODELS);p.add_argument("--repeat",type=int,choices=[0,1],default=0)
    a=p.parse_args()
    if a.mode=="prepare":prepare()
    elif a.mode=="compare":compare()
    else:run(a.model,a.repeat)
