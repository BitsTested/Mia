"""K01 actual Tk event dispatch examination; no native touchscreen or XInput hardware.
Same deterministic word bank, gesture shape construction in each actual keyboard geometry.
Baseline original source from git; candidate actual UI class. Records every outcome.
"""
import argparse,hashlib,importlib.util,json,math,os,platform,random,statistics,subprocess,sys,tempfile,time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import mia_touch_keyboard as candidate
from mia_gesture_decoder import spelling,collapse
BASE="c3c83c293d8ddbbbfd8d265bf450fd767e07aa1f"

def baseline_module(folder):
    path=Path(folder)/"baseline.py"
    path.write_bytes(subprocess.check_output(["git","show",BASE+":mia_touch_keyboard.py"],cwd=ROOT))
    spec=importlib.util.spec_from_file_location("keyboard_baseline",path);m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m);return m

def summary(values):
    a=sorted(values)
    return dict(n=len(a),median=statistics.median(a),p95=a[math.ceil(.95*len(a))-1],max=a[-1]) if a else None

class Harness:
    def __init__(self,module):
        self.module=module;self.root=tk.Tk();self.root.title("K01 test composer")
        self.root.geometry("800x650+20+20")
        self.entry=ttk.Entry(self.root,width=60);self.entry.pack(pady=20)
        self.sent=[];self.visible=[]
        self.k=module.TouchKeyboard(self.root,self.entry,lambda:True,lambda:self.sent.append(self.entry.get()),
            avoid=lambda:None,on_visibility=self.visible.append)
        # Replace only hardware polling; no input handler stubs.
        self.k.controller=None
        self.root.update();self.entry.focus_force();self.root.update()
        self.k.show();self.root.update()
        self.keys={c:k for k,c in self.k.key_chars.items()}
    def close(self):
        self.k.hide();self.root.destroy()
    def reset(self,text=""):
        self.k.cancel_pointer();self.entry.delete(0,"end");self.entry.insert(0,text)
        self.entry.selection_clear();self.entry.icursor("end")
        self.k.clear_options();self.k.shift=False
        self.entry.focus_set();self.root.update()
    def center(self,char):
        k=self.keys[char];return (k.winfo_rootx()+k.winfo_width()//2,k.winfo_rooty()+k.winfo_height()//2)
    def event(self,w,kind,p):
        w.event_generate(kind,rootx=round(p[0]),rooty=round(p[1]),x=round(p[0]-w.winfo_rootx()),y=round(p[1]-w.winfo_rooty()))
        self.root.update()
    def path(self,case):
        keys=collapse(spelling(case["word"]))
        points=[self.center(c) for c in keys]
        rng=random.Random(case["id"])
        pitch=self.keys["a"].winfo_width()
        cond=case["condition"]
        if cond=="center" or cond=="sparse":return points
        out=[points[0]]
        for i,(a,b) in enumerate(zip(points,points[1:])):
            for step in range(1,5):
                f=step/4
                x=a[0]+(b[0]-a[0])*f;y=a[1]+(b[1]-a[1])*f
                if cond=="noisy":
                    x+=rng.uniform(-.17,.17)*pitch;y+=rng.uniform(-.13,.13)*pitch
                if cond=="rounded" and step==4 and i<len(points)-2:
                    c=points[i+2];x=.8*b[0]+.1*a[0]+.1*c[0];y=.8*b[1]+.1*a[1]+.1*c[1]
                out.append((x,y))
        return out
    def swipe(self,case):
        self.reset()
        if hasattr(self.k,"gesture_language"):
            self.k.gesture_language=case.get("mode",case["language"])
        path=self.path(case);first=self.keys[collapse(spelling(case["word"]))[0]]
        self.event(first,"<ButtonPress-1>",path[0])
        for p in path[1:-1]:self.event(self.k.window,"<Motion>",p)
        # Test both promoted popup Motion and release delivered to popup.
        self.event(self.k.window,"<Motion>",path[-1])
        t=time.perf_counter()
        self.event(self.k.window,"<ButtonRelease-1>",path[-1])
        latency=(time.perf_counter()-t)*1000
        draft=self.entry.get();options=list(self.k.options)
        top=draft.strip() if draft else options[0] if options else ""
        suggestions=list(dict.fromkeys(([top] if top else [])+options))[:3]
        corrected=None
        if case["word"] in options and draft.strip()!=case["word"]:
            self.k.suggestions[options.index(case["word"])].invoke();self.root.update()
            corrected=self.entry.get()
        return dict(path=[[round(x,2),round(y,2)] for x,y in path],gesture_events=len(path)+2,
            draft=draft,suggestions=suggestions,top=top,top1=top==case["word"],top3=case["word"] in suggestions,
            auto_correct=draft.strip()==case["word"],correction=corrected,correction_clicks=0 if draft.strip()==case["word"] else 1 if corrected and corrected.strip()==case["word"] else None,
            release_ms=latency,grab_released=not self.k.dragging and self.k.owned_pointer_grab is None)
    def tap(self,char):
        key=self.keys[char];p=self.center(char)
        self.event(key,"<ButtonPress-1>",p);self.event(key,"<ButtonRelease-1>",p)
    def action(self,label):
        key=next(k for row in self.k.rows for k in row if k.cget("text")==label)
        # Control keys use native ttk button invocation via press/release.
        p=(key.winfo_rootx()+key.winfo_width()//2,key.winfo_rooty()+key.winfo_height()//2)
        self.event(key,"<Enter>",p);self.event(key,"<ButtonPress-1>",p);self.event(key,"<ButtonRelease-1>",p)
    def poll(self,states):
        if self.k.controller_timer is not None:
            self.root.after_cancel(self.k.controller_timer);self.k.controller_timer=None
        self.k.controller=lambda:states
        with patch.object(self.module,"keyboard_has_focus",return_value=True):
            self.k.poll_controller()
        if self.k.controller_timer is not None:
            self.root.after_cancel(self.k.controller_timer);self.k.controller_timer=None
        self.k.controller=None
        self.root.update()
    def pad(self,buttons=0,slot=0,lx=0,ly=0):
        self.poll(((slot,SimpleNamespace(buttons=buttons,lx=lx,ly=ly)),))
    def press_pad(self,buttons):
        self.pad(0);self.pad(buttons);self.pad(0)
    def reopen(self):
        self.k.show();self.root.update();self.keys={c:k for k,c in self.k.key_chars.items()}
    def run_controls(self,record):
        for i,char in enumerate("aeñáéü1,.?"):
            def f(char=char):self.reset();self.tap(char);return self.entry.get()==char
            record(f"T{i+1:02d}","typing","Tk pointer tap",f)
        def t11():self.reset();self.tap("h");self.tap("i");return self.entry.get()=="hi"
        def t12():self.reset("ab");self.action("Space");return self.entry.get()=="ab "
        def t13():self.reset("ab");self.action("Backspace");return self.entry.get()=="a"
        def t14():self.reset("ab");self.entry.selection_range(0,2);self.tap("ñ");return self.entry.get()=="ñ"
        def t15():self.reset();self.action("Shift");self.tap("a");return self.entry.get()=="A"
        def t16():self.reset("abc");self.entry.icursor(1);self.tap("x");return self.entry.get()=="axbc"
        def t17():self.reset("abc");self.entry.selection_range(0,2);self.action("Backspace");return self.entry.get()=="c"
        def t18():self.reset("abc");self.root.clipboard_clear();self.root.clipboard_append("ñ hola");self.action("Paste");return self.entry.get()=="abcñ hola"
        def t19():self.reset("abcd");self.entry.selection_range(1,3);self.action("Cut");return self.entry.get()=="ad" and self.root.clipboard_get()=="bc"
        def t20():
            self.reset();self.k.language_buttons["en"].invoke();self.root.update();self.tap("h");self.tap("e");self.tap("l")
            if "hello" not in self.k.options:return False
            self.k.suggestions[self.k.options.index("hello")].invoke()
            return self.entry.get()=="hello "
        for i,f in enumerate((t11,t12,t13,t14,t15,t16,t17,t18,t19,t20),11):record(f"T{i:02d}","typing","Tk controls/selection/prediction",f)
        def c1():self.reset("a");self.press_pad(0x4000);return self.entry.get()=="a "
        def c2():self.reset("ab");self.press_pad(0x2000);return self.entry.get()=="a"
        def c3():self.reset();self.k.select_key(self.keys["h"]);self.press_pad(0x1000);return self.entry.get()=="h"
        def c4():self.reset("ab");self.press_pad(0x0100);return self.entry.index("insert")==1
        def c5():self.reset("ab");self.entry.icursor(0);self.press_pad(0x0200);return self.entry.index("insert")==1
        def c6():self.reset();self.k.select_key(self.keys["q"]);self.press_pad(0x0008);return self.k.selection==(1,1)
        def c7():self.reset();self.pad(0);self.pad(0x4000);self.pad(0x4000);self.pad(0);return self.entry.get()==" "
        def c8():
            self.reset();self.poll(((0,SimpleNamespace(buttons=0,lx=0,ly=0)),(1,SimpleNamespace(buttons=0,lx=0,ly=0))))
            self.poll(((0,SimpleNamespace(buttons=0,lx=0,ly=0)),(1,SimpleNamespace(buttons=0x4000,lx=0,ly=0))))
            return self.entry.get()==" "
        def c9():
            self.reset();self.pad(0);self.poll(());self.pad(0x4000);return self.entry.get()==""
        def c10():
            self.reset("draft");self.press_pad(0x8000);ok=self.k.window is None and self.entry.get()=="draft";self.reopen();return ok
        for i,f in enumerate((c1,c2,c3,c4,c5,c6,c7,c8,c9,c10),1):record(f"C{i:02d}","controller","injected XInput states through poll_controller",f)
        def f1():self.reset("draft");self.k.hide();self.reopen();return self.entry.get()=="draft"
        def f2():
            self.reset("draft");p=self.center("h");self.event(self.keys["h"],"<ButtonPress-1>",p)
            self.event(self.k.window,"<ButtonRelease-1>",(self.k.window.winfo_rootx()-50,self.k.window.winfo_rooty()-50))
            return self.entry.get()=="draft" and not self.k.dragging
        def f3():
            self.reset("draft");p=self.center("h");self.event(self.keys["h"],"<ButtonPress-1>",p)
            self.k.window.focus_force();self.root.update();self.k.window.event_generate("<Escape>");self.root.update()
            self.event(self.k.window,"<ButtonRelease-1>",self.center("o"))
            return self.entry.get()=="draft" and not self.k.dragging
        def f4():
            self.reset();self.tap("a");self.event(self.k.window,"<ButtonRelease-1>",self.center("a"));return self.entry.get()=="a"
        def f5():
            self.reset("draft");p=self.center("h");self.event(self.keys["h"],"<ButtonPress-1>",p)
            self.k.hide();self.reopen();return self.entry.get()=="draft" and not self.k.dragging
        def f6():
            self.reset("dock draft");old=self.entry.get()
            with patch.object(self.module,"display_state",return_value=((0,0,1024,768),96)):self.k.reposition()
            self.root.update()
            return self.entry.get()==old and self.k.window is not None
        def f7():return self.module.keyboard_is_external(("HID\\VID_1234","USB\\VID_1234"),("USB Keyboard",))
        def f8():return not self.module.keyboard_is_external(("USB\\VID_1234",),("Xbox controller",))
        def f9():
            self.reset("draft");self.k.hide();self.entry.focus_force();self.root.update()
            self.entry.event_generate("<KeyPress-a>");self.entry.event_generate("<KeyRelease-a>");self.root.update()
            ok=self.entry.get()=="drafta";self.reopen();return ok
        def f10():
            self.reset("profile draft");self.k.hide();ok=self.entry.get()=="profile draft" and self.k.window is None
            self.reopen();return ok and self.entry.get()=="profile draft"
        for i,f in enumerate((f1,f2,f3,f4,f5,f6,f7,f8,f9,f10),1):
            scope="injected Tk event / simulated lifecycle" if i not in (7,8) else "pure transport-classifier unit probe"
            record(f"F{i:02d}","focus_docking",scope,f)

def main():
    a=argparse.ArgumentParser();a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output;out.mkdir(exist_ok=True,parents=True)
    bank=Path(__file__).with_name("words.json");cases=json.loads(bank.read_text())["cases"]
    assert len(cases)==60
    rows=[]
    def store(row):
        rows.append(row)
        with (out/"rows.jsonl").open("a",encoding="utf8") as f:f.write(json.dumps(row,ensure_ascii=False)+"\n")
        print(json.dumps(row,ensure_ascii=False),flush=True)
    with tempfile.TemporaryDirectory() as folder:
        for arm,module in (("baseline",baseline_module(folder)),("candidate",candidate)):
            h=Harness(module)
            try:
                for case in cases:
                    t=time.perf_counter()
                    try:row={**case,"arm":arm,"group":"swipe","status":"completed",**h.swipe(case)}
                    except Exception as e:row={**case,"arm":arm,"group":"swipe","status":"error","error":type(e).__name__,"detail":str(e)}
                    row["total_ms"]=(time.perf_counter()-t)*1000;store(row)
                if arm=="candidate":
                    def record(id,group,scope,fn):
                        t=time.perf_counter()
                        try:row=dict(id=id,arm=arm,group=group,scope=scope,passed=bool(fn()),draft=h.entry.get(),status="completed")
                        except Exception as e:row=dict(id=id,arm=arm,group=group,scope=scope,status="error",passed=False,error=type(e).__name__,detail=str(e))
                        row["wall_ms"]=(time.perf_counter()-t)*1000;store(row)
                    h.run_controls(record)
            finally:h.close()
    result={}
    for arm in ("baseline","candidate"):
        result[arm]={}
        for lang in ("en","es"):
            r=[x for x in rows if x["arm"]==arm and x["group"]=="swipe" and x["language"]==lang]
            valid=[x for x in r if x["status"]=="completed"]
            result[arm][lang]=dict(n=len(r),completed=len(valid),top1=sum(x["top1"] for x in valid),top3=sum(x["top3"] for x in valid),
                auto_correct=sum(x["auto_correct"] for x in valid),one_click_correct=sum(x["correction_clicks"]==1 for x in valid),
                release_ms=summary([x["release_ms"] for x in valid]),grab_released=sum(x["grab_released"] for x in valid))
    for group in ("typing","controller","focus_docking"):
        r=[x for x in rows if x["group"]==group];result[group]=dict(n=len(r),passed=sum(x["passed"] for x in r))
    meta=dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),baseline=BASE,
        bank_sha256=hashlib.sha256(bank.read_text(encoding="utf-8").encode("utf-8")).hexdigest(),platform=platform.platform(),python=sys.version,
        tk_version=tk.TkVersion,scope="actual Tk event_generate dispatch; not physical touch or controller. Some controls use .invoke or direct fixture manipulation; OS probes simulated.",summary=result)
    (out/"summary.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2));print(json.dumps(meta,ensure_ascii=False),flush=True)
    # Formal gate: exact 100 candidate cases, no error, >=90% top1 and >=95% top3 per language,
    # all editing/controller/focus tests. Failed accuracy never converted to pass.
    return int(len(rows)!=160 or any(r["status"]!="completed" for r in rows) or
        any(result["candidate"][l]["top1"]<27 or result["candidate"][l]["top3"]<29 for l in ("en","es")) or
        any(result[g]["passed"]!=result[g]["n"] for g in ("typing","controller","focus_docking")))
if __name__=="__main__":raise SystemExit(main())
