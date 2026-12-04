"""Display smoke test for the native window with a synthetic local backend."""
import importlib.machinery
import importlib.util
import hashlib
import json
import tempfile
import time
import threading
import os
import subprocess
import sys
import shutil
import tkinter as tk
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from mia_release import Release
from mia_update import apply, update_lock
from mia_desktop_session import DesktopSession
from mia_character import CLIPS, DIRECTIONS, EXERCISE_CLIPS, HEIGHT, THINKING, ROUTINES, OUTFITS, WIDTH, automatic_activities
from mia_detail_art import DETAIL_ROOT, strip_member
from mia_sprite import CharacterArt
from mia_voice import Transcript

ROOT=Path(__file__).resolve().parent
loader=importlib.machinery.SourceFileLoader("mia_desktop",str(ROOT/"mia_desktop.pyw"))
spec=importlib.util.spec_from_loader(loader.name,loader)
ui=importlib.util.module_from_spec(spec)
loader.exec_module(ui)

def check_rollback_relaunch(folder):
    app_dir = folder / "installed"
    staged = folder / "staged"
    app_dir.mkdir()
    staged.mkdir()
    for name in ("mia_update_window.py","mia_update.py","mia_release.py","mia_maintenance.py"):
        shutil.copyfile(ROOT/name, app_dir/name)
        shutil.copyfile(ROOT/name, staged/name)
    launch = app_dir/"mia_desktop.pyw"
    launch.write_text("from pathlib import Path\nPath('reopened.txt').write_text('restored')\n", encoding="utf-8")
    (staged/launch.name).write_text("raise RuntimeError('Wrong launcher')\n", encoding="utf-8")
    memory = app_dir/"mind.sqlite3"
    memory.write_bytes(b"untouched synthetic data")
    with update_lock(app_dir) as control:
        assert apply(app_dir,control,staged,"e"*40) == (True, 1)
    subprocess.run([sys.executable,str(app_dir/"mia_update_window.py"),"rollback"],
                   cwd=app_dir, check=True, timeout=30)
    marker = app_dir/"reopened.txt"
    end = time.monotonic() + 10
    while not marker.is_file() and time.monotonic() < end:
        time.sleep(.05)
    assert marker.read_text() == "restored", "Rollback did not reopen the restored launcher"
    assert memory.read_bytes() == b"untouched synthetic data"
    print("Windowed rollback reopened the restored launcher with memory intact.", flush=True)

def check_scaled_layouts():
    # Each DPI case is a real native window in a clean interpreter. Reusing
    # destroyed Tk roots and a worker factory closed over the previous test's
    # database can leave stale Tcl objects or shared fixture state on Windows.
    for scale in (125,150):
        subprocess.run([sys.executable, str(ROOT / "evaluate_desktop.py"),
                        "--scaled-layout", str(scale)], check=True, timeout=90)
    print("Native layout passed at 125% and 150% Tk scaling.", flush=True)


def check_scaled_layout(scale):
    # Isolate the layout fixture from all saved voice/profile settings in the
    # long desktop smoke test. Use the real worker with synthetic I/O as before.
    with tempfile.TemporaryDirectory(prefix=f"mia-dpi-{scale}-") as folder:
        def make_session():
            session = DesktopSession(Path(folder) / "layout.sqlite3", Model(), Speech())
            session.say = lambda reply: True
            return session
        original = ui.Worker
        root = tk.Tk()
        root.tk.call("tk", "scaling", (96/72) * scale / 100)
        try:
            with patch.object(ui, "Worker", side_effect=lambda: original(make_session)):
                app = ui.App(root, check_on_start=False)
            phase = "startup"
            try:
                wait(root, lambda: not app.busy and "Owner" in app.profile_names)
                phase = "owner profile and microphones"
                app.profile.set("Owner")
                app.choose_profile()
                wait(root, lambda: not app.busy and app.profile_selected
                     and "5: Synthetic microphone" in app.devices)
                assert app.active_name == "Owner"
                phase = "synthetic conversation"
                app.command("/chat Check scaled layout")
                wait(root, lambda: not app.busy)
                assert "Synthetic desktop response" in app.chat.get("1.0", "end")
                for geometry in ("920x560", "1280x720"):
                    phase = geometry
                    root.geometry(geometry)
                    check_layout(root,app)
                    check_full_body(app)
                    capture(root,f"layout-{geometry}-tk-{scale}")
                # Exercise the exact profile-open path repeatedly in the same
                # native window, not just startup in fresh subprocesses.
                phase = "create secondary profile"
                app.submit("create_profile", "DPI test profile")
                wait(root, lambda: not app.busy and app.profile_selected
                     and app.active_name == "DPI test profile")
                assert not app.spoken.get(), "Secondary profile inherited Owner preferences"
                for attempt in range(1, 4):
                    for name in ("Owner", "DPI test profile"):
                        phase = f"profile reopen {attempt}: {name}"
                        assert str(app.profile_box.cget("state")) == "readonly"
                        app.profile.set(name)
                        app.choose_profile()
                        assert app.busy, "Profile switch was not submitted"
                        wait(root, lambda: not app.busy and app.profile_selected
                             and app.active_name == name
                             and "5: Synthetic microphone" in app.devices)
                        assert str(app.entry.cget("state")) == "normal"
                        assert app.spoken.get() == (name == "Owner")
                        assert not app.chat.get("1.0", "end").strip()
                        assert app.home.winfo_viewable()
                        check_layout(root, app)
                phase = "final owner reopen"
                app.profile.set("Owner")
                app.choose_profile()
                wait(root, lambda: not app.busy and app.profile_selected
                     and app.active_name == "Owner")
                app.command("/chat Verify final profile reopen")
                wait(root, lambda: not app.busy)
                assert "Synthetic desktop response" in app.chat.get("1.0", "end")
                check_layout(root, app)
                check_full_body(app)
                print(f"Native layout passed at {scale}% Tk scaling; "
                      "seven repeated profile switches and final conversation passed.", flush=True)
            except BaseException:
                print(f"DPI {scale}% failed at {phase}: status={app.status.get()!r}, "
                      f"job={app.current_job!r}, busy={app.busy}, "
                      f"profile_selected={app.profile_selected}, "
                      f"worker_alive={app.worker.thread.is_alive()}", flush=True)
                capture(root, f"failure-dpi-{scale}")
                raise
            finally:
                app.worker.submit("close")
                app.worker.thread.join(timeout=10)
                assert not app.worker.thread.is_alive()
        finally:
            root.destroy()
            assert not root.tk.call("after","info"), "Destroyed window left Tk callbacks queued"

class Model:
    def answer(self,message,context):
        time.sleep(0.15)
        return "Synthetic desktop response"

class Speech:
    model=None
    device=None
    def microphones(self):
        return [(5,"Synthetic microphone")]
    def load(self,download=False):
        assert not download
        self.model=object()
    def record(self,seconds,progress=None,stop=None):
        assert seconds==20 and stop is not None
        if progress:
            progress("Get ready — recording starts after the tone.")
            progress("Listening — speak now · 20s")
        assert stop.wait(8), "Done did not reach the recording worker"
        if progress:
            progress("Recording complete.")
        return None
    def transcribe(self,audio,language):
        return Transcript("Hola","es",0.99)

def wait(root,predicate,seconds=10):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        root.update()
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError(f"UI event did not arrive within {seconds}s")

def check_layout(root,app):
    root.update_idletasks()
    root.update()
    assert app.composer.winfo_ismapped(), "Composer disappeared"
    assert app.footer.winfo_ismapped(), "Footer disappeared"
    for widget in (app.entry,app.keyboard_button,app.mic_button,app.send_button,app.replay_button):
        assert widget.winfo_ismapped(), "Composer control disappeared"
        assert widget.winfo_rooty()+widget.winfo_height() <= app.composer.winfo_rooty()+app.composer.winfo_height(), "Composer control clipped vertically"
        assert widget.winfo_rootx()+widget.winfo_width() <= app.composer.winfo_rootx()+app.composer.winfo_width(), "Composer control clipped horizontally"
    if app.chat.winfo_viewable():
        assert app.chat.winfo_rooty()+app.chat.winfo_height() <= app.composer.winfo_rooty(), "Chat overlapped composer"

def capture(root,name):
    directory=os.environ.get('MIA_TEST_SCREENSHOTS')
    if directory:
        root.update_idletasks()
        root.update()
        target=Path(directory)
        target.mkdir(parents=True,exist_ok=True)
        subprocess.run(['import','-window',hex(root.winfo_id()),str(target/(name+'.png'))],check=True,timeout=15)

def check_character_art(app):
    art = app.avatar.art
    assert set(art.available) == set(OUTFITS), "Shipped outfit sheet missing"
    assert art.gba_available, "New gym artwork failed integrity validation"
    assert art.exercise_data is not None, "Gym exercise artwork failed integrity validation"
    assert art.frame("gym","idle",0,1).transparency_get(0,0), "Gym sprite background is opaque"
    large=art.frame("gym","idle",0,-2)
    assert (large.width(),large.height())==(224,352), "Pixel-art enlargement failed"
    def pixels(image):
        return image.tk.call(str(image), "data", "-format", "png")
    for clip in (*DIRECTIONS, "jogging", *EXERCISE_CLIPS):
        for scale in (1, 3, (3, 2)):
            frames = [art.frame("gym", clip, i, scale) for i in range(CLIPS[clip])]
            assert len({pixels(frame) for frame in frames}) == CLIPS[clip], (clip, scale, "Repeated motion beat")
            for frame in frames:
                for x in range(frame.width()):
                    assert frame.transparency_get(x, 0)
                    assert frame.transparency_get(x, frame.height() - 1)
                for y in range(frame.height()):
                    assert frame.transparency_get(0, y)
                    assert frame.transparency_get(frame.width() - 1, y)
    # Private frames use the same canonical head and opaque stall regardless
    # of current outfit. Test the real Tk image rather than the old atlas cell.
    for index in range(CLIPS["private"]):
        private = art.frame("gym", "private", index, 1)
        assert (private.width(), private.height()) == (112, 176)
        assert all(not private.transparency_get(x,y)
                   for x in range(25,106) for y in range(58,154)), "Privacy enclosure is not opaque"
        assert pixels(private) == pixels(art.frame("business", "private", index, 1))
        fallback = None
        try:
            art.gba_available = False
            fallback = art.private_shower_frame(index, 1)
        finally:
            art.gba_available = True
        assert all(not fallback.transparency_get(x,y)
                   for x,y in ((25,58),(65,100),(105,153)))
        assert pixels(private) != pixels(fallback), "Canonical head was not composited"
    for outfit in art.available:
        torso = pixels(art.frame(outfit, "idle", 0, 1))
        assert len(torso) > 100, outfit
        walk = {pixels(art.frame(outfit, "down", i, 1)) for i in range(CLIPS["down"])}
        for clip in (*THINKING, *ROUTINES):
            images = {pixels(art.frame(outfit, clip, i, 1)) for i in range(CLIPS[clip])}
            assert len(images) >= 3, (outfit, clip, "Insufficient motion frames")
            if clip not in THINKING[:4]:
                assert images - walk, (outfit, clip, "Walk frames reused")
        mouths = {pixels(art.frame(outfit, f"talk{i}", 0, 1)) for i in range(4)}
        assert len(mouths) == 4, (outfit, "Missing speaking mouth shapes")


def check_replacement_art(app):
    assert app.avatar.art.detail_root == DETAIL_ROOT
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        colors = (("#bb6821", "#d29243"), ("#2059bd", "#5299df"))
        strips = []
        for scale, palette in zip((1, 4), colors, strict=True):
            width, height = WIDTH * scale, HEIGHT * scale
            strip = tk.PhotoImage(master=app.root, width=width, height=height * CLIPS["idle"])
            for phase in range(CLIPS["idle"]):
                y = height * phase
                strip.put(palette[phase % 2], to=(4 * scale, y + 3 * scale, 8 * scale, y + 7 * scale))
            strips.append(strip.tk.call(str(strip), "data", "-format", "png"))
        registry = root / "approved.json"
        baseline = app.avatar.art
        with patch("mia_sprite.PACK_ROOT", root):
            without_approval = CharacterArt(app.root)
            assert not without_approval.approved_clip("gym", "idle")
            for broken in (False, True):
                logical, detailed = strips
                if broken:
                    detailed = detailed[:29]  # Correct signed header, undecodable by Tk.
                assets = (logical, detailed)
                with ZipFile(root / "gym.zip", "w") as pack:
                    for scale, data in zip((1, 4), assets, strict=True):
                        pack.writestr(strip_member("idle", scale), data)
                digest = [hashlib.sha256(data).hexdigest() for data in assets]
                registry.write_text(json.dumps({"schema": 1, "source_revision": "a" * 40,
                                                "outfits": {"gym": {"idle": digest, "private": digest}}}),
                                    encoding="utf-8")
                art = CharacterArt(app.root)
                assert not art.approved_clip("gym", "private")
                assert not art.approved_clip("business", "idle")
                for detail, palette in zip((False, True), colors, strict=True):
                    for phase in range(CLIPS["idle"]):
                        image = art.frame("gym", "idle", phase, 1, detail=detail)
                        assert (image.width(), image.height()) == (WIDTH, HEIGHT)
                        if broken:
                            fallback = baseline.frame("gym", "idle", phase, 1, detail=detail)
                            assert image.tk.call(str(image), "data", "-format", "png") == (
                                fallback.tk.call(str(fallback), "data", "-format", "png"))
                        else:
                            rgb = bytes.fromhex(palette[phase % 2][1:])
                            assert image.get(5, 4) == tuple(rgb)
                            assert image.transparency_get(5, 0)
        loose = root / "detail"
        clip = loose / "gym" / "idle"
        clip.mkdir(parents=True)
        for phase in range(CLIPS["idle"]):
            frame = tk.PhotoImage(master=app.root, width=WIDTH * 4, height=HEIGHT * 4)
            frame.put("#c27e47", to=(16, 12, 32, 28))
            frame.write(str(clip / f"{phase:02d}.png"), format="png")
        with patch("mia_sprite.DETAIL_ROOT", loose):
            art = CharacterArt(app.root)
            assert art.frame("gym", "idle", 0, 1, detail=True).get(5, 4) == (194, 126, 71)
            assert art.frame("gym", "idle", 0, 1).transparency_get(5, 4)
    print("Native artwork passed paired approval, exact cells, whole-clip fallback and loose detail routing.")


def check_full_body(app):
    label = app.portrait_label
    assert label.winfo_viewable(), "Full-body avatar not visible"
    assert label.winfo_rooty() >= app.stage.winfo_rooty()
    assert label.winfo_rooty() + label.winfo_height() <= app.stage.winfo_rooty() + app.stage.winfo_height()
    assert app.portrait.image.height() <= label.winfo_height()


def capture_exercise_review(app):
    if not os.environ.get("MIA_TEST_SCREENSHOTS"):
        return
    poses = {"triceps": 0, "curls": 4, "lateral_raises": 4, "squats": 4,
             "stationary_cycling": 1, "cycling": 6, "jogging": 2}
    cycle = app.avatar.cycle
    status = app.status.get()
    # Drive the normal avatar and portrait through review poses in the test
    # window. The automatic activity picker is exercised separately.
    cycle.active = True
    try:
        for clip, phase in poses.items():
            cycle.direction, cycle.phase = clip, phase
            app.status.set(f"Animation review · {clip.replace('_', ' ')}")
            app.avatar.render()
            check_full_body(app)
            capture(app.root, f"exercise-{clip}")
    finally:
        cycle.stop()
        app.status.set(status)
        app.avatar.render()

def main():
    with tempfile.TemporaryDirectory() as folder:
        original=ui.Worker
        speech_started=threading.Event()
        speech_release=threading.Event()
        speech_mode={"pcm":False}
        def make_session():
            session=DesktopSession(Path(folder)/"test.sqlite3",Model(),Speech())
            def say(reply):
                if speech_mode["pcm"]:
                    session.viseme_sink({"wave_visemes":[(0,0),(70,1),(3000,0)]})
                else:
                    session.viseme_sink({"id":7,"position_ms":0,"duration_ms":5000})
                speech_started.set()
                if not speech_release.wait(8):
                    raise RuntimeError("Test speech release timed out")
                return True
            session.say=say
            return session
        ui.Worker=lambda:original(make_session)
        root=tk.Tk()
        app=ui.App(root,check_on_start=False)
        try:
            wait(root,lambda:not app.busy and "Owner" in app.profile_names)
            assert not app.profile_selected and str(app.entry.cget("state"))=="disabled"
            assert app.avatar.available, "MIA sprite asset failed to load"
            check_character_art(app)
            check_replacement_art(app)
            capture(root,"01-profile-selection")
            app.profile.set("Owner")
            app.choose_profile()
            try:
                wait(root,lambda:not app.busy and "5: Synthetic microphone" in app.devices,seconds=30)
            except AssertionError:
                print("Profile diagnostics:", app.status.get(), app.busy, app.active_id, app.devices, flush=True)
                raise
            assert app.home.winfo_viewable() and not app.chat.winfo_viewable()
            assert not app.options.winfo_ismapped()
            assert app.spoken_box.winfo_ismapped()
            assert app.replay_button.cget("text")=="Speak aloud"
            capture(root,"02-home")
            app.toggle_settings()
            root.update()
            assert app.options.winfo_ismapped()
            app.toggle_settings()
            check_layout(root,app)
            root.geometry("640x420")
            root.update()
            assert app.composer.winfo_width()>500
            check_layout(root,app)
            app.entry.insert(0,"/chat Explain learning")
            app.send()
            assert app.busy
            assert app.avatar.cycle.active, "Thinking sprite did not start"
            direction=app.avatar.cycle.direction
            app.avatar.cycle.advance()
            assert app.avatar.cycle.direction==direction
            wait(root,lambda:not app.busy)
            assert not app.avatar.cycle.active and app.avatar.cycle.current()==("down",0)
            assert "Synthetic desktop response" in app.chat.get("1.0","end")
            assert app.chat.winfo_viewable() and not app.home.winfo_viewable()
            check_layout(root,app)
            capture(root,"03-conversation")
            original_choice = app.avatar.cycle.choose
            root.geometry("1280x720")
            root.update()
            for activity in automatic_activities("gym",app.avatar.art.gba_available):
                app.avatar.cycle.choose = lambda _, selected=activity: selected
                app.entry.insert(0,"/chat Verify the activity frames")
                app.send()
                assert app.avatar.cycle.current() == (activity,0)
                for phase in range(1, CLIPS[activity]):
                    previous = app.avatar.image
                    app.avatar.clear_timer()
                    app.avatar.tick()
                    assert app.avatar.image is not previous and app.avatar.cycle.current() == (activity, phase)
                capture(root,"activity-"+activity)
                wait(root,lambda:not app.busy)
                assert app.avatar.cycle.current()==("down",0)
            capture_exercise_review(app)
            root.geometry("640x420")
            root.update()
            # Keep triceps in visual review even if a chooser returns it.
            app.avatar.cycle.choose = lambda _: "triceps"
            app.entry.insert(0,"/chat Check quarantined animation")
            app.send()
            assert app.avatar.cycle.current()[0] != "triceps"
            wait(root,lambda:not app.busy)
            app.avatar.cycle.choose = original_choice
            app.listen()
            wait(root,lambda:app.recording and app.mic_button.cget("text")=="Done")
            assert app.busy
            app.mic_button.invoke()
            wait(root,lambda:app.pending and not app.busy)
            assert app.entry.get()=="Hola"
            assert app.mic_button.cget("text")=="Mic"
            app.keyboard_button.invoke()
            assert app.keyboard.window is not None
            app.entry.icursor("end")
            app.keyboard.put("ñ")
            assert app.entry.get()=="Holañ"
            app.keyboard.backspace()
            assert app.entry.get()=="Hola"
            app.keyboard.hide()
            check_layout(root,app)
            capture(root,"04-voice-review")
            assert app.spoken.get(), "Owner auto speak should default on"
            app.send()
            wait(root,lambda:speech_started.is_set() and app.portrait.active)
            speech_release.set()
            wait(root,lambda:not app.busy)
            speech_started.clear()
            speech_release.clear()
            assert "¡Hola! Soy Mia" in app.chat.get("1.0","end")
            app.spoken.set(True)
            app.save_settings()
            wait(root,lambda:not app.busy)
            app.entry.insert(0,"/chat Explain memory")
            # Slash commands do not speak; use a normal neural conversation turn.
            app.entry.delete(0,"end")
            app.entry.insert(0,"Tell me something interesting about astronomy.")
            app.send()
            wait(root,lambda:speech_started.is_set() and app.status.get()=="MIA is speaking...")
            assert app.busy
            assert app.portrait.available and app.portrait.active, "Speaking portrait unavailable"
            assert app.portrait.index==3, "Viseme cue not reflected in portrait"
            assert not app.avatar.cycle.active
            check_layout(root,app)
            check_full_body(app)
            capture(root,"05-speaking-locked")
            assert str(app.entry.cget("state"))=="disabled"
            assert str(app.send_button.cget("state"))=="disabled"
            assert str(app.mic_button.cget("state"))=="disabled"
            assert str(app.top_voice.cget("state"))=="disabled"
            assert str(app.update_button.cget("state"))=="disabled"
            app.send()
            app.listen()
            app.command("/newchat")
            assert app.worker.jobs.empty()
            speech_release.set()
            wait(root,lambda:not app.busy)
            assert str(app.entry.cget("state"))=="normal"
            assert not app.portrait.active
            assert str(app.replay_button.cget("state"))=="normal"
            previous_chat=app.chat.get("1.0","end")
            speech_started.clear()
            speech_release.clear()
            speech_mode["pcm"]=True
            root.geometry("1280x720")
            app.replay_voice()
            wait(root,lambda:speech_started.is_set() and app.portrait.active and app.portrait.index==2)
            assert app.busy and str(app.replay_button.cget("state"))=="disabled"
            assert str(app.entry.cget("state"))=="disabled"
            check_full_body(app)
            capture(root,"13-full-body-replay-1280x720")
            assert app.portrait.image.height() >= 176, "Wide view lost full-size avatar"
            app.replay_voice()
            app.send()
            assert app.worker.jobs.empty()
            speech_release.set()
            wait(root,lambda:not app.busy)
            assert app.chat.get("1.0","end")==previous_chat, "Replay duplicated the chat"
            assert not app.portrait.active
            speech_started.clear()
            speech_release.clear()
            app.audition("es")
            wait(root,lambda:speech_started.is_set() and app.portrait.active)
            check_full_body(app)
            speech_release.set()
            wait(root,lambda:not app.busy)
            assert app.chat.get("1.0","end")==previous_chat, "Audition modified the chat"
            root.geometry("640x420")
            app.command("/memory")
            wait(root,lambda:not app.busy)
            assert "None." in app.chat.get("1.0","end")
            app.command("/newchat")
            wait(root,lambda:not app.busy)
            root.update_idletasks()
            assert app.home.winfo_manager()=="place" and not app.chat_frame.winfo_manager(), (app.status.get(),app.chat.get("1.0","end"))
            try:
                wait(root,lambda:app.home.winfo_viewable() and not app.chat.winfo_viewable())
            except AssertionError:
                print("New-chat geometry:", [(w.winfo_name(),w.winfo_manager(),w.winfo_ismapped(),w.winfo_viewable(),w.winfo_geometry()) for w in (root,app.stage,app.home,app.chat_frame,app.chat)],flush=True)
                capture(root,"failure-new-chat")
                raise
            assert not app.chat.get("1.0","end").strip()
            assert app.replay_reply is None and str(app.replay_button.cget("state"))=="disabled"
            assert app.stage.winfo_height()>=80, "Welcome stage collapsed"
            app.spoken.set(False)
            app.save_settings()
            wait(root,lambda:not app.busy)
            app.command("Wear Charcoal suit")
            wait(root,lambda:app.avatar.wardrobe.active)
            assert app.busy and str(app.entry.cget("state"))=="disabled"
            assert app.avatar.wardrobe.outfit=="gym"
            check_full_body(app)
            capture(root,"09-changing-outfit")
            wait(root,lambda:not app.busy)
            assert app.avatar.wardrobe.outfit=="business"
            capture(root,"10-business-attire")
            app.command("Ponte blusa y falda")
            wait(root,lambda:app.avatar.wardrobe.active)
            app.cancel_outfit()
            assert not app.busy and app.avatar.wardrobe.outfit=="business"
            assert not app.avatar.wardrobe.active
            app.avatar.wardrobe.choose=lambda options:options[0]
            render_frame = app.avatar.art.frame
            def fail_private_frame(outfit, clip, index, divisor, bathroom=False, detail=False):
                # The full-size renderer now uses a fractional fit tuple.
                # Target it explicitly; never confuse a small sprite with it.
                if clip == "private" and isinstance(divisor, tuple):
                    raise tk.TclError("synthetic full-body decode failure")
                return render_frame(outfit,clip,index,divisor,bathroom,detail=detail)
            with patch.object(app.avatar.art,"frame",side_effect=fail_private_frame):
                app.command("take a shower")
                wait(root,lambda:"previous outfit is still saved" in app.status.get(),seconds=30)
                assert not app.busy and not app.avatar.wardrobe.active
                assert app.avatar.wardrobe.outfit=="business"
                assert str(app.entry.cget("state"))=="normal"
            stages = []
            original_stage = app.avatar.begin_stage
            def trace_stage(stage,progress,done):
                stages.append(stage.clip if stage else "complete")
                print("Wardrobe stage:",stages[-1],flush=True)
                return original_stage(stage,progress,done)
            app.avatar.begin_stage=trace_stage
            app.command("take a shower")
            try:
                wait(root,lambda:app.avatar.dressing_frame=="remove_outer",seconds=30)
                assert app.avatar.in_bathroom()
                assert not app.portrait.image.transparency_get(4,8), "Bathroom disappeared during a covered change"
                capture(root,"14-bathroom-covered-change")
                wait(root,lambda:app.avatar.dressing_frame=="private",seconds=30)
            except AssertionError:
                print("Shower diagnostics:",stages,app.status.get(),app.busy,app.avatar.state(),flush=True)
                raise
            assert app.busy and str(app.update_button.cget("state"))=="disabled"
            check_full_body(app)
            capture(root,"11-private-shower")
            wait(root,lambda:app.avatar.dressing_frame=="dry",seconds=30)
            capture(root,"12-towel-drying")
            wait(root,lambda:not app.busy,seconds=30)
            assert stages==["enter","remove_outer","remove_lower","shower_controls","private","dry","put_on_lower","shirt","adjust","exit","complete"], stages
            app.avatar.begin_stage=original_stage
            assert app.avatar.wardrobe.outfit=="casual"
            app.spoken.set(True)
            app.save_settings()
            wait(root,lambda:not app.busy)
            app.submit("choose_voice","Claude",False)
            wait(root,lambda:not app.busy)
            assert app.selected_voice=="Claude"
            app.submit("choose_voice","Dora",False)
            wait(root,lambda:not app.busy)
            assert app.selected_voice=="Dora"
            app.submit("create_profile","Test family member")
            wait(root,lambda:not app.busy and app.active_name=="Test family member")
            wait(root,lambda:app.home.winfo_viewable() and not app.chat.winfo_viewable())
            assert not app.spoken.get()
            assert app.avatar.wardrobe.outfit=="gym"
            root.geometry("920x560")
            capture(root,"06-family-profile")
            app.profile.set("Owner")
            app.choose_profile()
            wait(root,lambda:not app.busy and app.active_name=="Owner")
            assert app.spoken.get()
            assert app.avatar.wardrobe.outfit=="casual"
            app.toggle_settings()
            check_layout(root,app)
            capture(root,"07-settings")
            app.toggle_settings()
            root.geometry("1280x720")
            check_layout(root,app)
            capture(root,"08-wide-layout")
            assert app.app_icon is not None, "Project Mia icon failed to load"
            assert "Project Mia" in root.title()
            # Exercise the real update button with a simulated public release.
            # Do not publish or install an actual release from the GUI fixture.
            fake_release=Release("9.0.0","a"*40,"b"*40)
            with patch.object(ui,"check_release",return_value=fake_release):
                app.update_button.invoke()
                wait(root,lambda:not app.update_checking and app.update_target==fake_release)
            assert "9.0.0" in app.update_button.cget("text")
            with patch.object(ui.messagebox,"askyesno",return_value=False):
                app.update_button.invoke()
                assert app.restart_release is None and not app.closing
            with patch.object(ui.messagebox,"askyesno",return_value=True), patch.object(app,"close") as close:
                app.update_button.invoke()
                close.assert_called_once_with()
                assert app.restart_release==fake_release
            app.restart_release=None
            app.update_target=None
            with patch.object(ui,"check_release",side_effect=OSError("offline fixture")):
                app.update_button.invoke()
                wait(root,lambda:not app.update_checking)
            assert "unavailable" in app.update_button.cget("text")
            assert app.restart_release is None
            print("Update button: discovery, decline, approved close dispatch and offline error passed.")
            # Exercise the menu action rather than killing the GUI process.
            app.menu.invoke("Save and quit")
            assert app.closing
            app.worker.thread.join(timeout=10)
            assert not app.worker.thread.is_alive(), "Save and quit did not close the worker"
            print("Desktop smoke test passed: native window, worker, typed reply, reviewed speech and memory.")
        finally:
            speech_release.set()
            app.worker.submit("close")
            app.worker.thread.join(timeout=10)
            assert not app.worker.thread.is_alive()
            root.destroy()
        check_rollback_relaunch(Path(folder))
        check_scaled_layouts()

if __name__=="__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--scaled-layout":
        scale = int(sys.argv[2])
        if scale not in (125, 150):
            raise SystemExit("Unsupported DPI fixture")
        check_scaled_layout(scale)
    else:
        main()
