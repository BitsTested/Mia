"""1E-C.2B same PCM, bounded CPU threading and quantized backend comparison.
Not physical or equivalent quantization/backend isolation across engines.
"""
import argparse,hashlib,io,json,os,platform,resource,subprocess,sys,time,zipfile
from pathlib import Path
from time import perf_counter,process_time
import numpy as np
import psutil
import requests
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"qa/1ec"),str(ROOT/"qa/1ec2_asr")]
from compare import model_path,read_pcm,hashfile
from evaluate_speech import metrics,stats,save_wave
from evaluate_voice import sample,reject_network
from mia_voice import LocalSpeech
from faster_whisper import WhisperModel
SOURCE=ROOT/"docs/roadmaps/evidence/092-1ec/archives"
ARCHIVES=[("mia-1ec2-synthetic.zip","fea7d81afe7357d14d42b3914670d6432ff325dd15738f5490cc2a787e926299"),("mia-1ec2a-human.zip","42543c8032a13db81582edcb4be5b59060c26ff7359302713b0342b1e5c57c11")]
IDS={"P1","P2","P3","P5","P7","P10","N06","N13","N15","M8","S1","CONTROL-silence"}
CPP_SHA="ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"
def prepare(out):
    out.mkdir(parents=True,exist_ok=True);audio=out/"audio";audio.mkdir(exist_ok=True)
    cases=[]
    for name,digest in ARCHIVES:
        source=SOURCE/name;assert hashfile(source)==digest
        with zipfile.ZipFile(source) as z:
            assert z.testzip() is None
            manifest=json.loads(z.read("corpus/corpus.json"))
            for c in manifest["cases"]:
                if c["corpus"]!="slr75" and c["id"] not in IDS:continue
                fn=c["id"]+".wav";data=z.read("corpus/audio/"+fn)
                assert hashlib.sha256(data).hexdigest()==manifest["audio_sha256"][fn]
                (audio/fn).write_bytes(data);cases.append(c)
    novel=json.loads(Path(__file__).with_name("heldout.json").read_text())["cases"]
    for i,c in enumerate(novel):
        parts=[sample(out/"temp.wav",v,t) for v,t in c["parts"]]
        sig=np.concatenate([x for j,p in enumerate(parts) for x in ((np.zeros(2400,dtype=np.float32),p) if j else (p,))])
        if c["condition"]=="quiet":sig*=.22
        if c["condition"]=="noise":sig+=np.random.default_rng(20261210+i).normal(0,.009,len(sig)).astype(np.float32)
        save_wave(audio/(c["id"]+".wav"),sig);cases.append(c)
    (out/"temp.wav").unlink(missing_ok=True)
    assert len(cases)==36 and len({c["id"] for c in cases})==36
    # Same fixed order and waveform hashes for all arms.
    cases.sort(key=lambda c:hashlib.sha256(("1EC2B:"+c["id"]).encode()).hexdigest())
    (out/"corpus.json").write_text(json.dumps(dict(cases=cases,audio_sha256={p.name:hashfile(p) for p in audio.glob("*.wav")},
        source_archives=ARCHIVES,heldout_sha256=hashfile(Path(__file__).with_name("heldout.json")),
        caveat="12 prior critical/control + 12 licensed human +12 new synthetic; no claims of unique speakers; human original attribution in source archive"),ensure_ascii=False,indent=2))
def run_arm(corpus,out,arm,exe=None,weights=None):
    out.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((corpus/"corpus.json").read_text())
    for p,d in manifest["audio_sha256"].items():assert hashfile(corpus/"audio"/p)==d
    proc=None;log=None;speech=None
    try:
        begin=perf_counter();threads=2 if arm=="small2" else 4
        if arm=="cppq5cpu":
            assert hashfile(weights)==CPP_SHA
            log=(out/"server.log").open("w")
            cmd=[str(exe.resolve()),"-m",str(weights.resolve()),"-t","4","-bs","5","-l","auto","-ng","--host","127.0.0.1","--port","18080"]
            proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
            client=requests.Session();client.trust_env=False
            for _ in range(120):
                if proc.poll() is not None:raise RuntimeError("server exited")
                try:
                    if client.get("http://127.0.0.1:18080/",timeout=1).status_code==200:break
                except requests.RequestException:pass
                time.sleep(.25)
            else:raise RuntimeError("server readiness timeout")
            def decode(path):
                with path.open("rb") as f:
                    r=client.post("http://127.0.0.1:18080/inference",files={"file":(path.name,f,"audio/wav")},
                        data={"response_format":"verbose_json","temperature":"0.0","temperature_inc":"0.2","language":"auto"},timeout=120)
                r.raise_for_status();raw=r.json();return raw.get("text","").strip(),raw.get("language"),None,[],raw
            backend="whisper.cpp v1.8.3 CPU Q5_1; VAD off, upstream no_context=true, decoder differs; different hosted run from faster-whisper arms"
            modelbytes=weights.stat().st_size;modelhash=hashfile(weights);pid=proc.pid
        else:
            sys.addaudithook(reject_network)
            name="base" if arm=="base4" else "small"
            path=model_path(name,True);speech=LocalSpeech(name)
            speech.model=WhisperModel(str(path),device="cpu",compute_type="int8",cpu_threads=threads,local_files_only=True)
            def decode(path):
                t=speech.transcribe(read_pcm(path),"auto");return t.text,t.language,t.language_probability,list(t.uncertain),None
            backend="CTranslate2 CPU INT8 production VAD/decoder"
            modelbytes=(path/"model.bin").stat().st_size;modelhash=hashfile(path/"model.bin");pid=os.getpid()
        load=(perf_counter()-begin)*1000
        process=psutil.Process(pid)
        initial_rss=process.memory_info().rss
        # Silence warmup on same fixture, excluded from scored timing.
        begin=perf_counter();decode(corpus/"audio/CONTROL-silence.wav");warmup=(perf_counter()-begin)*1000
        meta=dict(arm=arm,backend=backend,threads=threads,model_bytes=modelbytes,model_sha256=modelhash,
            load_ms=load,warmup_ms=warmup,rss_after_load_bytes=initial_rss,platform=platform.platform(),
            cpu_affinity=sorted(os.sched_getaffinity(0)),corpus_sha256=hashfile(corpus/"corpus.json"),
            note="RSS snapshots after decode, not peak for cpp; Python high-water only for in-process arms. No GPU claim.")
        (out/"manifest.json").write_text(json.dumps(meta,indent=2));print(json.dumps(meta),flush=True)
        rows=[]
        for c in manifest["cases"]:
            start=perf_counter();cpu=process.cpu_times()
            row={k:c[k] for k in ("id","group","corpus","reference","expected_language","condition")};row["arm"]=arm
            try:
                text,lang,prob,uncertain,raw=decode(corpus/"audio"/(c["id"]+".wav"))
                row.update(status="completed",transcript=text,language=lang,language_probability=prob,uncertain=uncertain,
                    language_correct=None if c["expected_language"] is None else lang==c["expected_language"],**metrics(c["reference"],text))
                if raw is not None:row["backend_raw"]=raw
            except Exception as e:row.update(status="error",error=type(e).__name__,detail=str(e)[:300])
            t=process.cpu_times()
            row.update(wall_ms=(perf_counter()-start)*1000,cpu_ms=1000*(t.user+t.system-cpu.user-cpu.system),
                rss_bytes=process.memory_info().rss,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if proc is None else None)
            rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
            with (out/"rows.jsonl").open("a",encoding="utf8") as f:f.write(json.dumps(row,ensure_ascii=False)+"\n")
        summary={}
        for scope in sorted({x["corpus"] for x in rows}):
            subset=[x for x in rows if x["corpus"]==scope];valid=[x for x in subset if x["status"]=="completed"]
            summary[scope]=dict(n=len(subset),completed=len(valid),wer=sum(x["word_edits"] for x in valid)/max(1,sum(x["reference_words"] for x in valid)),
                exact=sum(x["literal_exact"] for x in valid),language_correct=sum(x["language_correct"] is True for x in valid),
                language_scored=sum(x["language_correct"] is not None for x in valid),wall_ms=stats([x["wall_ms"] for x in valid]),
                max_sampled_rss_bytes=max(x["rss_bytes"] for x in subset))
        (out/"summary.json").write_text(json.dumps(summary,indent=2));print(json.dumps(dict(arm=arm,summary=summary)),flush=True)
        return int(any(x["status"]!="completed" for x in rows))
    finally:
        if proc is not None:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        if log:log.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("action",choices=["prepare","run"]);a.add_argument("--corpus",type=Path,required=True);a.add_argument("--out",type=Path)
    a.add_argument("--arm",choices=["base4","small4","small2","cppq5cpu"]);a.add_argument("--exe",type=Path);a.add_argument("--weights",type=Path);x=a.parse_args()
    if x.action=="prepare":prepare(x.corpus);return 0
    return run_arm(x.corpus,x.out,x.arm,x.exe,x.weights)
if __name__=="__main__":raise SystemExit(main())
