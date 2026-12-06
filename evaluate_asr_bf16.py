"""4C.3 isolated BF16 Qwen feasibility. No FP32 retry, no runtime changes."""
import argparse
import json
import os
from pathlib import Path
import sys
from time import perf_counter
from statistics import median
import zipfile
import numpy as np
from scipy.io import wavfile
from huggingface_hub import hf_hub_download,snapshot_download
from qa_memory_ceiling import attest,LIMIT
from evaluate_asr_candidates import (ROOT,MODELS,MODEL_CACHE,sha,load_wav,add,noise,
    download,log,evaluate,MIN_RMS,QREV,prepare_qwen,preflight)
from evaluate_acoustic_diagnosis import waveform,peak_rss_mib
from evaluate_voice import reject_network
from mia_voice import LocalSpeech

EVIDENCE=Path("docs/roadmaps/evidence/4c2/main-47686984655-candidate-evidence.jsonl")
# Fixed before decoding, representative short instructions, number/negation,
# two natural mixed clips, authentic regional clip and silence.
IDS=("dowis_en_short","dowis_es_short","dowis_es_short_noise10",
     "venezuela_female","en_quantity","es_quantity","miami_short","miami_neg_quantity","silence")
def prepare():
    import pyarrow.parquet as pq
    ROOT.mkdir(exist_ok=True)
    source={x["fixture"]["id"]:x["fixture"] for x in map(json.loads,EVIDENCE.read_text().splitlines()) if "fixture" in x}
    rows=[]
    for key in IDS:
        if key=="silence":
            p=ROOT/"silence.wav";wavfile.write(p,16000,np.zeros(32000,np.int16))
            a,_=load_wav(p)
            rows.append({"id":key,"file":p.name,"reference":"","language":None,
                "category":"silence","wav_sha256":sha(p),"pcm":waveform(a),"action":None})
            continue
        old=source[key]
        if key.endswith("_noise10"):
            noise(rows,next(r for r in rows if r["id"]=="dowis_es_short"))
            assert rows[-1]["id"]==key and rows[-1]["pcm"]==old["pcm"]
            continue
        p=ROOT/(key+".source")
        if "shard" in old:
            shard=Path(hf_hub_download("meetween/dowis",old["shard"],repo_type="dataset",revision=old["revision"]))
            assert sha(shard)==old["shard_sha256"]
            tab=pq.ParquetFile(shard).read_row_group(old["row_group"],columns=[old["audio_column"]])
            p.write_bytes(tab[old["audio_column"]][old["row_in_group"]].as_py()["bytes"])
        elif "member" in old:
            arc=download(old["source"],ROOT/"regional.zip",600*1024**2)
            assert sha(arc)==old["archive_sha256"]
            with zipfile.ZipFile(arc) as z:p.write_bytes(z.read(old["member"]))
            arc.unlink()
        else:
            p=download(old["source"],p,150*1024**2)
        assert sha(p)==old["source_sha256"]
        align=old.get("source_alignment_ms")
        new=add(rows,key,p,old["reference"],old["language"],old["category"],
                {k:v for k,v in old.items() if k not in ("id","file","reference","language","category","source_sha256","wav_sha256","pcm","action")},
                old["action"],start=align[0]/1000 if align else None,
                duration=(align[1]-align[0])/1000 if align else None)
        assert new["pcm"]==old["pcm"],key
    assert tuple(r["id"] for r in rows)==IDS
    (ROOT/"manifest.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    for name,(repo,rev,expected) in MODELS.items():
        p=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE)))
        assert p.name==rev and sha(p/"model.bin")==expected
        log("pinned_whisper",{"model":name,"revision":rev,"sha256":expected})
    prepare_qwen()
    log("coverage",{"frozen_anchors":len(rows),"new_paired_commands":0,
        "blocker":"No verified licensed or consented paired EN/ES action-quantity-negation recordings supplied; prior DOWIS scan found none. No claim of new slang coverage."})
def run(model,repeat):
    group=attest()
    assert int(os.environ["MIA_QA_LIMIT"])==LIMIT
    sys.addaudithook(reject_network)
    rows=json.loads((ROOT/"manifest.json").read_text())
    if repeat:rows.reverse()
    start=perf_counter()
    if model=="qwen_bf16":
        import torch
        from qwen_asr import Qwen3ASRModel
        torch.set_num_threads(4);torch.set_num_interop_threads(1)
        assert not torch.cuda.is_available()
        flags=Path("/proc/cpuinfo").read_text().splitlines()
        log("cpu",{"flags":next((s for s in flags if s.startswith("flags")),""),"torch":torch.__version__,"dtype":"bfloat16"})
        inv=json.loads(Path("qwen-inventory.json").read_text())
        p=Path(inv["path"])
        assert inv["revision"]==QREV and all(sha(p/f)==h for f,h in inv["sha256"].items())
        m=Qwen3ASRModel.from_pretrained(str(p),dtype=torch.bfloat16,device_map="cpu",max_inference_batch_size=1,max_new_tokens=256)
        params=list(m.model.parameters())
        assert params and all(p.device.type=="cpu" and p.dtype==torch.bfloat16 for p in params if p.is_floating_point())
        log("dtype_verified",{"dtype":"bfloat16","parameters":sum(p.numel() for p in params)})
        def decode(a):
            with torch.inference_mode():r=m.transcribe(audio=(a,16000),language=None)[0]
            return r.text,r.language,None,None
    else:
        from faster_whisper import WhisperModel
        repo,rev,expected=MODELS[model]
        p=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE),local_files_only=True))
        assert p.name==rev and sha(p/"model.bin")==expected
        m=LocalSpeech(model,experimental_adaptive=False)
        m.model=WhisperModel(str(p),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
        def decode(a):
            t,_,_=m._decode(a,"auto",vad=True,multilingual=True,beam=5)
            return t.text,t.language,t.language_probability,bool(t.uncertain or t.language_probability<.75)
    log("load",{"model":model,"repeat":repeat,"ms":(perf_counter()-start)*1000,
                "rss_mib":peak_rss_mib(),"cgroup_peak_bytes":int((group/"memory.peak").read_text())})
    with Path(f"{model}-{repeat}-4c3.jsonl").open("w") as f:
        for i,row in enumerate(rows):
            p=ROOT/row["file"];assert sha(p)==row["wav_sha256"]
            a,_=load_wav(p);assert waveform(a)==row["pcm"]
            t=perf_counter();hyp,lang,prob,flag=decode(a);ms=(perf_counter()-t)*1000
            actual={"english":"en","spanish":"es"}.get(str(lang).lower(),str(lang).lower())
            item={"model":model,"repeat":repeat,"case":row["id"],"reference":row["reference"],"hypothesis":hyp,
                  "language":lang,"expected_language":row["language"],
                  "language_pass":actual==row["language"] if row["language"] else None,
                  "probability":prob,"uncertainty_flag":flag,"ms":ms,"first":i==0,
                  "rss_mib":peak_rss_mib(),"cgroup_peak_bytes":int((group/"memory.peak").read_text()),
                  "pcm":row["pcm"],"production_rms_reject":row["pcm"]["rms"]<MIN_RMS,
                  **evaluate(row,hyp)}
            f.write(json.dumps(item,ensure_ascii=False)+"\n");f.flush();log("trial",item)
def compare():
    expected={x["id"]:x["pcm"]["sha256"] for x in json.loads((ROOT/"manifest.json").read_text())}
    failed=False
    for model in ("base","small","qwen_bf16"):
        rows=[]
        for rep in (0,1):
            p=Path(f"{model}-{rep}-4c3.jsonl")
            if not p.exists():failed=True;continue
            a=list(map(json.loads,p.read_text().splitlines()))
            if len(a)!=len(expected) or {x["case"]:x["pcm"]["sha256"] for x in a}!=expected:failed=True
            rows+=a
        if not rows:continue
        speech=[x for x in rows if x["reference"]]
        tally=lambda k:[sum(x[k] for x in rows if x[k] is not None),sum(x[k] is not None for x in rows)]
        log("summary",{"model":model,"rows":len(rows),"expected":2*len(expected),
            "raw_wer":sum(x["raw_wer"] for x in speech)/len(speech),
            "normalized_wer":sum(x["normalized_wer"] for x in speech)/len(speech),
            "exact":tally("exact"),"language":tally("language_pass"),"number":tally("number_pass"),
            "negation":tally("negation_pass"),"action":tally("action_pass"),"silence":tally("silence_pass"),
            "warm_median_ms":median(x["ms"] for x in rows if not x["first"]),
            "peak_rss_mib":max(x["rss_mib"] for x in rows),
            "observed_cgroup_peak_bytes":max(x["cgroup_peak_bytes"] for x in rows)})
    if failed:raise SystemExit("Incomplete matched comparison")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["prepare","run","compare"])
    p.add_argument("--model",choices=["base","small","qwen_bf16"]);p.add_argument("--repeat",type=int,choices=[0,1],default=0)
    a=p.parse_args()
    if a.mode=="prepare":prepare()
    elif a.mode=="compare":compare()
    else:run(a.model,a.repeat)
