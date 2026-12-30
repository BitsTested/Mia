"""Matched actual hosted CPU neural generation + ASR contention.
Separate local processes; no physical Ally, GPU or complete production pipeline
claim. Uses real pinned models and a standalone real Tk keyboard.
"""
import hashlib,importlib.util,json,multiprocessing as mp,os,queue,sys,threading,time,urllib.request
from pathlib import Path
from time import perf_counter
import psutil
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"qa/k01")]
PIN="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
URL="http://127.0.0.1:11434"
MODEL="qwen3:4b-instruct-2507-q4_K_M"

def asr_worker(start,stop,events):
    try:
        from evaluate_integrated_speech import PIN,SHA
        from evaluate_voice import sample,reject_network
        from mia_voice import LocalSpeech,MODEL_CACHE
        from huggingface_hub import snapshot_download
        from faster_whisper import WhisperModel
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            signal=sample(Path(d)/"utterance.wav","es-419","Buenos días. Por favor abre la puerta.")
        sys.addaudithook(reject_network)
        path=Path(snapshot_download(repo_id="Systran/faster-whisper-base",revision=PIN,cache_dir=str(MODEL_CACHE),local_files_only=True))
        assert hashlib.sha256((path/"model.bin").read_bytes()).hexdigest()==SHA
        s=LocalSpeech()
        t=perf_counter()
        s.model=WhisperModel(str(path),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
        events.put(dict(kind="asr_ready",load_ms=(perf_counter()-t)*1000,model_sha256=SHA,pid=os.getpid()))
        if not start.wait(120):raise RuntimeError("start barrier timeout")
        for i in range(80):
            if stop.is_set():break
            t=perf_counter();r=s.transcribe(signal,"es");end=perf_counter()
            events.put(dict(kind="asr_decode",index=i,start=t,end=end,wall_ms=(end-t)*1000,text=r.text,
                rss_bytes=psutil.Process().memory_info().rss))
    except Exception as e:events.put(dict(kind="asr_error",error=type(e).__name__,detail=str(e)[:300]))
    finally:events.put(dict(kind="asr_finished"))

def get_json(path,data=None):
    body=None if data is None else json.dumps(data).encode()
    req=urllib.request.Request(URL+path,data=body,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=240) as r:return json.load(r)

def llm_worker(events):
    try:
        start=perf_counter();events.put(dict(kind="llm_start",start=start))
        r=get_json("/api/chat",dict(model=MODEL,stream=False,keep_alive="5m",messages=[
            dict(role="user",content="Explain how plants grow, in a clear paragraph with five examples.")],
            options=dict(num_thread=4,num_gpu=0,num_ctx=8192,num_predict=128,temperature=.2,seed=42)))
        end=perf_counter()
        events.put(dict(kind="llm_finished",start=start,end=end,wall_ms=(end-start)*1000,
            response=r.get("message",{}).get("content"),metrics={k:r.get(k) for k in ("load_duration","prompt_eval_count","prompt_eval_duration","eval_count","eval_duration")}))
    except Exception as e:events.put(dict(kind="llm_error",error=type(e).__name__,detail=str(e)[:300]))

def main():
    out=Path("evidence-k01a-load");out.mkdir(exist_ok=True)
    spec=importlib.util.spec_from_file_location("k01a_practical",ROOT/"qa/k01a_practical/examine.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    from examine import candidate,summary
    cases=json.loads((ROOT/"qa/k01a_practical/words.json").read_text())["cases"][::7]
    assert len(cases)==9
    inventory=get_json("/api/tags");m=next(x for x in inventory["models"] if x["name"]==MODEL)
    assert m["digest"].removeprefix("sha256:")==PIN
    warm=get_json("/api/chat",dict(model=MODEL,stream=False,keep_alive="5m",messages=[dict(role="user",content="Reply OK.")],
        options=dict(num_thread=4,num_gpu=0,num_ctx=8192,num_predict=8)))
    ctx=mp.get_context("spawn");start=ctx.Event();stop=ctx.Event();events=ctx.Queue();llm_events=queue.Queue()
    proc=ctx.Process(target=asr_worker,args=(start,stop,events));proc.start()
    h=None;rows=[];work=[]
    def save():
        (out/"rows.json").write_text(json.dumps(dict(rows=rows,workload=work,model_digest=PIN,warmup={k:warm.get(k) for k in ("load_duration","eval_count")}),ensure_ascii=False,indent=2))
    def collect():
        for q in (events,llm_events):
            while True:
                try:e=q.get_nowait();work.append(e);print(json.dumps(e,ensure_ascii=False),flush=True)
                except queue.Empty:break
        save()
    try:
        deadline=time.monotonic()+90
        while time.monotonic()<deadline:
            collect()
            if any(e["kind"]=="asr_ready" for e in work):break
            if any(e["kind"]=="asr_error" for e in work):raise RuntimeError("ASR setup failed")
            time.sleep(.1)
        else:raise RuntimeError("ASR readiness timeout")
        h=module.Practical(candidate)
        def run_arm(arm):
            for c in cases:
                h.reset();t=perf_counter()
                r={**c,**h.gesture(c),"arm":arm,"group":"swipe","start":t,"end":perf_counter()}
                r["ui_rss_bytes"]=psutil.Process().memory_info().rss;r["available_system_bytes"]=psutil.virtual_memory().available
                rows.append(r);print(json.dumps(r,ensure_ascii=False),flush=True);collect()
            h.reset()
            for i,ch in enumerate("holañhelloé123?!"):
                old=h.entry.get();t=perf_counter();h.tap(ch);end=perf_counter()
                r=dict(id=f"T{i:02d}",arm=arm,group="tap",expected=old+ch,actual=h.entry.get(),passed=h.entry.get()==old+ch,
                    start=t,end=end,wall_ms=(end-t)*1000,ui_rss_bytes=psutil.Process().memory_info().rss,
                    available_system_bytes=psutil.virtual_memory().available)
                rows.append(r);print(json.dumps(r,ensure_ascii=False),flush=True);collect()
        # Both models resident before both arms; idle arm has no active inference.
        run_arm("resident_idle")
        t=threading.Thread(target=llm_worker,args=(llm_events,),daemon=True);t.start();start.set()
        time.sleep(.2);run_arm("concurrent")
        stop.set();proc.join(30);t.join(240);collect()
        assert not t.is_alive() and not proc.is_alive()
        llm=next(e for e in work if e["kind"]=="llm_finished")
        decodes=[e for e in work if e["kind"]=="asr_decode"]
        assert decodes and not any(e["kind"].endswith("_error") for e in work)
        overlaps=lambda a,b:a["start"]<b["end"] and b["start"]<a["end"]
        result={}
        for arm in ("resident_idle","concurrent"):
            r=[r for r in rows if r["arm"]==arm];sw=[x for x in r if x["group"]=="swipe"];tap=[x for x in r if x["group"]=="tap"]
            result[arm]=dict(swipes=len(sw),top1=sum(x["top1"] for x in sw),top3=sum(x["top3"] for x in sw),
                rank_ms=summary([x["rank_ms"] for x in sw if x["rank_ms"] is not None]),
                release_ms=summary([x["release_ms"] for x in sw]),taps=len(tap),taps_passed=sum(x["passed"] for x in tap),
                tap_ms=summary([x["wall_ms"] for x in tap]),max_ui_rss=max(x["ui_rss_bytes"] for x in r),
                min_available_system=min(x["available_system_bytes"] for x in r),
                llm_overlap=sum(overlaps(x,llm) for x in r),
                asr_overlap=sum(any(overlaps(x,a) for a in decodes) for x in r),
                both_overlap=sum(overlaps(x,llm) and any(overlaps(x,a) for a in decodes) for x in r))
        print(json.dumps(dict(summary=result),ensure_ascii=False),flush=True)
        (out/"summary.json").write_text(json.dumps(result,indent=2))
        return int(result["concurrent"]["both_overlap"]==0 or any(r["taps_passed"]!=r["taps"] for r in result.values()))
    finally:
        stop.set()
        if proc.is_alive():proc.terminate();proc.join(5)
        if h:h.close()
        collect()
if __name__=="__main__":mp.freeze_support();raise SystemExit(main())
