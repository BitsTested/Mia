"""Compare identical, synthetic worker load in real Tk. No external service or device."""
import time
epoch=time.monotonic()
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import tempfile
import tkinter as tk

def probe(path,source):
    sys.path.insert(0,str(path))
    from mia_desktop_session import DesktopSession
    t=time.monotonic
    loader=importlib.machinery.SourceFileLoader("ui",str(path/"mia_desktop.pyw"))
    module=importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name,loader))
    loader.exec_module(module)
    times={}
    class Backend:
        def answer(self,message,context):
            times["model_start"]=t()
            time.sleep(1.5)
            times["model_end"]=t()
            return "Synthetic desktop response"
    class Speech:
        model=None
        device=None
        def microphones(self):return []
    worker=module.Worker
    module.Worker=lambda:worker(lambda:DesktopSession(Path.home()/"ui.sqlite3",Backend(),Speech()))
    result=dict(revision=source,display_sha=hashlib.sha256((path/'mia_desktop.pyw').read_bytes()).hexdigest(),
                injected_s=1.5,imports_s=t()-epoch)
    root=tk.Tk()
    def fail(typ,error,tb):
        errors.append(error)
        root.quit()
    errors=[]
    root.report_callback_exception=fail
    from mia_sprite import CharacterArt
    load=CharacterArt.sheet
    result["loads"]=[]
    def sheet(self,key):
        start=t()
        cached=key in self.sheets
        image=load(self,key)
        if not cached:
            result["loads"].append((key,round(start-epoch,3),round(t()-start,3)))
        return image
    CharacterArt.sheet=sheet
    ui=module.App(root,check_on_start=False)
    result['init_s']=t()-epoch
    rows=[]
    phase='choose'
    ticks=[]
    frames=set()
    def step():
        nonlocal phase
        now=t()
        assert now<epoch+60,phase
        if phase=='choose' and not ui.busy and "Owner" in ui.profile_names and root.winfo_viewable():
            result["choose_s"]=now-epoch
            assert ui.avatar.available
            ui.profile.set("Owner")
            ui.choose_profile()
            phase='home'
        elif phase=='home' and not ui.busy and ui.profile_selected and ui.entry.winfo_viewable():
            result.setdefault('home_s',now-epoch)
            ui.entry.insert(0,"Could you explain a rainbow?")
            root.update_idletasks()
            ticks[:]=[t()]
            frames.clear()
            times.clear()
            phase='reply'
            ui.send_button.invoke()
            assert ui.busy
        elif phase=='reply':
            ticks.append(now)
            if ui.busy:
                if ui.avatar.cycle.active:
                    frames.add(ui.avatar.cycle.current())
            else:
                root.update_idletasks()
                assert "Synthetic desktop response" in ui.chat.get('1.0','end')
                gaps=sorted((b-a)*1000 for a,b in zip(ticks,ticks[1:]))
                rows.append(dict(submit_to_model_ms=1000*(times["model_start"]-ticks[0]),
                                 visible_s=t()-ticks[0],after_model_ms=1000*(t()-times["model_end"]),
                                 timer_p50_ms=gaps[len(gaps)//2],max_gap_ms=max(gaps),
                                 distinct_frames=len(frames),ticks=len(gaps)))
                if len(rows)==2:
                    phase='exit'
                    ui.close()
                    return
                phase='home'
        root.after(20,step)
    root.after(20,step)
    root.mainloop()
    if errors:raise errors[0]
    ui.worker.thread.join(10)
    assert phase=='exit' and not ui.worker.thread.is_alive()
    result.update(peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  cpu_s=time.process_time(),rows=rows)
    print(json.dumps(result),flush=True)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as home:
        os.environ['HOME']=home
        probe(Path(sys.argv[1]).resolve(),sys.argv[2])
