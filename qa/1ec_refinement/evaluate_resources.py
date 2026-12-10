"""QA-only correction of Windows launcher-only process sampling."""
import argparse,json,sys,threading,time
from pathlib import Path
import psutil
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import mia_neural_voice as voice

def sample_tree(renderer):
    if renderer.process is None: return []
    try:
        p=psutil.Process(renderer.process.pid); candidates=[p]+p.children(recursive=True)
    except (psutil.NoSuchProcess,psutil.AccessDenied): return []
    rows=[]
    for child in candidates:
        try:
            m=child.memory_info();t=child.cpu_times()
            rows.append(dict(pid=child.pid,rss_bytes=m.rss,cpu_seconds=t.user+t.system))
        except (psutil.NoSuchProcess,psutil.AccessDenied): pass
    return rows

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);a=ap.parse_args()
    a.output.parent.mkdir(exist_ok=True,parents=True)
    for name in ("Dora","Claude"):
        voice.prepare(name,print)
        assert voice.ready(name)
        renderer=voice.WarmVoiceRenderer()
        try:
            for language,text in (("es","Epa, pana. Estoy lista para conversar."),("en","Hello, I am ready to talk with you.")):
                # Same identity via existing regional path; no fixed mixed claims.
                for attempt in ("first","repeat"):
                    stop=threading.Event();samples=[]
                    def capture():
                        while not stop.is_set():
                            samples.append(sample_tree(renderer));stop.wait(.05)
                    before=sample_tree(renderer);t=time.perf_counter()
                    thread=threading.Thread(target=capture,daemon=True);thread.start()
                    try:
                        timings={};res=voice.prepare_neural(text,name,language,regional=True,renderer=renderer,timings=timings)
                        assert res is not None
                    finally:
                        stop.set();thread.join()
                    after=sample_tree(renderer);samples.append(after)
                    row=dict(persona=name,language=language,attempt=attempt,wall_ms=(time.perf_counter()-t)*1000,
                             before=before,after=after,peak_sampled_tree_rss=max((sum(p["rss_bytes"] for p in s) for s in samples),default=0),
                             sampled_max_processes=max(map(len,samples),default=0),timings=timings,samples=samples,
                             gpu_utilization=None,scope="sum of sampled Windows process-tree working sets; shared pages can be double-counted; not GPU memory")
                    print(json.dumps({k:v for k,v in row.items() if k!="samples"}),flush=True)
                    with a.output.open("a",encoding="utf-8") as f:f.write(json.dumps(row)+"\n")
        finally: renderer.close()
if __name__=="__main__": main()
