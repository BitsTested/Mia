"""Repeated native Tk interactions with an isolated profile and synthetic model."""
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
import tkinter as tk

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import evaluate_desktop as desktop
from mia_character import DIRECTIONS


def process_metrics(app):
    status=Path("/proc/self/status").read_text().splitlines()
    memory=int(next(line for line in status if line.startswith("VmRSS:")).split()[1])
    threads=int(next(line for line in status if line.startswith("Threads:")).split()[1])
    return {"rss_kib":memory,"threads":threads,"cached_frames":len(app.avatar.art.frames),
            "queued_worker_jobs":app.worker.jobs.qsize()}


class Model:
    def answer(self,message,context):
        sleep(.07)
        return "Synthetic response for the interaction stress fixture."


def run(output):
    old=desktop.ui.Worker
    with TemporaryDirectory() as temp:
        path=Path(temp)/"stress.sqlite3"
        def session():
            instance=desktop.DesktopSession(path,Model(),desktop.Speech())
            instance.configure("auto",False,None)
            return instance

        desktop.ui.Worker=lambda:old(session)
        root=tk.Tk()
        app=desktop.ui.App(root,check_on_start=False)
        observations=[]
        latencies=[]
        try:
            desktop.wait(root,lambda:not app.busy and "Owner" in app.profile_names)
            app.profile.set("Owner")
            app.choose_profile()
            desktop.wait(root,lambda:not app.busy)
            assert app.avatar.set_reconstructed_walk(True)
            observations.append({"turn":0,**process_metrics(app)})
            for i in range(60):
                avatar=app.avatar
                assert avatar.start(DIRECTIONS[i%4])
                desktop.wait(root,lambda:avatar.activity_ticks>=2,seconds=4)
                avatar.stop()
                assert not avatar.cycle.active and avatar.timer is None
                before=app.chat.get("1.0","end").count("Synthetic response")
                app.entry.delete(0,"end")
                question="Explain the next test case" if i%2==0 else "Explica la próxima prueba"
                app.entry.insert(0,"/chat "+question)
                start=perf_counter()
                app.send()
                assert app.busy
                # The input stays live while the worker generates its reply.
                app.entry.insert(0,f"draft {i}")
                desktop.wait(root,lambda:not app.busy,seconds=6)
                latencies.append(round((perf_counter()-start)*1000,3))
                assert app.entry.get()==f"draft {i}"
                assert app.chat.get("1.0","end").count("Synthetic response")==before+1
                assert not app.avatar.cycle.active
                if (i+1)%10==0:
                    report={"turn":i+1,**process_metrics(app)}
                    assert report["cached_frames"]<=110 and report["queued_worker_jobs"]==0
                    observations.append(report)
            output.write_text(json.dumps({
                "method":"Native Tk under Xvfb, actual worker and animation timers, synthetic model",
                "walk_start_stop":len(latencies),"typed_turns":len(latencies),"observations":observations,
                "ui_commit_ms":latencies,"median_first_10_ms":round(median(latencies[:10]),3),
                "median_last_10_ms":round(median(latencies[-10:]),3),"max_ms":max(latencies),
            },indent=2)+"\n")
        finally:
            desktop.ui.Worker=old
            app.close()
            desktop.wait(root,lambda:not app.worker.thread.is_alive(),seconds=20)
            try:
                root.destroy()
            except tk.TclError:
                pass


if __name__=="__main__":
    run(Path(sys.argv[1]))
