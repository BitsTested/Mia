"""Audit live Tk draw order against evaluate_desktop.wait on disposable state.

Synthetic gated worker, real avatar and real event loop. Widget configuration
and idle callbacks cannot prove physical presentation at the display.
"""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
from unittest.mock import patch


def observe(app, root, wait, gate, direction, result):
    avatar = app.avatar
    length = avatar.cycle.lengths[direction]
    changed = avatar.changed
    draws, polls, seen = [], [], []
    result.update(length=length, draws=draws, polls=polls, seen=seen)
    start = monotonic()

    def ms():
        return round(1000*(monotonic()-start), 3)

    def matches(view, phase):
        image = avatar.art.frames.get(("gym", direction, phase, view.divisor, False))
        raw = view.label.cget("image")
        names = raw if isinstance(raw, (list,tuple)) else root.tk.splitlist(raw)
        return (image is not None and view.image is image and
                tuple(map(str, names)) == (str(image),) and bool(view.label.winfo_viewable()))

    def after_render():
        changed()  # The unmodified portrait renderer must run first.
        if not avatar.cycle.active:
            return
        clip, phase = avatar.cycle.current()
        row = dict(ms=ms(), clip=clip, phase=phase, avatar=matches(avatar, phase),
                   portrait=matches(app.portrait, phase))
        draws.append(row)

        def idle():
            row.update(idle_ms=ms(), same_at_idle=(avatar.cycle.active and
                       avatar.cycle.current()==(clip,phase) and matches(avatar,phase)
                       and matches(app.portrait,phase)))
        root.after_idle(idle)

    def sample():
        assert app.busy and avatar.cycle.active
        clip, phase = avatar.cycle.current()
        assert clip == direction
        if not seen or seen[-1]!=phase:
            seen.append(phase)
        now=ms()
        polls.append(dict(ms=now, phase=phase, draws=len(draws),
                          gap_ms=round(now-polls[-1]["ms"],3) if polls else None))
        return len(seen)>=length+1

    avatar.cycle.choose = lambda _:direction
    avatar.changed = after_render
    gate.clear()
    try:
        app.entry.insert(0,"/chat Verify the activity frames")
        app.send()
        wait(root, lambda: avatar.cycle.active)
        sample()
        wait(root, sample, seconds=4)
    finally:
        gate.set()
        avatar.changed = changed
    # Check events already delivered, without manually advancing the renderer.
    wait(root,lambda:not app.busy)
    expected=[(draws[0]["phase"]+i)%length for i in range(length+1)]
    phases=[x["phase"] for x in draws]
    result.update(expected=expected, poll_ok=seen==expected,
                  draw_ok=(phases[:length+1]==expected and expected[0] in (0,length//2)
                           and all(b==(a+1)%length for a,b in zip(phases,phases[1:]))),
                  labels_ok=all(x["clip"]==direction and x["avatar"] and x["portrait"] for x in draws),
                  idle_ok=all(x.get("same_at_idle") for x in draws),
                  max_poll_gap_ms=max(x["gap_ms"] or 0 for x in polls),
                  multiple_draw_polls=[i for i in range(1,len(polls))
                                       if polls[i]["draws"]-polls[i-1]["draws"]>1])
    print(direction,len(draws),result["draw_ok"],result["labels_ok"],result["idle_ok"],
          result["poll_ok"],result["max_poll_gap_ms"],flush=True)


def run(home, record):
    # Import project modules only after isolating home-dependent defaults.
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from evaluate_desktop import DesktopSession, Model, Speech, DIRECTIONS, tk, ui, wait

    gate=Event()
    class Held(Model):
        def answer(self, message, context):
            assert gate.wait(10)
            return super().answer(message,context)

    root=tk.Tk()
    errors=[]
    root.report_callback_exception=lambda _,exc,tb: errors.append(exc.with_traceback(tb))
    record.update(tk=root.tk.call("info","patchlevel"),poll_target_ms=20,
                  source="Synthetic worker gate, native timer and both Tk labels",directions={})
    worker=ui.Worker
    # Match the dependency injection of evaluate_desktop.main without a live engine.
    def fixture():
        session=DesktopSession(home/"test.db",Held(),Speech())
        session.configure("en",False,None)
        return session
    with patch.object(ui,"Worker",lambda:worker(fixture)):
        app=ui.App(root,check_on_start=False)
    try:
        wait(root,lambda:not app.busy and "Owner" in app.profile_names)
        app.profile.set("Owner")
        app.choose_profile()
        wait(root,lambda:not app.busy and "5: Synthetic microphone" in app.devices)
        root.geometry("1280x720")
        root.update()
        assert set(app.avatar.art.walk_1ef7_clips)==set(DIRECTIONS)
        for direction in DIRECTIONS:
            row=record["directions"][direction]={}
            observe(app,root,wait,gate,direction,row)
            if errors:
                raise errors[0]
        record["timing"]=app.avatar.timing_summary()
    finally:
        gate.set()
        app.worker.submit("close")
        app.worker.thread.join(10)
        root.destroy()
        assert not app.worker.thread.is_alive()
    assert all(row[k] for row in record["directions"].values()
               for k in ("poll_ok","draw_ok","labels_ok","idle_ok")), "See the separated checks in the report"


if __name__=="__main__":
    output=Path(sys.argv[1]).resolve()
    if not __debug__ or output.exists():
        raise RuntimeError("Use normal Python and a new evidence path")
    record={}
    try:
        with TemporaryDirectory() as folder:
            os.environ.update(HOME=folder, USERPROFILE=folder, LOCALAPPDATA=folder, APPDATA=folder)
            run(Path(folder),record)
    finally:
        with output.open("x",encoding="utf8") as f:
            json.dump(record,f,indent=2)
            f.write("\n")
