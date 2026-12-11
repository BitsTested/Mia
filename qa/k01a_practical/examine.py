"""K01-A independent paths and uninterrupted editing sessions.
Actual Tk event_generate dispatch, simulated physical keyboard and controller.
Raw synthetic coordinates and decoder-only timing measured within real release.
"""
import argparse,hashlib,json,math,os,platform,random,sys,time
from pathlib import Path
from unittest.mock import patch
import psutil
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"qa/k01")]
from examine import Harness,candidate,summary
from mia_gesture_decoder import spelling,collapse
class Practical(Harness):
    def path(self,case):
        keys=collapse(spelling(case["word"]))
        rng=random.Random(case["id"])
        w=self.keys["a"].winfo_width();h=self.keys["a"].winfo_height()
        points=[]
        for c in keys:
            x,y=self.center(c);points.append((x+rng.uniform(-.20,.20)*w,y+rng.uniform(-.22,.22)*h))
        if case["condition"]=="sparse":return points
        out=[points[0]]
        for i,(a,b) in enumerate(zip(points,points[1:])):
            for step in range(1,6):
                f=step/5;x=a[0]+f*(b[0]-a[0]);y=a[1]+f*(b[1]-a[1])
                if case["condition"]=="jitter":
                    x+=rng.uniform(-.20,.20)*w;y+=rng.uniform(-.20,.20)*h
                if case["condition"]=="rounded" and step==5 and i<len(points)-2:
                    c=points[i+2];x=.72*b[0]+.14*a[0]+.14*c[0];y=.72*b[1]+.14*a[1]+.14*c[1]
                out.append((x,y))
        return out
    def gesture(self,case):
        self.k.gesture_language=case.get("mode",case["language"])
        path=self.path(case);first=self.keys[collapse(spelling(case["word"]))[0]]
        start=time.perf_counter();self.event(first,"<ButtonPress-1>",path[0]);press=(time.perf_counter()-start)*1000
        for p in path[1:]:self.event(self.k.window,"<Motion>",p)
        rank_times=[];rank=self.k.gesture_decoder.rank
        def timed(*a,**kw):
            start=time.perf_counter()
            try:return rank(*a,**kw)
            finally:rank_times.append((time.perf_counter()-start)*1000)
        old=self.entry.get();start=time.perf_counter()
        with patch.object(self.k.gesture_decoder,"rank",side_effect=timed):
            self.event(self.k.window,"<ButtonRelease-1>",path[-1])
        release=(time.perf_counter()-start)*1000
        draft=self.entry.get();options=list(self.k.options)
        inserted=draft[len(old):].strip() if draft.startswith(old) else ""
        top=inserted or (options[0] if options else "")
        options=list(dict.fromkeys(([top] if top else [])+options))[:3]
        return dict(path=path,top=top,suggestions=options,top1=top==case["word"],top3=case["word"] in options,
            before=old,draft=draft,auto_correct=inserted==case["word"],rank_ms=rank_times[0] if len(rank_times)==1 else None,
            rank_calls=len(rank_times),press_ms=press,release_ms=release,
            grab_released=not self.k.dragging and self.k.owned_pointer_grab is None)
    def tap_text(self,text):
        for ch in text:
            if ch==" ":self.action("Space")
            elif ch.isupper():self.action("Shift");self.tap(ch.lower())
            else:self.tap(ch)
    def append_word(self,word,lang,id):
        row=self.gesture(dict(id=id,word=word,language=lang,mode=lang,condition="dense"))
        if not row["auto_correct"]:
            if word not in self.k.options:raise AssertionError((word,row))
            self.k.suggestions[self.k.options.index(word)].invoke();self.root.update()
        assert self.entry.get().endswith(word+" "),self.entry.get()
        return row
def main():
    a=argparse.ArgumentParser();a.add_argument("--output",type=Path,required=True);x=a.parse_args();out=x.output;out.mkdir(exist_ok=True,parents=True)
    bank=Path(__file__).with_name("words.json");cases=json.loads(bank.read_text())["cases"]
    prior=set()
    for p in (ROOT/"qa/k01/words.json",ROOT/"qa/k01_heldout/heldout.json"):
        prior.update(c["word"] for c in json.loads(p.read_text())["cases"])
    assert len(cases)==len({(c["language"],c["word"]) for c in cases}) and not prior&{c["word"] for c in cases}
    h=Practical(candidate);rows=[];process=psutil.Process()
    def store(r):
        r["rss_bytes"]=process.memory_info().rss;rows.append(r)
        print(json.dumps(r,ensure_ascii=False),flush=True)
        with (out/"rows.jsonl").open("a",encoding="utf8") as f:f.write(json.dumps(r,ensure_ascii=False)+"\n")
    def test(id,expected,fn):
        h.reset();start=time.perf_counter()
        try:fn();row=dict(id=id,group="session",status="completed",expected=expected,actual=h.entry.get(),passed=h.entry.get()==expected)
        except Exception as e:row=dict(id=id,group="session",status="error",expected=expected,actual=h.entry.get(),passed=False,error=type(e).__name__,detail=str(e)[:300])
        row["wall_ms"]=(time.perf_counter()-start)*1000;store(row)
    try:
        for c in cases:
            h.reset();start=time.perf_counter()
            try:
                row={**c,**h.gesture(c),"group":"swipe","status":"completed"}
                row["correction_clicks"]=0 if row["auto_correct"] else None
                if not row["auto_correct"] and c["word"] in h.k.options:
                    h.k.suggestions[h.k.options.index(c["word"])].invoke();h.root.update()
                    row["correction"]=h.entry.get();row["correction_clicks"]=1 if h.entry.get()==c["word"]+" " else None
            except Exception as e:row={**c,"group":"swipe","status":"error","error":type(e).__name__,"detail":str(e)[:300]}
            row["wall_ms"]=(time.perf_counter()-start)*1000;store(row)
        def english():
            for i,w in enumerate(("please","remember","my","birthday")):h.append_word(w,"en","sessE"+str(i))
            h.tap("!")
        def spanish():
            for i,w in enumerate(("hola","amigo","buenos","días")):h.append_word(w,"es","sessS"+str(i))
            h.tap("!")
        def mixed():
            for i,(w,l) in enumerate((("hello","en"),("amigo","es"),("thank","en"),("you","en"))):h.append_word(w,l,"sessM"+str(i))
            h.tap("!")
        def correction():
            h.tap_text("misa");h.action("Backspace");h.tap("s");h.action("Space");h.tap_text("ñ")
        def clipboard():
            h.tap_text("abc xyz");h.entry.selection_range(4,7);h.action("Copy");h.action("Cut");h.action("Paste")
        def cursor():
            h.tap_text("ac");h.press_pad(0x0100);h.tap("b");h.press_pad(0x0200);h.press_pad(0x4000);h.press_pad(0x2000)
        def interrupt():
            h.tap_text("draft");p=h.center("h");h.event(h.keys["h"],"<ButtonPress-1>",p)
            h.event(h.k.window,"<Motion>",h.center("e"));h.k.window.focus_force();h.root.update()
            h.k.window.event_generate("<Escape>");h.root.update();h.event(h.k.window,"<ButtonRelease-1>",h.center("o"))
        def visibility():
            h.tap_text("draft ñ!");h.k.hide();h.reopen()
            with patch.object(h.module,"display_state",return_value=((0,0,1024,768),96)):h.k.reposition()
            h.root.update()
        def external():
            h.tap_text("draft");h.k.hide();h.k.show(automatic=True);h.root.update();assert h.k.handle_external_keyboard(True)
            h.entry.focus_force();h.root.update();h.entry.event_generate("<KeyPress-a>");h.entry.event_generate("<KeyRelease-a>");h.root.update();h.reopen()
        def longtext():
            h.tap_text("abc ñ 123! "*12)
        def accents():
            h.tap_text("¡hola! áéíóúü ñ ¿si?")
        def profile_name():
            h.tap_text("Lucía Rivas");h.k.hide();h.reopen()
        for id,expected,fn in (
            ("S01","please remember my birthday!",english),("S02","hola amigo buenos días!",spanish),
            ("S03","hello amigo thank you!",mixed),("S04","miss ñ",correction),
            ("S05","abc xyz",clipboard),("S06","abc",cursor),("S07","draft",interrupt),
            ("S08","draft ñ!",visibility),("S09","drafta",external),("S10","abc ñ 123! "*12,longtext),
            ("S11","¡hola! áéíóúü ñ ¿si?",accents),("S12","Lucía Rivas",profile_name),
            ("S13","07/26/1993",lambda:h.tap_text("07/26/1993")),
            ("S14","hola! hello!",lambda:(h.append_word("hola","es","m1"),h.tap("!"),h.action("Space"),h.append_word("hello","en","m2"),h.tap("!")))):
            test(id,expected,fn)
    finally:h.close()
    sw=[r for r in rows if r["group"]=="swipe"];v=[r for r in sw if r["status"]=="completed"];sessions=[r for r in rows if r["group"]=="session"]
    result=dict(n=len(sw),completed=len(v),top1=sum(r["top1"] for r in v),top3=sum(r["top3"] for r in v),
        rank_ms=summary([r["rank_ms"] for r in v if r["rank_ms"] is not None]),
        release_ms=summary([r["release_ms"] for r in v]),press_ms=summary([r["press_ms"] for r in v]),
        one_click_correct=sum(r.get("correction_clicks")==1 for r in v),sessions=sum(r["passed"] for r in sessions),session_total=len(sessions),
        max_sampled_rss=max(r["rss_bytes"] for r in rows),bank_sha256=hashlib.sha256(bank.read_text(encoding="utf8").encode("utf8")).hexdigest(),raw_bank_sha256=hashlib.sha256(bank.read_bytes()).hexdigest(),platform=platform.platform(),
        scope="actual Tk dispatch with independently seeded synthetic paths, not native touch/human trajectories")
    (out/"summary.json").write_text(json.dumps(result,indent=2));print(json.dumps(dict(summary=result)),flush=True)
    return int(len(v)!=len(sw) or result["top1"]<math.ceil(.90*len(sw)) or result["top3"]<math.ceil(.97*len(sw)) or not result["rank_ms"] or result["rank_ms"]["median"]>=50 or any(not r["passed"] for r in sessions))
if __name__=="__main__":raise SystemExit(main())
