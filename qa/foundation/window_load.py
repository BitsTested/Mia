"""Opt-in hosted Tk probe for an installed 0.9.6 worker. Run via qa/rc096/windows.py.

One fresh process per arm. Select the same approved direction through the
renderer choice hook. Both must load the approved sheet on startup. The
reference arm evicts that one sheet to measure a cold first-use decode.
Measure render calls and Tk callbacks, never claim hardware display times.
The actual replay worker renders a reviewed answer. Only the audio sink is
simulated, pacing the UI to the real PCM duration without using speakers.
"""
import ctypes
from ctypes import wintypes
from hashlib import sha256
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import io
from math import ceil
from statistics import median
import sys
from time import perf_counter as clock
from unittest.mock import patch
import wave


class Memory(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                ("peak", ctypes.c_size_t), ("working", ctypes.c_size_t),
                ("other", ctypes.c_size_t * 6), ("private", ctypes.c_size_t)]


def memory(child=None):
    read = ctypes.WinDLL("psapi").GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD]
    read.restype = wintypes.BOOL
    mem = Memory()
    mem.size = ctypes.sizeof(mem)
    handle = -1 if child is None else int(child._handle)
    if not read(handle, ctypes.byref(mem), mem.size):
        raise ctypes.WinError()
    return dict(rss=mem.working, peak_rss=mem.peak, private_bytes=mem.private)


def stats(values):
    v = sorted(values)
    return dict(count=len(v), median=median(v), p95=v[ceil(.95*len(v))-1],
                maximum=v[-1]) if v else dict(count=0)


def run(app, phase, report):
    start = clock()
    import tkinter as tk
    import mia_neural_voice as voice
    import mia_walk_1ef7 as approved
    from mia_rc_host import select
    loader = SourceFileLoader("window_lab_desktop", str(app / "mia_desktop.pyw"))
    desktop = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(desktop)
    model = select(app, None)
    assert model and model.native_rc
    root = tk.Tk()
    errors = []

    def failed(kind, exc, tb):
        errors.append(exc.with_traceback(tb))
        root.quit()

    root.report_callback_exception = failed
    ui = desktop.App(root, check_on_start=False, runtime=model)
    try:
        sprite = ui.avatar
        sprite.cycle.choose = lambda _: "right"
        art = sprite.art
        assert sprite.available and len(art.walk_1ef7_clips) == 4
        assert art.walk_1ef7_data == approved.ASSET.read_bytes()
        # The product now preloads the shared walk sheet. Check this in
        # both fresh processes, then reproduce the former cold miss in
        # the reference process only. Neither arm modifies the PNG.
        assert phase in ("default", "preload")
        assert approved.SOURCE in art.sheets
        result = dict(app_construct_s=clock()-start, source_sha256=sha256(art.walk_1ef7_data).hexdigest(),
                      before_preload=memory(), timer_ms=20, trials=[], clips=[], audible_s=None,
                      loaded_at_start=True, evicted_for_control=phase == "default")
        if phase == "default":
            del art.sheets[approved.SOURCE]
            assert approved.SOURCE not in art.sheets
        else:
            cached = art.sheets[approved.SOURCE]
            assert art.sheet(approved.SOURCE) is cached
            del cached
        result.update(after_preload=memory())
    except BaseException:
        # A failed precondition must not leave the non-daemon worker
        # running until the outer phase timeout.
        ui.worker.submit("close")
        ui.worker.thread.join(20)
        root.destroy()
        raise
    # "right" begins on alternating foot contacts on two consecutive requests.
    prompts = ("Why do stars twinkle at night?", "Why does the moon sometimes look red during an eclipse?")
    images, ticks, portrait_ticks = [], [], []
    step, child, row = "choose", None, None
    render = sprite.render
    portrait = ui.portrait.render

    def observe():
        before = clock()
        render()
        if step == "reply" and sprite.cycle.active:
            direction, frame = sprite.cycle.current()
            assert direction == "right"
            item = dict(frame=frame, render_ms=1000*(clock()-before), at_s=clock()-sent)
            row["frames"].append(item)
            if len(row["frames"]) == 1:
                images.append(sprite.image)
                # Wait for Tk to drain pending geometry and drawing work.
                root.after_idle(lambda: item.update(idle_s=clock()-sent))

    def observe_portrait():
        before = clock()
        portrait()
        if step == "replay":
            portrait_ticks.append(dict(at_s=clock()-sent, speaking=ui.portrait.active,
                                       render_ms=1000*(clock()-before)))

    def silent(audio, stop):
        prepared = clock()
        with wave.open(io.BytesIO(audio), "rb") as wav:
            duration = wav.getnframes()/wav.getframerate()
        assert duration > 0 and stop is not None
        result["clips"].append(dict(ready_s=prepared-sent, duration_s=duration,
                                    sha256=sha256(audio).hexdigest()))
        return not stop.wait(duration)

    def tick():
        nonlocal step, sent, row, child
        now = clock()
        if now-start > 380:
            raise TimeoutError("Window lab timed out in "+step)
        if step == "choose" and not ui.busy:
            assert ui.runtime_state == "ready" and model.owned() and root.winfo_viewable()
            child = model.proc
            result.update(chooser_s=now-start, chooser_memory=memory())
            ui.profile_box.set("Owner")
            ui.profile_box.event_generate("<<ComboboxSelected>>")
            step = "send"
        elif step == "send" and not ui.busy and ui.profile_selected:
            assert ui.active_id == "owner" and not ui.spoken.get()
            index = len(result["trials"])
            row = dict(prompt=prompts[index], frames=[], stream_ticks=0,
                       sheet_cached=approved.SOURCE in art.sheets)
            if index == 0:
                assert row["sheet_cached"] == (phase == "preload")
            result["trials"].append(row)
            result.setdefault("owner_ready_s", now-start)
            assert ui.entry.winfo_viewable() and ui.entry.get() == ""
            ui.entry.insert(0, row["prompt"])
            step, sent = "reply", clock()
            ticks[:] = [sent]
            ui.send_button.invoke()
            assert ui.busy and ui.current_job == "respond"
        elif step in ("reply", "replay"):
            ticks.append(now)
            if ui.busy:
                if step == "reply" and model.dispatch.get("transport_stage") == "streaming":
                    row["stream_ticks"] += 1
                if "draft_ms" not in row:
                    # Exercise the app's touch-key callback without sending another request.
                    assert ui.can_draft() and not ui.send_button.instate(["!disabled"])
                    t = clock()
                    ui.keyboard.put("z")
                    assert ui.entry.get().lower() == "z"
                    ui.keyboard.backspace()
                    assert ui.entry.get() == ""
                    row["draft_ms"] = 1000*(clock()-t)
            else:
                row.update(elapsed_s=now-sent, ui_memory=memory(), runner_memory=memory(child),
                           gaps_ms=stats((b-a)*1000 for a,b in zip(ticks,ticks[1:])))
                assert model.owned() and model.proc is child and model.diagnostics()["starts"] == 1
                assert model.diagnostics()["requests"] == len(result["trials"])
                assert "draft_ms" in row
                if step == "reply":
                    assert model.last_metrics["eval_count"] and not model.last_metrics["output_rejection"]
                    assert ui.replay_reply and ui.last_visible_text_seconds is not None
                    assert ui.replay_reply["text"] in ui.chat.get("1.0", "end")
                    assert row["frames"] and "idle_s" in row["frames"][0]
                    row.update(text=ui.replay_reply["text"], first_visible_s=ui.last_visible_text_seconds,
                               first_frame_sha256=sha256(root.tk.call(str(images[-1]),"data","-format","png")).hexdigest(),
                               metrics={k:model.last_metrics.get(k) for k in ("prompt_eval_count","eval_count",
                                        "cache_n","http_first_text_seconds")})
                    if len(result["trials"]) < len(prompts):
                        step = "send"
                    else:
                        assert ui.selected_voice == "Dora"
                        row = result["replay"] = dict(voice=ui.selected_voice, simulated_sink=True)
                        step, sent = "replay", clock()
                        ticks[:] = [sent]
                        ui.replay_button.invoke()
                        assert ui.busy and ui.current_job == "replay"
                else:
                    assert result["clips"]
                    row.update(portrait=portrait_ticks)
                    cutoff = result["clips"][0]["ready_s"]
                    row["before_waveform_gaps_ms"] = stats((b-a)*1000 for a,b in zip(ticks,ticks[1:])
                                                           if b-sent <= cutoff)
                    result.update(renderer=sprite.timing_summary(), starts=model.diagnostics()["starts"])
                    step = "closing"
                    ui.close()
        if step != "closing":
            root.after(20, tick)

    sent = start
    sprite.render = observe
    ui.portrait.render = observe_portrait
    try:
        with patch.object(voice,"play_audio",silent), patch("mia_lipsync.speak_with_visemes",return_value=False):
            root.after(20,tick)
            root.mainloop()
            if errors:
                raise errors[0]
            assert step == "closing" and ui.closing
            ui.worker.thread.join(20)
            assert not ui.worker.thread.is_alive() and child.poll() is not None
            result["closed"] = True
    finally:
        if ui.worker.thread.is_alive():
            ui.worker.submit("close")
            ui.worker.thread.join(20)
        report("lab-"+phase, step=step, **result)
