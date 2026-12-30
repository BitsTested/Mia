"""K01-B matched hosted Tk timing; no physical paint or device latency claim."""
import importlib.util,json,multiprocessing as mp,os,queue,random,subprocess,sys,tempfile,threading,time
from pathlib import Path
from time import perf_counter as clock
import psutil
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"qa/k01"),str(ROOT/"qa/k01a_load")]
from examine import Harness,candidate,summary
# Import old workload module explicitly: both directories use examine.py.
spec=importlib.util.spec_from_file_location("k01a_workload",ROOT/"qa/k01a_load/examine.py")
load=importlib.util.module_from_spec(spec);spec.loader.exec_module(load)
# Spawn imports the worker from an actual importable module, not a dynamic alias.
sys.path.insert(0,str(ROOT/"qa/k01a_load"))
# On spawn, use a top-level wrapper; existing pinned workload is unchanged.
BASE="408bc7e28d1361dd39242044c9f284dddde8a8d2"
OUT=Path("evidence-k01b")
def asr(start,stop,events):
    load.asr_worker(start,stop,events)
def tts(start,stop,events):
    try:
        from mia_neural_voice import ASSETS,BASE,asset_matches,synthesize
        assert all(asset_matches(BASE/n,n) for n,_ in ASSETS["Claude"])
        engines={}; text="Buenos días. Vamos a practicar la escritura con calma. El teclado conserva el mensaje mientras la asistente prepara una respuesta."
        synthesize(text,"Claude","es",engines)
        events.put(dict(kind="tts_ready"))
        if not start.wait(120):raise RuntimeError("TTS start timeout")
        while not stop.is_set():
            t=clock();audio=synthesize(text,"Claude","es",engines)
            events.put(dict(kind="tts_work",start=t,end=clock(),bytes=len(audio)))
    except Exception as e:events.put(dict(kind="tts_error",detail=repr(e)))
def llm(stop,events):
    while not stop.is_set():
        load.llm_worker(events)
def wait_ready(q,work,kinds):
    until=clock()+120
    while not kinds.issubset({r["kind"] for r in work}):
        if clock()>until:raise RuntimeError("worker readiness timeout")
        try:work.append(q.get(timeout=.2))
        except queue.Empty:pass
        if any(r["kind"].endswith("_error") for r in work):raise RuntimeError(str(work[-1]))
def read(q,work):
    while True:
        try:work.append(q.get_nowait())
        except queue.Empty:return
def instrument(module):
    cls=module.TouchKeyboard
    class Profiled(cls):
        def pointer_down(self,event):
            if getattr(self,"probe",None) is None:return super().pointer_down(event)
            row=self.probe;row["down_enter"]=clock()
            try:return super().pointer_down(event)
            finally:row["down_exit"]=clock()
        def pointer_up(self,event):
            if getattr(self,"probe",None) is None:return super().pointer_up(event)
            row=self.probe;row["up_enter"]=clock()
            try:return super().pointer_up(event)
            finally:
                row["up_exit"]=clock()
                self.root.after_idle(lambda:row.setdefault("idle_marker",clock()))
    from types import SimpleNamespace
    # Preserve module-level hardware mocks in Harness by retaining its module.
    module.TouchKeyboard=Profiled
    return cls
def tap(h,ch):
    key=h.keys[ch];x,y=h.center(ch);wx,wy=key.winfo_rootx(),key.winfo_rooty()
    kw=dict(rootx=x,rooty=y,x=x-wx,y=y-wy)
    row={};old=h.entry.get();h.k.probe=row
    for tag,kind in (("down","<ButtonPress-1>"),("up","<ButtonRelease-1>")):
        row[tag+"_enqueue"]=clock()
        key.event_generate(kind,when="tail",**kw)
        row[tag+"_enqueue_end"]=clock()
        h.root.update()
        row[tag+"_pump_end"]=clock()
    h.k.probe=None
    for tag in ("down","up"):
        row[tag+"_queue_ms"]=(row[tag+"_enter"]-row[tag+"_enqueue"])*1000
        row[tag+"_handler_ms"]=(row[tag+"_exit"]-row[tag+"_enter"])*1000
        row[tag+"_pump_tail_ms"]=(row[tag+"_pump_end"]-row[tag+"_exit"])*1000
    row["release_to_idle_ms"]=(row["idle_marker"]-row["up_enqueue"])*1000
    row["legacy_pump_proxy_ms"]=(row["up_pump_end"]-row["down_enqueue"])*1000
    row["passed"]=h.entry.get()==old+ch
    row["cpu_percent"]=psutil.cpu_percent(None)
    row["ui_cpu_times"]=list(psutil.Process().cpu_times())
    row["available_bytes"]=psutil.virtual_memory().available
    return row
def main():
    OUT.mkdir(exist_ok=True)
    model=next(x for x in load.get_json("/api/tags")["models"] if x["name"]==load.MODEL)
    assert model["digest"].removeprefix("sha256:")==load.PIN
    load.get_json("/api/chat",dict(model=load.MODEL,stream=False,keep_alive="5m",messages=[dict(role="user",content="Reply OK.")],options=dict(num_thread=4,num_gpu=0,num_ctx=8192,num_predict=8)))
    ctx=mp.get_context("spawn");all_rows=[];all_work={};fail=False
    def save():
        (OUT/"rows.json").write_text(json.dumps(all_rows,indent=2))
        (OUT/"workloads.json").write_text(json.dumps(all_work,indent=2))
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"baseline.py"
        path.write_bytes(subprocess.check_output(["git","show",BASE+":mia_touch_keyboard.py"],cwd=ROOT))
        s=importlib.util.spec_from_file_location("k01b_baseline",path);baseline=importlib.util.module_from_spec(s);s.loader.exec_module(baseline)
        original={m:instrument(m) for m in (baseline,candidate)}
        arms=["idle","llm","asr","tts","overlap"];random.Random(9201).shuffle(arms)
        for arm in arms:
            work=[];all_work[arm]=work;q=ctx.Queue();start=ctx.Event();stop=ctx.Event();procs=[];ready=set();thread=None
            try:
                for kind,fn in (("asr",asr),("tts",tts)):
                    if arm in (kind,"overlap"):
                        p=ctx.Process(target=fn,args=(start,stop,q));p.start();procs.append(p);ready.add(kind+"_ready")
                wait_ready(q,work,ready)
                start.set()
                if arm in ("llm","overlap"):
                    thread=threading.Thread(target=llm,args=(stop,q),daemon=True);thread.start()
                    wait_ready(q,work,{"llm_start"})
                # Alternate order by arm; both implementations see identical text.
                variants=[("baseline",baseline),("candidate",candidate)]
                if arms.index(arm)%2:variants.reverse()
                for variant,module in variants:
                    h=Harness(module)
                    try:
                        h.reset();h.k.gesture_language="auto"
                        for i,ch in enumerate("holañhelloé123?!"*3):
                            r=tap(h,ch);r.update(arm=arm,variant=variant,index=i,key=ch)
                            all_rows.append(r);read(q,work);save()
                    finally:h.close()
            finally:
                stop.set();start.set()
                # Drain while workers exit so multiprocessing queue feeders cannot deadlock.
                until=clock()+270
                while clock()<until and (any(p.is_alive() for p in procs) or (thread and thread.is_alive())):
                    read(q,work);time.sleep(.05)
                for p in procs:
                    if p.is_alive():p.terminate();fail=True
                    p.join(5)
                    if p.exitcode!=0:fail=True
                if thread and thread.is_alive():fail=True
                read(q,work);save()
            if any(r["kind"].endswith("_error") for r in work):fail=True
        for m,cls in original.items():m.TouchKeyboard=cls
    results={}
    for arm in arms:
        work=all_work[arm]
        required={"idle":(),"llm":("llm_finished",),"asr":("asr_decode",),"tts":("tts_work",),"overlap":("llm_finished","asr_decode","tts_work")}[arm]
        for variant in ("baseline","candidate"):
            rows=[r for r in all_rows if r["arm"]==arm and r["variant"]==variant]
            def covered(r):
                return all(any(w["kind"]==kind and w["start"]<=r["up_enqueue"] and w["end"]>=r["up_exit"] for w in work) for kind in required)
            valid=[r for r in rows if covered(r)]
            result=dict(total=len(rows),covered=len(valid),passed=sum(r["passed"] for r in rows))
            for key in ("down_queue_ms","down_handler_ms","up_queue_ms","up_handler_ms","up_pump_tail_ms","release_to_idle_ms","legacy_pump_proxy_ms"):
                result[key]=summary([r[key] for r in valid])
            # At least 30 covered releases per implementation; no credit for uncovered samples.
            fail|=len(rows)!=48 or len(valid)<30 or not all(r["passed"] for r in rows)
            results[arm+"/"+variant]=result
    (OUT/"summary.json").write_text(json.dumps(dict(results=results,scope="Hosted synthetic Tk queue/handler/idle marker, not physical input-to-paint",host=dict(cpu=os.cpu_count(),ram=psutil.virtual_memory().total),arm_order=arms,coverage_failure=bool(fail)),indent=2))
    print(json.dumps(results),flush=True)
    return int(fail)
if __name__=="__main__":mp.freeze_support();raise SystemExit(main())
