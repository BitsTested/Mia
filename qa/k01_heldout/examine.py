"""Independent K01 held-out gestures and synthetic concurrent CPU contention.
No real neural/speech workload, native Windows touch, or physical docking claim.
"""
import argparse,hashlib,json,math,multiprocessing as mp,os,platform,random,sys,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT),str(ROOT/"qa/k01")]
from examine import Harness,candidate,summary
def burn(stop):
    x=1
    while not stop.is_set():
        for _ in range(15000):x=(x*1664525+1013904223)&0xffffffff
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    out=a.output;out.mkdir(parents=True,exist_ok=True);bank=Path(__file__).with_name("heldout.json");cases=json.loads(bank.read_text())["cases"]
    previous=json.loads((ROOT/"qa/k01/words.json").read_text())["cases"]
    assert len(cases)==24 and not ({c["word"] for c in cases}&{c["word"] for c in previous})
    h=Harness(candidate);rows=[]
    def store(r):
        rows.append(r);print(json.dumps(r,ensure_ascii=False),flush=True)
        with (out/"rows.jsonl").open("a",encoding="utf8") as f:f.write(json.dumps(r,ensure_ascii=False)+"\n")
    def gesture(c,arm):
        t=time.perf_counter()
        try:r={**c,"arm":arm,"group":"swipe","status":"completed",**h.swipe(c)}
        except Exception as e:r={**c,"arm":arm,"group":"swipe","status":"error","error":type(e).__name__,"detail":str(e)}
        r["total_ms"]=(time.perf_counter()-t)*1000;store(r)
    try:
        for c in cases:gesture(c,"heldout")
        selected=cases[::3]
        ctx=mp.get_context("spawn")
        for arm in ("idle","cpu_proxy"):
            stop=ctx.Event();workers=[]
            try:
                if arm=="cpu_proxy":
                    for _ in range(2):
                        w=ctx.Process(target=burn,args=(stop,));w.start();workers.append(w)
                    time.sleep(.2)
                for c in selected:gesture(c,arm)
                h.reset();h.k.language_buttons["auto"].invoke()
                for i,ch in enumerate("holañhelloé123?!"):
                    start=time.perf_counter();old=h.entry.get();h.tap(ch)
                    store(dict(id=f"tap{i+1:02d}",group="tap",arm=arm,expected=old+ch,actual=h.entry.get(),passed=h.entry.get()==old+ch,
                               status="completed",wall_ms=(time.perf_counter()-start)*1000))
            finally:
                stop.set()
                for w in workers:
                    w.join(3)
                    if w.is_alive():w.terminate();w.join()
        def check(id,fn):
            try:store(dict(id=id,group="lifecycle",arm="candidate",status="completed",passed=bool(fn()),draft=h.entry.get()))
            except Exception as e:store(dict(id=id,group="lifecycle",arm="candidate",status="error",passed=False,error=type(e).__name__,detail=str(e)))
        def auto_attach():
            h.reset("keep draft");h.k.hide();h.k.show(automatic=True);h.root.update()
            ok=h.k.handle_external_keyboard(True)
            return ok and h.k.window is None and h.entry.get()=="keep draft"
        def manual_attach():
            h.reopen();h.reset("manual draft");ok=h.k.handle_external_keyboard(True)
            return not ok and h.k.window is not None and h.entry.get()=="manual draft"
        def active_attach():
            h.k.hide();h.k.show(automatic=True);h.root.update();h.keys={c:k for k,c in h.k.key_chars.items()};h.reset("keep")
            p=h.center("h");h.event(h.keys["h"],"<ButtonPress-1>",p);h.event(h.k.window,"<Motion>",h.center("e"))
            visible=h.k.window is not None and not h.k.handle_external_keyboard(True)
            preview=bool(h.k.gesture_preview.find_withtag("gesture"))
            h.k.cancel_pointer();ok=h.k.handle_external_keyboard(True);h.reopen()
            return visible and preview and ok and h.entry.get()=="keep"
        def timeout():
            h.reset("draft");p=h.center("h");h.event(h.keys["h"],"<ButtonPress-1>",p)
            end=time.monotonic()+5.4
            while time.monotonic()<end and h.k.dragging:h.root.update();time.sleep(.025)
            h.event(h.k.window,"<ButtonRelease-1>",h.center("o"))
            return not h.k.dragging and h.entry.get()=="draft"
        def stale_replacement():
            h.reset();h.k.gesture_language="en";h.swipe(dict(id="extra",word="hello",language="en",condition="center"))
            if h.k.replacement is None or not h.k.options:return False
            h.entry.insert("end","x");old=h.entry.get();h.k.suggestions[0].invoke()
            return h.entry.get()==old
        for id,fn in (("auto_attach",auto_attach),("manual_attach",manual_attach),("active_attach_path",active_attach),("lost_release_timeout",timeout),("stale_replacement",stale_replacement)):check(id,fn)
    finally:h.close()
    result={}
    for arm in ("heldout","idle","cpu_proxy"):
        r=[x for x in rows if x["arm"]==arm and x["group"]=="swipe"]
        v=[x for x in r if x["status"]=="completed"]
        result[arm]=dict(n=len(r),completed=len(v),top1=sum(x["top1"] for x in v),top3=sum(x["top3"] for x in v),release_ms=summary([x["release_ms"] for x in v]))
        taps=[x for x in rows if x["arm"]==arm and x["group"]=="tap"]
        if taps:result[arm]["tap"]=dict(n=len(taps),passed=sum(x["passed"] for x in taps),wall_ms=summary([x["wall_ms"] for x in taps]))
    lifecycle=[x for x in rows if x["group"]=="lifecycle"];result["lifecycle"]=dict(n=len(lifecycle),passed=sum(x["passed"] for x in lifecycle))
    result["language"]={l:{m:dict(n=len([x for x in rows if x["arm"]=="heldout" and x["language"]==l and x["mode"]==m]),top1=sum(x.get("top1",False) for x in rows if x["arm"]=="heldout" and x["language"]==l and x["mode"]==m)) for m in ("auto",l)} for l in ("en","es")}
    meta=dict(summary=result,bank_sha256=hashlib.sha256(bank.read_text(encoding="utf8").encode()).hexdigest(),platform=platform.platform(),
        cpu_count=os.cpu_count(),scope="two independent CPU burn processes; no real conversational/speech inference; no physical input or dock; actual Tk dispatch.")
    (out/"summary.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2));print(json.dumps(meta),flush=True)
    return int(any(r["status"]!="completed" for r in rows) or result["heldout"]["top1"]<22 or result["heldout"]["top3"]<23 or any(not x["passed"] for x in rows if x["group"]!="swipe"))
if __name__=="__main__":mp.freeze_support();raise SystemExit(main())
