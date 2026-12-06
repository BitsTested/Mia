"""4C.2 follow-up; isolated QA, no runtime changes.
Acquire public audio only; raw matched CPU auto-language ASR, separate processes.
FLEURS and Miami are small retained anchor subsets, not a repeat of the matrices.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path
from statistics import median
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from huggingface_hub import HfApi, hf_hub_download, snapshot_download
from evaluate_human_speech import MODELS, SOURCE, REV, sha, load_wav, normalize
from evaluate_acoustic_diagnosis import waveform, peak_rss_mib
from evaluate_bilingual_speech import wer, words
from evaluate_voice import reject_network
from mia_voice import LocalSpeech, MIN_RMS, MODEL_CACHE

ROOT=Path("candidate-fixtures")
QREPO="Qwen/Qwen3-ASR-0.6B"
QREV="c4468bdb552ddc559e464f6081e22dd4034f2e68"
QROOT=Path("qa-qwen-cache")
MIB=1024**2
GIB=1024**3
NEG={"en":r"\b(?:not|never|no|without|don't|cannot|can't)\b","es":r"\b(?:no|nunca|sin|tampoco|jamas)\b"}
NUM={"en":r"\b(?:[0-9]+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|forty|fifty|hundred)\b",
     "es":r"\b(?:[0-9]+|cero|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|veinte|treinta|cuarenta|cincuenta|cien|ciento)\b"}
ACTIONS={
 "en":{"summary":r"\b(?:summari[sz]\w*|summary|summaries)\b","transcribe":r"\b(?:transcrib\w*|transcription)\b","translate":r"\b(?:translat\w*)\b"},
 "es":{"summary":r"\b(?:resum\w*|sinteti[sz]\w*|sintesis)\b","transcribe":r"\b(?:transcri\w*)\b","translate":r"\b(?:traduc\w*|tradu[zc]\w*)\b"}
}
def log(key,val):
    print(json.dumps({key:val},ensure_ascii=False),flush=True)
def download(url,p,limit=600*MIB):
    req=urllib.request.Request(url,headers={"User-Agent":"MIA-public-QA/1"})
    with urllib.request.urlopen(req,timeout=90) as resp,p.open("wb") as f:
        total=0
        while True:
            block=resp.read(MIB)
            if not block: break
            total+=len(block)
            if total>limit: raise RuntimeError("Download exceeded ceiling: "+url)
            f.write(block)
    return p
def add(rows,name,source_path,ref,lang,category,provenance,action=None,start=None,duration=None):
    dst=ROOT/(name+".wav")
    cmd=["ffmpeg","-v","error","-y"]
    if start is not None: cmd+=["-ss",str(start)]
    cmd+=["-i",str(source_path)]
    if duration is not None: cmd+=["-t",str(duration)]
    cmd+=["-ac","1","-ar","16000","-c:a","pcm_s16le",str(dst)]
    subprocess.run(cmd,check=True,timeout=90)
    a,_=load_wav(dst)
    if not .25<=len(a)/16000<=20: raise ValueError("Duration outside QA limit "+name)
    row={"id":name,"file":dst.name,"reference":ref,"language":lang,"category":category,
         "source_sha256":sha(source_path),"wav_sha256":sha(dst),"pcm":waveform(a),
         "action":action,**provenance}
    rows.append(row);log("fixture",row)
    return row
def noise(rows,row):
    a,_=load_wav(ROOT/row["file"])
    n=np.random.default_rng(422).normal(0,1,len(a)).astype(np.float32)
    n*=np.sqrt(np.mean(a*a)/(10*np.mean(n*n)))
    b=np.clip(a+n,-1,32767/32768)
    dst=ROOT/(row["id"]+"_noise10.wav")
    wavfile.write(dst,16000,np.rint(b*32768).astype(np.int16))
    a,_=load_wav(dst)
    item={**row,"id":row["id"]+"_noise10","file":dst.name,"wav_sha256":sha(dst),
          "pcm":waveform(a),"category":"command_noise","derived":"seed 422, 10 dB white noise before clipping"}
    rows.append(item);log("fixture",item)
def dowis(rows):
    import pyarrow.parquet as pq
    repo="meetween/dowis"
    api=HfApi()
    info=api.dataset_info(repo,files_metadata=True)
    rev=info.sha
    lic=info.card_data.license
    if lic!="cc-by-4.0": raise RuntimeError("Unexpected DOWIS license "+str(lic))
    files=sorted(s.rfilename for s in info.siblings if s.rfilename.startswith("data/test-") and s.rfilename.endswith(".parquet"))
    if not files: raise RuntimeError("No official test parquet files")
    sizes={s.rfilename:s.size for s in info.siblings}
    if sum(sizes[f] or 0 for f in files)>2200*MIB: raise RuntimeError("DOWIS source exceeds storage budget")
    log("dowis_source",{"revision":rev,"files":files,"sizes":{f:sizes[f] for f in files},"license":lic,
                        "previous_error":"datasets-server rows HTTP 422; direct official shards"})
    chosen={}
    columns=["text_prompt","language","task","prompt_type"]
    audio_cols=["audio_prompt_female_1","audio_prompt_male_1","audio_prompt_female_2","audio_prompt_male_2"]
    # Pre-decode deterministic selection: first short summary for each language,
    # first action with a number and negation, or separate first number/negation.
    # Scan only metadata; read audio only from selected row groups.
    for file in files:
        p=Path(hf_hub_download(repo,file,repo_type="dataset",revision=rev))
        parquet=pq.ParquetFile(p)
        for group in range(parquet.num_row_groups):
            metadata=parquet.read_row_group(group,columns=columns).to_pylist()
            candidates=[]
            for i,row in enumerate(metadata):
                lang=row["language"]
                if lang not in ("en","es"): continue
                ref=row["text_prompt"]; n=normalize(ref,lang)
                actions=[k for k,pat in ACTIONS[lang].items() if re.search(pat,n)]
                if len(actions)!=1: continue
                act=actions[0]
                short=str(row["prompt_type"]).lower()=="short" and act=="summary"
                neg=bool(re.search(NEG[lang],n));num=bool(re.search(NUM[lang],n))
                kinds=[]
                if short:kinds.append("short")
                if neg and num:kinds.append("negative_quantity")
                if neg:kinds.append("negation")
                if num:kinds.append("quantity")
                for kind in kinds:
                    if (lang,kind) not in chosen:candidates.append((i,lang,kind,ref,act))
            if not candidates: continue
            # Arrow row group may be large; select one column at a time.
            for col in audio_cols:
                table=parquet.read_row_group(group,columns=[col])
                for i,lang,kind,ref,act in candidates:
                    if (lang,kind) in chosen:continue
                    a=table[col][i].as_py()
                    if not a or not a.get("bytes"):continue
                    source=ROOT/(f"dowis_{lang}_{kind}.source")
                    source.write_bytes(a["bytes"])
                    try:
                        row=add(rows,f"dowis_{lang}_{kind}",source,ref,lang,"command",
                            {"source_dataset":"https://huggingface.co/datasets/"+repo,"revision":rev,
                             "shard":file,"shard_sha256":sha(p),"row_group":group,"row_in_group":i,
                             "audio_column":col,"source_audio_path":a.get("path"),"license":"CC-BY-4.0",
                             "speaker_basis":"DOWIS recorded human prompt; individual accent unknown"},act)
                    except ValueError as e:
                        log("skipped_fixture",{"lang":lang,"kind":kind,"reason":str(e)})
                        continue
                    chosen[lang,kind]=row
                del table
            if all((l,k) in chosen for l in ("en","es") for k in ("short","negative_quantity")):break
        if all((l,k) in chosen for l in ("en","es") for k in ("short","negative_quantity")):break
    for lang in ("en","es"):
        if (lang,"short") in chosen:noise(rows,chosen[lang,"short"])
    log("dowis_coverage",{l:[k for ll,k in chosen if ll==l] for l in ("en","es")})
    if not all((l,"short") in chosen for l in ("en","es")):raise RuntimeError("Short commands missing from official shards")
def venezuela(rows):
    # Official SLR75 volunteer dataset; CC BY-SA 4.0; not a locale inference.
    base="https://www.openslr.org/resources/75/"
    for sex in ("female","male"):
        t=download(base+"line_index_"+sex+".tsv",ROOT/(sex+".tsv"),MIB)
        entries=[]
        for line in t.read_text(encoding="utf-8-sig").splitlines():
            a=line.split("\t",1)
            if len(a)==2 and a[0] and a[1]:entries.append((a[0],a[1]))
        ranked=sorted(entries,key=lambda x:(len(words(x[1])),x[0]))
        usable=[x for x in ranked if 4<=len(words(x[1]))<=12]
        fid,ref=next((x for x in usable if re.search(NEG["es"],normalize(x[1],"es")) and re.search(NUM["es"],normalize(x[1],"es"))),None) or next(x for x in usable if re.search(NUM["es"],normalize(x[1],"es")))
        z=download(base+"es_ve_"+sex+".zip",ROOT/(sex+".zip"),600*MIB)
        with zipfile.ZipFile(z) as archive:
            names=[n for n in archive.namelist() if Path(n).stem==Path(fid).stem and n.lower().endswith(".wav")]
            if len(names)!=1:raise RuntimeError("SLR75 clip lookup "+repr((fid,names)))
            source=ROOT/(sex+".source")
            source.write_bytes(archive.read(names[0]))
        add(rows,"venezuela_"+sex,source,ref,"es","regional",
            {"source":base+"es_ve_"+sex+".zip","archive_sha256":sha(z),"index_sha256":sha(t),"member":names[0],
             "source_dataset":"https://www.openslr.org/75/","license":"CC-BY-SA-4.0",
             "speaker_basis":"SLR75 Venezuelan Spanish volunteer corpus, "+sex+" partition; no identity inferred"})
        z.unlink()
def anchors(rows):
    # Exact previously preserved test sources, two quantity/negation anchors
    # and two natural code-switch anchors only; matched across all three models.
    for name,file,ref,lang,expected in [
        ("en_quantity","en_us/en_us_0256.wav","if you only go ashore using shipboard excursions you will not need a separate visa as of 2009","en","17927b65d3b185ef832fc2eaac4782bf7efdcf710e635d783a58401df54a32ae"),
        ("es_quantity","es_419/es_419_0036.wav","si únicamente desembarca durante excursiones a bordo no es necesario contar con una visa por separado desde 2009","es","4e94cea5293ecc3a8c76a679a18e26a8881bf5347dff4cd725b28f550847d83a")]:
        p=download(SOURCE+file,ROOT/(name+".source"),10*MIB)
        assert sha(p)==expected
        add(rows,name,p,ref,lang,"retained_anchor",{"source":SOURCE+file,"revision":REV,"license":"CC-BY-4.0"})
    url="https://bangortalk.bangor.ac.uk/herring1.mp3"
    p=download(url,ROOT/"miami.source",150*MIB)
    assert sha(p)=="696278e8517f2ea0edb04c17d928e722d1d8c015e7923a373c5bc67a82af9126"
    for name,start,stop,ref in [("miami_short",141933,143812,"porque it's a lot cheaper"),
                               ("miami_neg_quantity",1458784,1461299,"and no habían pasado diez minutos")]:
        add(rows,name,p,ref,None,"natural_mixed",{"source":url,"license":"GPL-3.0-or-later",
              "source_alignment_ms":[start,stop],"transcript_blob":"64d7f94181fc72c1a01fc8973ed3555a72b795a7",
              "source_dataset":"Bangor Miami Corpus DOI 10.21415/T5J01D"},start=start/1000,duration=(stop-start)/1000)
def prepare():
    ROOT.mkdir(exist_ok=True)
    rows=[];fail=[]
    for f in (dowis,venezuela,anchors):
        try:f(rows)
        except Exception as e:
            fail.append({"source":f.__name__,"type":type(e).__name__,"reason":str(e)})
            log("acquisition_blocker",fail[-1])
        # Preserve partial sources even if another fails.
        (ROOT/"manifest.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
    # No private uploads or NC-only Philadelphia recording without verified
    # permission for this project; consented local speech remains an open gate.
    fail.append({"source":"Philadelphia","reason":"Speech Accent Archive CC BY-NC-SA 4.0; no confirmed noncommercial use permission for project, no consented local recordings supplied"})
    p=ROOT/"silence.wav";wavfile.write(p,16000,np.zeros(32000,np.int16))
    a,_=load_wav(p)
    rows.append({"id":"silence","file":p.name,"reference":"","language":None,"category":"silence",
                 "wav_sha256":sha(p),"pcm":waveform(a),"action":None,"derived":"digital zeros"})
    (ROOT/"manifest.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
    (ROOT/"blockers.json").write_text(json.dumps(fail,indent=2),encoding="utf-8")
    assert len(rows)>1,"No authentic audio"
    for name,(repo,rev,expected) in MODELS.items():
        p=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE)))
        assert p.name==rev and sha(p/"model.bin")==expected
        log("pinned_whisper",{"model":name,"revision":rev,"sha256":expected})
def preflight():
    import psutil
    mem=psutil.virtual_memory();disk=shutil.disk_usage(".")
    report={"total_mib":mem.total/MIB,"available_mib":mem.available/MIB,"disk_free_mib":disk.free/MIB,
            "process_rss_limit_mib":5632,"free_ram_floor_mib":2048,"cpu_threads":4,
            "storage_free_floor_mib":8192,"host":sys.platform,"qwen_revision":QREV}
    log("preflight",report)
    if mem.available<6*GIB or disk.free<8*GIB:raise RuntimeError("QA Qwen preflight refused: <6 GiB RAM available or <8 GiB storage free")
def prepare_qwen():
    preflight()
    info=HfApi().model_info(QREPO,revision=QREV,files_metadata=True)
    assert info.sha==QREV and info.card_data.license=="apache-2.0"
    weights=[s for s in info.siblings if s.rfilename.endswith(".safetensors")]
    assert weights and all(s.lfs and s.lfs.sha256 for s in weights)
    total=sum(s.size for s in weights)
    if total>2300*MIB:raise RuntimeError("Qwen weight ceiling exceeded")
    p=Path(snapshot_download(QREPO,revision=QREV,cache_dir=str(QROOT),
        allow_patterns=["*.json","*.safetensors","*.txt","*.md","*.jinja","LICENSE*"]))
    assert p.name==QREV
    inventory={s.rfilename:sha(p/s.rfilename) for s in weights}
    assert all(inventory[s.rfilename]==s.lfs.sha256 for s in weights)
    meta={"repo":QREPO,"revision":QREV,"license":"Apache-2.0","weight_bytes":total,"sha256":inventory,"path":str(p)}
    Path("qwen-inventory.json").write_text(json.dumps(meta,indent=2))
    log("qwen_inventory",meta)
def norm_mixed(t):
    return normalize(t,"es")
def evaluate(row,hyp):
    ref=row["reference"];lang=row["language"] or "es"
    a=normalize(ref,lang);b=normalize(hyp,lang)
    neg=NEG[lang];num=NUM[lang]
    # Number token sequence proxy only, not arithmetic; exact whole-utterance
    # separate. 2009 normalized consistently. Do not claim general semantics.
    expected_numbers=re.findall(num,a);actual_numbers=re.findall(num,b)
    expected_neg=bool(re.search(neg,a));actual_neg=bool(re.search(neg,b))
    action=row.get("action")
    action_ok=None if not action else bool(re.search(ACTIONS[lang][action],b)) and not any(re.search(pat,b) for k,pat in ACTIONS[lang].items() if k!=action)
    return {"raw_wer":wer(ref,hyp),"normalized_wer":wer(a,b),"exact":a==b,
            "number_expected":expected_numbers,"number_observed":actual_numbers,
            "number_pass":expected_numbers==actual_numbers if expected_numbers else None,
            "negation_expected":expected_neg,"negation_observed":actual_neg,
            "negation_pass":expected_neg==actual_neg if expected_neg or action else None,
            "action_pass":action_ok,"silence_pass":not hyp.strip() if row["category"]=="silence" else None}
def run(model,repeat):
    sys.addaudithook(reject_network)
    rows=json.loads((ROOT/"manifest.json").read_text())
    if repeat:rows.reverse()
    start=time.perf_counter()
    if model=="qwen":
        import torch
        from qwen_asr import Qwen3ASRModel
        torch.set_num_threads(4);torch.set_num_interop_threads(1)
        assert not torch.cuda.is_available()
        meta=json.loads(Path("qwen-inventory.json").read_text())
        p=Path(meta["path"]);assert all(sha(p/f)==h for f,h in meta["sha256"].items())
        m=Qwen3ASRModel.from_pretrained(str(p),dtype=torch.float32,device_map="cpu",max_inference_batch_size=1,max_new_tokens=256)
        def decode(a):
            with torch.inference_mode():result=m.transcribe(audio=(a,16000),language=None)[0]
            return result.text,result.language,None,None
        identity=meta
    else:
        from faster_whisper import WhisperModel
        repo,rev,expected=MODELS[model]
        p=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE),local_files_only=True))
        assert p.name==rev and sha(p/"model.bin")==expected
        m=LocalSpeech(model,experimental_adaptive=False)
        m.model=WhisperModel(str(p),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
        def decode(a):
            t,info,_=m._decode(a,"auto",vad=True,multilingual=True,beam=5)
            return t.text,t.language,t.language_probability,bool(t.uncertain or t.language_probability<.75)
        identity={"revision":rev,"sha256":expected}
    log("load",{"model":model,"repeat":repeat,"ms":(time.perf_counter()-start)*1000,
                "rss_mib":peak_rss_mib(),"identity":identity})
    out=Path(f"{model}-{repeat}-candidate.jsonl")
    with out.open("w",encoding="utf-8") as f:
        for i,row in enumerate(rows):
            p=ROOT/row["file"];assert sha(p)==row["wav_sha256"]
            a,_=load_wav(p);assert waveform(a)==row["pcm"]
            t0=time.perf_counter();hyp,lang,prob,flag=decode(a)
            elapsed=(time.perf_counter()-t0)*1000
            result={"model":model,"repeat":repeat,"case":row["id"],"category":row["category"],
                    "reference":row["reference"],"hypothesis":hyp,"language":lang,"probability":prob,
                    "uncertainty_flag":flag,"ms":elapsed,"first":i==0,"rss_mib":peak_rss_mib(),
                    "pcm":row["pcm"],"production_rms_reject":row["pcm"]["rms"]<MIN_RMS,
                    **evaluate(row,hyp)}
            f.write(json.dumps(result,ensure_ascii=False)+"\n");f.flush();log("trial",result)
def supervise(model,repeat):
    import psutil
    # Separate worker: monitor actual RSS including children and host memory;
    # terminate rather than continue on resource pressure. No user device.
    proc=subprocess.Popen([sys.executable,__file__,"run","--model",model,"--repeat",str(repeat)])
    p=psutil.Process(proc.pid);peak=0;start=time.monotonic()
    while proc.poll() is None:
        try:
            rss=sum(q.memory_info().rss for q in [p]+p.children(recursive=True) if q.is_running())
            peak=max(peak,rss)
            if rss>5632*MIB or psutil.virtual_memory().available<2*GIB or time.monotonic()-start>720:
                log("resource_stop",{"model":model,"repeat":repeat,"rss_mib":rss/MIB,"available_mib":psutil.virtual_memory().available/MIB})
                proc.kill();proc.wait();raise RuntimeError("Resource ceiling or wall time exceeded")
        except psutil.NoSuchProcess:pass
        time.sleep(.25)
    log("supervised_peak",{"model":model,"repeat":repeat,"rss_mib":peak/MIB,"exit":proc.returncode})
    if proc.returncode:raise SystemExit(proc.returncode)
def compare():
    manifests=json.loads((ROOT/"manifest.json").read_text())
    expected={r["id"]:r["pcm"]["sha256"] for r in manifests}
    for model in ("base","small","qwen"):
        rows=[]
        for repeat in (0,1):
            p=Path(f"{model}-{repeat}-candidate.jsonl")
            if not p.exists():continue
            a=[json.loads(l) for l in p.read_text().splitlines()]
            assert all(expected[x["case"]]==x["pcm"]["sha256"] for x in a)
            if len(a)!=len(expected):log("partial_repeat",{"model":model,"repeat":repeat,"count":len(a),"expected":len(expected)})
            rows+=a
        if not rows:continue
        def tally(key):
            a=[x[key] for x in rows if x[key] is not None];return [sum(a),len(a)]
        speech=[x for x in rows if x["category"]!="silence"]
        log("summary",{"model":model,"count":len(rows),"expected":2*len(expected),
             "mean_raw_wer":sum(x["raw_wer"] for x in speech)/len(speech),
             "mean_normalized_wer":sum(x["normalized_wer"] for x in speech)/len(speech),
             "exact":tally("exact"),"number":tally("number_pass"),"negation":tally("negation_pass"),
             "action":tally("action_pass"),"silence":tally("silence_pass"),
             "warm_median_ms":median(x["ms"] for x in rows if not x["first"]),
             "peak_rss_mib":max(x["rss_mib"] for x in rows)})
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["prepare","preflight","prepare-qwen","run","supervise","compare"])
    p.add_argument("--model",choices=["base","small","qwen"]);p.add_argument("--repeat",type=int,choices=[0,1],default=0)
    a=p.parse_args()
    if a.mode=="prepare":prepare()
    elif a.mode=="preflight":preflight()
    elif a.mode=="prepare-qwen":prepare_qwen()
    elif a.mode=="compare":compare()
    elif a.mode=="supervise":supervise(a.model,a.repeat)
    else:run(a.model,a.repeat)
