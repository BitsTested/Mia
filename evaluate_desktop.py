"""Display smoke test for the native window with a synthetic local backend."""
import importlib.machinery
import json
import importlib.util
import tempfile
import time
import threading
import os
import queue
import subprocess
import sys
import shutil
import tkinter as tk
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from mia_release import Release
from mia_update import apply, update_lock
from mia_desktop_session import DesktopSession
from mia_mind import DEFAULT_MODEL, LocalModel
from mia_character import (ACTIVITIES, APPROVED_ARM_CLIPS, APPROVED_EXERCISES, ARM_INDEX, CLIPS, DIRECTIONS, EXERCISE_INDEX,
                           EXERCISE_REVIEW_ASSET, GBA_INDEX, GBA_REGISTERED_ASSET, GBA_REGISTERED_INDEX,
                           OUTFITS, QUARANTINED_ACTIVITIES, REGISTERED_CLIPS, ROUTINES, THINKING)
from mia_sprite import CharacterArt
from mia_neural_voice import CLAUDE_ENGLISH_PREVIEW_TEXT
from mia_voice import Transcript

ROOT=Path(__file__).resolve().parent
loader=importlib.machinery.SourceFileLoader("mia_desktop",str(ROOT/"mia_desktop.pyw"))
spec=importlib.util.spec_from_loader(loader.name,loader)
ui=importlib.util.module_from_spec(spec)
loader.exec_module(ui)

def check_managed_runtime_import():
    with tempfile.TemporaryDirectory(prefix="mia-runtime-import-") as folder:
        archive=Path(folder)/"ollama-windows-amd64.zip"
        if sys.platform=="win32":
            archive.touch()
            with patch("tools.install_managed_ollama.install") as installer:
                ui.install_runtime_zip(str(archive))
                installer.assert_called_once_with(archive,home=Path.home())
        runtime=Mock(detail="Required Qwen model missing.")
        runtime.prepare.side_effect=["unavailable","missing_model"]
        worker=ui.Worker(lambda:DesktopSession(Path(folder)/"test.sqlite3",Model(),Speech()),runtime)
        app=SimpleNamespace(busy=False,pending=False,closing=False,profile_selected=True,
                            root=None,submit=Mock(wraps=worker.submit))
        try:
            assert worker.events.get(timeout=5)==("runtime","unavailable")
            assert worker.events.get(timeout=5)[0]=="ready"
            with patch.object(ui,"sys",SimpleNamespace(platform="win32")), \
                    patch.object(ui.filedialog,"askopenfilename",side_effect=["",str(archive)]) as picker, \
                    patch.object(ui,"install_runtime_zip") as installer:
                ui.App.select_runtime_zip(app)
                app.submit.assert_not_called()
                app.pending=True
                ui.App.select_runtime_zip(app)
                assert picker.call_count==1
                app.pending=False
                ui.App.select_runtime_zip(app)
                assert worker.events.get(timeout=5)[0]=="status"
                assert worker.events.get(timeout=5)==("runtime","missing_model")
                kind,detail=worker.events.get(timeout=5)
                assert kind=="runtime_detail" and "installed" in detail and "Restore the local Qwen model cache" in detail
                assert worker.events.get(timeout=5)==("idle",None)
                installer.assert_called_once_with(str(archive))
                assert runtime.prepare.call_count==2

                installer.side_effect=FileExistsError("A managed Ollama path already exists.")
                worker.submit("import_runtime",str(archive))
                assert worker.events.get(timeout=5)[0]=="status"
                kind,detail=worker.events.get(timeout=5)
                assert kind=="error" and "Retry local AI engine" in detail
                assert runtime.prepare.call_count==2
        finally:
            worker.submit("close")
            worker.thread.join(timeout=5)
            assert not worker.thread.is_alive()
    print("Offline engine import menu and worker passed with a synthetic importer.")

def check_rollback_relaunch(folder):
    app_dir = folder / "installed"
    staged = folder / "staged"
    app_dir.mkdir()
    staged.mkdir()
    dependencies = (*ROOT.glob("mia_*.py"), ROOT / "mia-qwen-manifest.json")
    for dest in (app_dir, staged):
        for dependency in dependencies:
            shutil.copyfile(dependency, dest / dependency.name)
        (dest / "tools").mkdir()
        shutil.copyfile(ROOT / "tools/install_managed_ollama.py", dest / "tools/install_managed_ollama.py")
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

def check_scaled_layout(scale):
    # A fresh interpreter owns one Tk root and one worker. Reusing a destroyed
    # Tcl interpreter and the preceding fixture's database obscures Windows
    # failures; this is an independent display test, not a persistence test.
    with tempfile.TemporaryDirectory(prefix="mia-scale-") as folder:
        original=ui.Worker
        ui.Worker=lambda:original(lambda:DesktopSession(Path(folder)/"scale.sqlite3",Model(),Speech()))
        root=tk.Tk()
        root.tk.call("tk","scaling",(96/72)*scale/100)
        app=ui.App(root,check_on_start=False)
        try:
            wait(root,lambda:not app.busy and "Owner" in app.profile_names)
            app.profile.set("Owner")
            app.choose_profile()
            try:
                wait(root,lambda:not app.busy and app.profile_selected)
            except AssertionError:
                print("Scaled profile diagnostics:",scale,app.status.get(),app.busy,
                      app.active_id,app.current_job,app.worker.thread.is_alive(),app.devices,flush=True)
                raise
            app.command("/chat Check scaled layout")
            wait(root,lambda:not app.busy)
            for geometry in ("920x560","1280x720"):
                root.geometry(geometry)
                check_layout(root,app)
                check_full_body(app)
                capture(root,f"layout-{geometry}-tk-{scale}")
                original_size=(app.portrait.divisor,app.portrait.image.height(),app.stage.winfo_height())
                app.keyboard_button.invoke()
                root.update()
                assert app.keyboard_visible and app.keyboard.window is not None
                assert (app.portrait.divisor,app.portrait.image.height(),app.stage.winfo_height())==original_size
                check_full_body(app)
                app.keyboard.hide()
                root.update()
                assert not app.keyboard_visible
                assert (app.portrait.divisor,app.portrait.image.height(),app.stage.winfo_height())==original_size
            print(f"Native layout passed at {scale}% Tk scaling.",flush=True)
        finally:
            app.keyboard.hide()
            app.worker.submit("close")
            app.worker.thread.join(timeout=10)
            assert not app.worker.thread.is_alive()
            root.destroy()
            assert not root.tk.call("after","info"),"Destroyed window left Tk callbacks queued"
            ui.Worker=original


def check_scaled_layouts():
    for scale in (125,150):
        subprocess.run([sys.executable,str(Path(__file__).resolve()),"--scaled-layout",str(scale)],
                       check=True,timeout=120)


def check_display_transitions(app,root):
    """Simulate OS monitor changes in the live window; not physical dock evidence."""
    from unittest.mock import patch
    # Profile selection intentionally opens the welcome page, not chat.
    app.command("/chat Check display transitions")
    wait(root,lambda:not app.busy and app.chat_frame.winfo_viewable())
    check_full_body(app)
    root.geometry("640x420")
    root.update()
    app.entry.delete(0,"end")
    app.entry.insert(0,"Unsent bilingual draft: hola pana")
    app.keyboard_button.invoke()
    root.update()
    keyboard=app.keyboard.window
    assert keyboard is not None and app.keyboard_visible
    original_profile=app.active_name
    original_chat=app.chat.get("1.0","end")
    original_display=app.last_display
    for geometry,display in (
        ("1280x720",((0,0,1920,1080),144)),
        ("640x420",((0,0,1280,720),96)),
    ):
        root.geometry(geometry)
        root.update()
        with patch.object(ui,"display_state",return_value=display),patch.object(app.keyboard,"reposition",wraps=app.keyboard.reposition) as reposition:
            if app.display_after is not None:
                root.after_cancel(app.display_after)
            app.check_display()
            reposition.assert_called_once_with(display[0])
        root.update()
        assert app.last_display==display
        assert app.keyboard.window is keyboard and app.keyboard_visible
        assert app.active_name==original_profile
        assert app.entry.get()=="Unsent bilingual draft: hola pana"
        assert app.chat.get("1.0","end")==original_chat
        check_full_body(app)
        check_layout(root,app)
    app.keyboard.hide()
    app.entry.delete(0,"end")
    app.last_display=original_display
    print("Simulated monitor transitions preserved keyboard, conversation and draft.",flush=True)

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
    for widget in (app.exercise_button,app.stop_exercise_button):
        assert widget.winfo_ismapped(), "Exercise control disappeared"
        assert widget.winfo_rootx()+widget.winfo_width() <= root.winfo_rootx()+root.winfo_width(), "Exercise control clipped"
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
    art = CharacterArt(app.root, review_exercises=True)
    assert set(art.available) == set(OUTFITS), "Shipped outfit sheet missing"
    assert art.gba_available, "New gym artwork failed integrity validation"
    assert art.arm_available, "Approved arm artwork failed integrity validation"
    assert art.frame("gym","idle",0,1).transparency_get(0,0), "Gym sprite background is opaque"
    large=art.frame("gym","idle",0,-2)
    assert (large.width(),large.height())==(224,352), "Pixel-art enlargement failed"
    def pixels(image):
        return image.tk.call(str(image), "data", "-format", "png")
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

def check_full_body(app):
    label = app.portrait_label
    assert label.winfo_viewable(), "Full-body avatar not visible"
    assert label.winfo_rooty() >= app.stage.winfo_rooty()
    assert label.winfo_rooty() + label.winfo_height() <= app.stage.winfo_rooty() + app.stage.winfo_height()
    assert app.portrait.image.height() <= label.winfo_height()

def check_idle_exercise_controls(root,app):
    assert not app.busy and app.profile_selected
    assert app.exercise_button.winfo_ismapped() and str(app.exercise_button.cget("state"))=="normal"
    before=app.chat.get("1.0","end")
    approved=APPROVED_ARM_CLIPS+APPROVED_EXERCISES
    seen=[]
    with patch.object(app.worker,"submit",wraps=app.worker.submit) as submit:
        for _ in approved:
            app.exercise_button.invoke()
            assert app.avatar.preview_active and not app.busy
            clip,phase=app.avatar.cycle.current()
            seen.append(clip)
            assert phase==0 and clip in approved
            assert app.portrait.image is app.avatar.art.frame("gym",clip,phase,app.portrait.divisor)
            assert app.exercise_button.cget("text")=="Next exercise"
        assert set(seen)==set(approved) and len(seen)==len(set(seen))
        capture(root,"idle-exercise-preview")
        app.stop_exercise_button.invoke()
        assert not app.avatar.cycle.active and app.avatar.timer is None
        assert app.exercise_button.cget("text")=="Exercise"
        with patch("mia_sprite.PREVIEW_CYCLES",2):
            app.exercise_button.invoke()
            clip,_=app.avatar.cycle.current()
            wait(root,lambda:not app.avatar.preview_active,seconds=5)
        assert app.avatar.last_completed_activity["clip"]==clip
        assert app.avatar.last_completed_activity["cycles"]==2
        assert app.avatar.timer is None
        app.exercise_button.invoke()
        app.set_busy(True)
        assert not app.avatar.preview_active and app.avatar.timer is None
        assert str(app.exercise_button.cget("state"))=="disabled"
        app.set_busy(False)
        submit.assert_not_called()
    assert app.chat.get("1.0","end")==before
    print("Idle Exercise/Next/Stop cycles all verified exercises, completes real loops, and yields to chat without inference.",flush=True)


def check_animation_quarantine(app):
    # First exercise the current runtime; then run the entire historical
    # quarantine and per-exercise fallback regression in explicit legacy mode.
    import mia_animation_084 as art084
    import mia_walk_1ef7 as approved_walk
    live = app.avatar.art
    assert live.reconciled_084_data == art084.ASSET.read_bytes()
    assert app.avatar.cycle.lengths["cycling"] == 12
    assert live.walk_1ef7_data == approved_walk.ASSET.read_bytes()
    for direction, clip in live.walk_1ef7_clips.items():
        assert app.avatar.cycle.lengths[direction] == len(clip["frames"])
        assert sum(clip["ms"]) == 1200
        for index, (source, phase) in enumerate(clip["frames"]):
            expected = (approved_walk.SOURCE, phase) if source == "addition" else (art084.SOURCE, art084.position(direction, phase))
            assert live.source_for_frame("gym", direction, index) == expected
            frame = live.frame("gym", direction, index, 1)
            assert (frame.width(), frame.height()) == (112, 176) and frame.transparency_get(0, 0)
    assert app.avatar.set_reconstructed_walk(False)
    for direction in DIRECTIONS:
        assert app.avatar.cycle.lengths[direction] == 10
    for clip, slots in art084.SLOTS.items():
        count = 4 if clip.startswith("talk") else len(slots)
        for index in range(count):
            assert live.source_for_frame("gym",clip,index)==(art084.SOURCE,art084.position(clip,index))
            for divisor in (1,-2,3,4):
                frame = live.frame("gym",clip,index,divisor)
                assert frame.width() == (112*max(1,-divisor)+max(1,divisor)-1)//max(1,divisor)
                assert frame.height() == (176*max(1,-divisor)+max(1,divisor)-1)//max(1,divisor)
                assert frame.transparency_get(0,0)
    assert app.avatar.set_reconstructed_walk(True)
    print("Approved walking and the legacy atlas rendered at native size. Legacy exercises, mouth groups and four scales passed.",flush=True)
    original = app.avatar.art
    with patch.dict("os.environ", {"MIA_USE_LEGACY_084":"1"}):
        app.avatar.art = CharacterArt(app.root)
        try:
            check_legacy_animation_quarantine(app)
        finally:
            app.avatar.art = original
    assert app.avatar.art.reconciled_084_data is not None

def check_legacy_animation_quarantine(app):
    end = app.menu.index("end")
    labels = {app.menu.entrycget(i, "label") for i in range(end + 1)
              if app.menu.type(i) in {"command", "cascade"}}
    assert "Preview gym animations" not in labels
    live = app.avatar.art
    assert live.exercise_data == EXERCISE_REVIEW_ASSET.read_bytes()
    assert live.gba_data == GBA_REGISTERED_ASSET.read_bytes()
    assert live.activities("gym") == DIRECTIONS + APPROVED_ARM_CLIPS + APPROVED_EXERCISES
    archive = CharacterArt(app.root, review_exercises=True)
    assert archive.exercise_data == EXERCISE_REVIEW_ASSET.read_bytes()
    assert archive.gba_runtime_available
    for clip in ACTIVITIES:
        frames = [archive.frame("gym", clip, index, -2) for index in range(CLIPS[clip])]
        pixels = {frame.tk.call(str(frame), "data", "-format", "png") for frame in frames}
        assert len(pixels) == CLIPS[clip], (clip, "Repeated archived motion frame")
        assert (frames[0].width(), frames[0].height()) == (224, 352)
        for index in range(CLIPS[clip]):
            expected = ("gym-exercises", EXERCISE_INDEX[clip, index]) if clip in APPROVED_EXERCISES else (
                "gym-gba", GBA_REGISTERED_INDEX["idle", 0])
            if clip in APPROVED_ARM_CLIPS:
                expected = ("gym-arm-approved", ARM_INDEX[clip, index])
            if clip == "cycling":
                expected = ("gym-cycling-anime", index)
            if clip == "squats":
                expected = ("gym-squats-anime", index)
            if clip == "curls":
                expected = ("gym-curls-anime", index)
            if clip == "lateral_raises":
                expected = ("gym-lateral-anime", index)
            if clip == "triceps":
                expected = ("gym-triceps-anime", index)
            assert live.source_for_frame("gym", clip, index) == expected
    print("All five approved gym exercises use their verified anime atlases. The new stationary-bike art occupies the cycling slot; the old road bike remains a fallback. Other review-only clips remain quarantined.", flush=True)
    # Compare the live front frames to the original independent cell crops.
    from mia_character import GBA_ASSET, GBA_INDEX, WIDTH, HEIGHT, COLUMNS
    import base64
    original = live.tk.PhotoImage(master=app.root, data=base64.b64encode(GBA_ASSET.read_bytes()))
    unique = set()
    for i in range(6):
        slot = GBA_INDEX["down", i]
        assert live.source_for_frame("gym", "down", i) == ("gym-original-front", slot)
        x, y = slot % COLUMNS * WIDTH, slot // COLUMNS * HEIGHT
        cell = live.tk.PhotoImage(master=app.root, width=WIDTH, height=HEIGHT)
        cell.tk.call(str(cell), "copy", str(original), "-from", x,y,x+WIDTH,y+HEIGHT, "-compositingrule", "set")
        for divisor in (1,-2,3,4):
            expected = live.tk.PhotoImage(master=app.root)
            expected.tk.call(str(expected), "copy", str(cell), "-zoom", max(1,-divisor),max(1,-divisor), "-subsample",max(1,divisor),max(1,divisor), "-compositingrule","overlay")
            actual = live.frame("gym", "down", i, divisor)
            assert (actual.width(), actual.height()) == (expected.width(), expected.height())
            assert actual.tk.call(str(actual),"data","-format","png") == expected.tk.call(str(expected),"data","-format","png")
        unique.add(cell.tk.call(str(cell),"data","-format","png"))
    assert len(unique) >= 2, "Historical front walk must contain motion"
    print(f"Historical six front slots contain {len(unique)} unique rendered poses.", flush=True)
    for direction in ("up","left","right"):
        for i in range(12):
            assert live.source_for_frame("gym",direction,i) == ("gym-gba",GBA_REGISTERED_INDEX[direction,i])
    print("Restored six original front-walk slots match at all four rendering scales; other directions preserved.",flush=True)

    from mia_character import SQUAT_ANIME_ASSET, CURL_ANIME_ASSET, LATERAL_ANIME_ASSET, TRICEPS_ANIME_ASSET, CYCLING_ANIME_ASSET
    assert live.cycling_anime_data == CYCLING_ANIME_ASSET.read_bytes()
    for i in range(8):
        assert archive.source_for_frame("gym", "cycling", i) == ("gym-exercises", EXERCISE_INDEX["cycling", i])
        for divisor in (1, -2, 3, 4):
            frame = live.frame("gym", "cycling", i, divisor)
            assert frame.width() == (WIDTH * max(1, -divisor) + max(1, divisor) - 1) // max(1, divisor)
            assert frame.height() == (HEIGHT * max(1, -divisor) + max(1, divisor) - 1) // max(1, divisor)
    with patch("mia_sprite.CYCLING_ANIME_SHA256", "invalid"):
        legacy_cycling = CharacterArt(app.root)
    assert legacy_cycling.cycling_anime_data is None
    for i in range(8):
        assert legacy_cycling.source_for_frame("gym", "cycling", i) == ("gym-exercises", EXERCISE_INDEX["cycling", i])
    with patch.dict("os.environ", {"MIA_USE_LEGACY_CYCLING": "1"}):
        forced_legacy = CharacterArt(app.root)
    assert forced_legacy.cycling_anime_data is None
    assert forced_legacy.source_for_frame("gym", "cycling", 0) == ("gym-exercises", EXERCISE_INDEX["cycling", 0])
    assert live.lateral_anime_data == LATERAL_ANIME_ASSET.read_bytes()
    with patch("mia_sprite.LATERAL_ANIME_SHA256", "invalid"):
        legacy = CharacterArt(app.root)
    assert legacy.lateral_anime_data is None
    for i in range(8):
        assert legacy.source_for_frame("gym", "lateral_raises", i) == ("gym-arm-approved", ARM_INDEX["lateral_raises", i])
    assert live.triceps_anime_data == TRICEPS_ANIME_ASSET.read_bytes()
    with patch("mia_sprite.TRICEPS_ANIME_SHA256", "invalid"):
        legacy = CharacterArt(app.root)
    assert legacy.triceps_anime_data is None
    for i in range(8):
        assert legacy.source_for_frame("gym", "triceps", i) == ("gym-arm-approved", ARM_INDEX["triceps", i])
    assert live.curl_anime_data == CURL_ANIME_ASSET.read_bytes()
    with patch("mia_sprite.CURL_ANIME_SHA256", "invalid"):
        legacy_curls = CharacterArt(app.root)
    assert legacy_curls.curl_anime_data is None
    for i in range(8):
        assert legacy_curls.source_for_frame("gym", "curls", i) == ("gym-arm-approved", ARM_INDEX["curls", i])
    assert live.squat_anime_data == SQUAT_ANIME_ASSET.read_bytes()
    for i in range(8):
        assert archive.source_for_frame("gym", "squats", i) == ("gym-exercises", EXERCISE_INDEX["squats", i])
    with patch("mia_sprite.SQUAT_ANIME_SHA256", "invalid"):
        legacy_squats = CharacterArt(app.root)
    assert legacy_squats.squat_anime_data is None
    for i in range(8):
        assert legacy_squats.source_for_frame("gym", "squats", i) == ("gym-exercises", EXERCISE_INDEX["squats", i])
    with patch("mia_sprite.EXERCISE_REVIEW_SHA256", "invalid"):
        missing_exercises = CharacterArt(app.root)
    assert missing_exercises.activities("gym") == DIRECTIONS + APPROVED_ARM_CLIPS
    for clip in APPROVED_EXERCISES:
        assert missing_exercises.source_for_frame("gym", clip, 0) == ("gym-gba", GBA_REGISTERED_INDEX["idle", 0])

    with patch("mia_sprite.GBA_REGISTERED_SHA256", "invalid"):
        fallback = CharacterArt(app.root)
    assert fallback.gba_available and not fallback.gba_runtime_available
    assert fallback.activities("gym") == ("idle",)
    for clip in ("idle", "talk0", "talk1", "talk2", "talk3"):
        for index in range(CLIPS[clip]):
            assert fallback.source_for_frame("gym", clip, index) == ("gym-gba", GBA_INDEX[clip, 0])




def speech_overlap_trial(folder, *, enabled=True, case="success", timed=False, coordinated=False):
    battery_trial=case=="battery_tail_rejected"
    """Exercise the normal Worker, streamed Ollama adapter and WAV/viseme path."""
    prefix = ("The trail starts near the library and follows the shaded path "
              "along the river until the first crossing.")
    tail = "Keep to the marked path and bring water."
    full = prefix + " " + tail
    release_stream = threading.Event()
    preparation_started = threading.Event()
    tail_started = threading.Event()
    prepared, played, seen = [], [], []

    class LocalStream:
        def __init__(self):
            self.lines = iter((prefix + " ", tail, None))

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def readline(self, _):
            value = next(self.lines)
            if value == tail:
                if timed:
                    time.sleep(.12)
                elif enabled and case != "low_ram":
                    assert release_stream.wait(8), "The stream never received the final text"
                if case == "interrupted":
                    return b""
            return json.dumps({"message":{"content":value or ""}, "done":value is None}).encode() + b"\n"

    def waveform(level):
        import io
        import struct
        import wave
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            wav.writeframes(struct.pack("<h", level) * 480)
        return buffer.getvalue()

    waves = {prefix:waveform(800), tail:waveform(4000), full:waveform(600), "diagnostic":waveform(900)}
    for_audio = {audio:text for text,audio in waves.items()}

    def render(text, engine, language, *, warm_only=False, **_):
        assert (engine, language) == ("Dora", "en")
        prepared.append(text)
        if text == prefix:
            preparation_started.set()
        elif text == tail and warm_only:
            tail_started.set()
        if timed:
            time.sleep(.08)
        if warm_only and ((case == "prefix_failure" and text == prefix) or
                          (case == "tail_failure" and text == tail)):
            return SimpleNamespace(returncode=3, stdout=b"")
        return SimpleNamespace(returncode=0, stdout=waves.get(text, waves["diagnostic"]))

    def play(audio, stop):
        text = for_audio[audio]
        played.append(text)
        if text == prefix:
            if not battery_trial:
                assert tail_started.wait(5), "The continuation did not prepare during first playback"
            if case == "play_failure":
                raise OSError("Synthetic playback failure")
        if timed:
            time.sleep(.0008 * len(text))
        return not stop.is_set()

    def factory():
        nonlocal session
        model = LocalModel(DEFAULT_MODEL,stream=True)
        model._connect = lambda *_: LocalStream()
        session = DesktopSession(folder / "fixture.sqlite3",model,Speech())
        session.configure("en",True,None)
        session.voice_renderer.is_warm = lambda _: True
        session.voice_renderer.render = render
        if battery_trial:
            session.host={"device":"ASUS ROG Xbox Ally (2025, Z2 A)"}
            model.runner_options.update(num_gpu=16,num_thread=4)
        return session

    runtime=None
    if battery_trial or coordinated:
        from mia_runtime import LocalRuntime
        runtime=LocalRuntime()
        runtime.prepare=lambda _: "ready"
        runtime.warm_owned_async=lambda *a,**k: False
        report={"runtime_verified_owned":True,"resident_models_count":1,"backend":"vulkan",
                "radeon_vulkan_discovered":True,"runner_threads":4,
                "admission_identity":("process","runner",1,"model","digest"),
                "allocation":{"placement":"hybrid","gpu_bytes":1000}}
        probes=iter((report,report,{}))
        runtime.battery_speech_evidence=lambda *a,**k:next(probes,{})
    session = None
    with patch.dict(os.environ,{"MIA_STREAM_SPEECH":"1" if enabled else "0"}), \
            patch("mia_neural_voice.ready",return_value=True), \
            patch("mia_neural_voice.linux_player",return_value="synthetic-player"), \
            patch("mia_neural_voice.play_audio",side_effect=play), \
            patch("mia_desktop_session.host_identity", return_value={"device": "Synthetic speech fixture"}), \
            patch("mia_desktop_session.device_status",return_value={
                "external_power":not battery_trial,"battery_percent":80,
                "available_ram_bytes":(2 if case == "low_ram" else 8)*1024**3}):
        worker = ui.Worker(factory,runtime=runtime,coordinated_default=coordinated)
        try:
            while True:
                try:
                    event=worker.events.get(timeout=10)
                except queue.Empty:
                    # Capture the synthetic worker before teardown loses its stack.
                    import traceback
                    frame = sys._current_frames().get(worker.thread.ident)
                    print("Worker readiness timeout", case, "coordinated", coordinated,
                          "alive", worker.thread.is_alive(), flush=True)
                    if frame is not None:
                        traceback.print_stack(frame)
                    raise
                assert event[0] not in ("error","fatal"),event
                if event[0]=="ready":
                    break
            if battery_trial:
                worker.submit("performance_battery_voice")
                while True:
                    event=worker.events.get(timeout=10)
                    assert event[0] not in ("error","fatal"),event
                    if event[0]=="idle":
                        break
            worker.submit("respond","Explain a hiking route along a river.")
            if enabled and not timed and case != "low_ram":
                assert preparation_started.wait(5), "Speech did not prepare during inference"
                assert not played
                if case == "cancelled":
                    worker.speech_stop.set()
                release_stream.set()
            while True:
                event = worker.events.get(timeout=10)
                seen.append(event)
                assert event[0] not in ("error", "fatal"), event
                if event[0] == "idle":
                    break
            timings = dict(session.voice_timings)
        finally:
            release_stream.set()
            worker.submit("close")
            worker.thread.join(timeout=10)
            assert not worker.thread.is_alive()

    replies = [value["text"] for kind,value in seen if kind == "reply"]
    assert len(replies) == 1
    kinds = [kind for kind,_ in seen]
    if case == "interrupted":
        detail = next(value for kind, value in seen if kind == "reply")
        assert detail["inference_failure"] == "invalid_response" and not detail["replayable"]
        assert "unreadable" in replies[0] and prefix not in replies[0], replies
        assert prepared == [prefix] and not played, (prepared, played)
    else:
        assert replies == [full], replies
        if case == "cancelled":
            assert prepared == [prefix] and not played and "speech_stopped" in kinds
        elif not enabled or case in ("prefix_failure", "low_ram"):
            assert played == [full]
            assert prepared == ([prefix, full] if case == "prefix_failure" else [full]), prepared
        elif coordinated and case=="tail_failure":
            assert played == [full] and prepared == [prefix,tail,full], (played,prepared)
        elif case == "play_failure":
            assert played == [prefix] and "speech_failed" in kinds
        else:
            assert played == [prefix, tail], played
            assert prepared == ([prefix, tail, tail] if case == "tail_failure" else [prefix, tail]), prepared
            if battery_trial:
                assert not tail_started.is_set(), "Rejected tail must be synthesized sequentially"
            assert [value["wave_visemes"] for kind,value in seen if kind == "viseme"] == [[(0, 5)],[(0, 1)]]
    if coordinated:
        assert "reply_partial" not in kinds, kinds
    else:
        assert kinds.index("reply_partial") < kinds.index("reply")
    if played:
        assert kinds.index("reply") < kinds.index("playback_ready") < kinds.index("viseme")
        assert timings["first_audio_ready_ms"] <= timings["first_playback_ready_ms"] <= timings["total_response_ms"]
    else:
        assert "first_audio_ready_ms" not in timings and "viseme" not in kinds
    return timings


def check_progressive_speech_worker():
    for case in ("success", "cancelled", "interrupted", "prefix_failure", "tail_failure", "play_failure", "low_ram", "battery_tail_rejected"):
        with tempfile.TemporaryDirectory(prefix="mia-stream-") as folder:
            speech_overlap_trial(Path(folder),case=case)
    for case in ("success","cancelled","interrupted","prefix_failure","tail_failure","play_failure","low_ram"):
        with tempfile.TemporaryDirectory(prefix="mia-coordinated-") as folder:
            speech_overlap_trial(Path(folder),case=case,coordinated=True)
    print("Desktop worker speech overlap and coordinated single-wait, committed text, cancellation, ordering and fallback passed.",flush=True)


def benchmark_speech_overlap():
    from statistics import median
    metrics = ("first_text_queued_ms", "first_audio_ready_ms", "first_playback_ready_ms", "total_response_ms")
    results = {"sequential":[], "concurrent":[]}
    for _ in range(5):
        for enabled in (False, True):
            with tempfile.TemporaryDirectory(prefix="mia-speech-benchmark-") as folder:
                timings = speech_overlap_trial(Path(folder),enabled=enabled,timed=True)
                results[timings["audio_pipeline"]].append(timings)
    assert len(results["sequential"]) == len(results["concurrent"]) == 5
    print(json.dumps({"note":"Synthetic streamed text, WAV preparation and playback delays. First text is worker-queued, before Tk rendering.",
        "trials_per_mode":5,
        "median_ms":{mode:{key:round(median(row[key] for row in rows),3) for key in metrics}
                     for mode,rows in results.items()}},indent=2))

def check_progressive_reply(root, app):
    initial=app.chat.get("1.0","end")
    app.worker.events.put(("reply_partial",("Temporarily displayed",time.perf_counter())))
    wait(root,lambda:"Temporarily displayed" in app.chat.get("1.0","end"))
    assert app.last_visible_text_seconds is not None
    app.worker.events.put(("reply_partial",("Completed text",time.perf_counter())))
    app.worker.events.put(("reply",{"text":"Completed text.","language":"en"}))
    wait(root,lambda:"Completed text." in app.chat.get("1.0","end"))
    content=app.chat.get("1.0","end")
    assert content.count("Completed text.")==1 and "Temporarily displayed" not in content
    app.replace_stream_reply("unfinished response")
    app.drop_stream_reply()
    assert app.chat.get("1.0","end")==content
    app.clear_chat()
    assert initial=="\n"
    print("Progressive text updated one native chat reply and discarded abandoned text.",flush=True)

def check_runtime_baseline_menu():
    """Native Tk menu -> real worker -> real probe, with synthetic read-only I/O."""
    from mia_runtime import LocalRuntime
    from mia_runtime_probe import PINNED_TAG, PINNED_DIGEST, RuntimeBaselineProbe
    with tempfile.TemporaryDirectory(prefix="mia-baseline-ui-") as folder:
        runtime=LocalRuntime()
        runtime.prepare=Mock(return_value="ready")
        runtime.warm_owned_async=Mock(return_value=False)
        probe=RuntimeBaselineProbe()
        release=threading.Event()
        entered=threading.Event()
        speaking=threading.Event()
        blocked={"value":False}
        calls=[]
        model=LocalModel(DEFAULT_MODEL)
        model.answer=Mock(return_value="Synthetic baseline follow-up")
        options=dict(model.runner_options)
        row={"name":PINNED_TAG,"digest":PINNED_DIGEST,"size":4000,"size_vram":2000,
             "context_length":8192,"expires_at":"2026-12-07T23:00:00Z",
             "private_path":"private-fixture-not-for-output"}
        def read(endpoint, **kwargs):
            calls.append(endpoint)
            assert kwargs=={"timeout":.5}
            if blocked["value"] and endpoint=="version":
                entered.set()
                assert release.wait(12)
            return {"version":"0.12.11"} if endpoint=="version" else {"models":[row]}
        def factory():
            session=DesktopSession(Path(folder)/"test.sqlite3",model,Speech())
            def say(reply,on_ready=None):
                if on_ready:
                    on_ready()
                speaking.set()
                return session.speech_stop.wait(8)
            session.say=say
            return session
        original=ui.Worker
        ui.Worker=lambda:original(factory,runtime)
        root=tk.Tk()
        app=None
        try:
            with patch.object(runtime,"runtime_json",side_effect=read), \
                    patch.object(ui,"RuntimeBaselineProbe",return_value=probe), \
                    patch("mia_awareness.device_status",return_value={"available_ram_bytes":8*1024**3,
                          "ram_bytes":16*1024**3,"external_power":True,"private_path":"private-fixture-not-for-output"}):
                app=ui.App(root,check_on_start=False)
                wait(root,lambda:not app.busy and "Owner" in app.profile_names,seconds=30)
                app.profile.set("Owner")
                app.choose_profile()
                wait(root,lambda:not app.busy and "5: Synthetic microphone" in app.devices,seconds=30)
                menu=app.menu.nametowidget(app.menu.entrycget("Inference performance","menu"))
                label="Read-only runtime baseline"
                def invoke():
                    menu.invoke(label)
                    wait(root,lambda:not app.busy,seconds=15)
                    return app.chat.get("1.0","end")
                out=invoke()
                assert '"status": "observed"' in out and '"backend_observation": "unknown"' in out
                assert "private-fixture-not-for-output" not in out
                assert calls==["version","ps","tags","ps"]
                model.answer.assert_not_called()
                blocked["value"]=True
                out=invoke()
                assert entered.is_set() and '"status": "timeout"' in out
                count=len(calls)
                out=invoke()
                assert '"status": "busy"' in out and len(calls)==count
                release.set()
                assert probe._gate.acquire(timeout=10)
                probe._gate.release()
                root.update()
                assert app.chat.get("1.0","end")==out, "Late probe altered visible output"
                blocked["value"]=False
                out=invoke()
                assert out.count('"status": "observed"')==2
                model.answer.assert_not_called()
                assert model.runner_options==options
                runtime.prepare.assert_called_once()
                # Exercise the opt-in 1C prompt mode through the native menu.
                menu.invoke("Scoped context (experimental)")
                wait(root,lambda:not app.busy)
                assert model.scoped_prompt and model.compact_prompt and model.native_chat and not model.lean_prompt
                assert model.runner_options==options
                model.answer.assert_not_called()
                menu.invoke("Restore startup instructions")
                wait(root,lambda:not app.busy)
                assert not model.scoped_prompt and model.compact_prompt and model.native_chat and not model.lean_prompt
                assert model.runner_options==options
                menu.invoke("Scoped context (experimental)")
                wait(root,lambda:not app.busy)
                assert model.scoped_prompt
                print("Scoped context native menu, restore, and unchanged inference settings passed.",flush=True)
                # Actual typed and reviewed speech path after diagnostics and mode switch.
                app.command("/chat Explain a river")
                wait(root,lambda:not app.busy)
                assert "Synthetic baseline follow-up" in app.chat.get("1.0","end")
                app.listen()
                wait(root,lambda:app.recording and app.mic_button.cget("text")=="Done")
                app.mic_button.invoke()
                wait(root,lambda:app.pending and not app.busy)
                assert app.entry.get()=="Hola"
                app.send()
                wait(root,lambda:speaking.is_set() and app.busy
                     and app.replay_button.cget("text")=="Stop talking")
                app.replay_button.invoke()
                wait(root,lambda:not app.busy)
                assert app.worker.speech_stop.is_set()
                assert model.runner_options==options
                print("Runtime baseline native menu/worker: success, timeout, busy, no late report, privacy, typed/reviewed voice and cancel passed.",flush=True)
        finally:
            release.set()
            if app is not None:
                app.worker.speech_stop.set()
                app.worker.submit("close")
                app.worker.thread.join(timeout=10)
                assert not app.worker.thread.is_alive()
            root.destroy()
            ui.Worker=original

def main():
    check_managed_runtime_import()
    subprocess.run([sys.executable, str(ROOT/'evaluate_desktop.py'), '--runtime-baseline'], check=True, timeout=120)
    check_progressive_speech_worker()
    benchmark_speech_overlap()
    with tempfile.TemporaryDirectory() as folder:
        original=ui.Worker
        answer_gate = threading.Event()
        answer_gate.set()

        class TimedModel(Model):
            def answer(self, message, context):
                if not answer_gate.wait(10):
                    raise RuntimeError("Native walk test did not release the response")
                return super().answer(message, context)

        speech_started=threading.Event()
        speech_release=threading.Event()
        speech_mode={"pcm":False,"hold_prepare":False}
        preparation_started=threading.Event()
        preparation_release=threading.Event()
        def make_session():
            session=DesktopSession(Path(folder)/"test.sqlite3",TimedModel(),Speech())
            def say(reply,on_ready=None):
                if reply.get("audition"):
                    speech_mode["preview"] = (reply["audition_voice"],reply["language"])
                    speech_mode["preview_text"] = reply["text"]
                    speech_mode["regional"] = reply.get("regional_audition",False)
                if speech_mode["hold_prepare"]:
                    preparation_started.set()
                    deadline=time.monotonic()+8
                    while not preparation_release.wait(.02):
                        if session.speech_stop.is_set():
                            return True
                        if time.monotonic()>=deadline:
                            raise RuntimeError("Test preparation release timed out")
                if session.speech_stop.is_set():
                    return True
                if on_ready is not None:
                    on_ready()
                if speech_mode["pcm"]:
                    session.viseme_sink({"wave_visemes":[(0,0),(70,1),(3000,0)]})
                else:
                    session.viseme_sink({"id":7,"position_ms":0,"duration_ms":5000})
                speech_started.set()
                deadline=time.monotonic()+8
                while not speech_release.wait(.02):
                    if session.speech_stop.is_set():
                        return True
                    if time.monotonic()>=deadline:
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
            check_animation_quarantine(app)
            check_progressive_reply(root,app)
            app.toggle_settings()
            root.update()
            assert app.options.winfo_ismapped()
            app.toggle_settings()
            check_layout(root,app)
            root.geometry("640x420")
            root.update()
            assert app.composer.winfo_width()>500
            check_layout(root,app)
            assert app.send_button.cget("text")=="Send"
            app.entry.insert(0,"/chat Explain learning")
            answer_gate.clear()
            try:
                app.send_button.invoke()
                assert app.busy
                wait(root, lambda: app.avatar.cycle.active)
                direction=app.avatar.cycle.direction
                app.avatar.cycle.advance()
                assert app.avatar.cycle.direction==direction
            finally:
                answer_gate.set()
            wait(root,lambda:not app.busy)
            assert not app.avatar.cycle.active and app.avatar.cycle.current()==("down",0)
            assert "Synthetic desktop response" in app.chat.get("1.0","end")
            assert app.chat.winfo_viewable() and not app.home.winfo_viewable()
            check_layout(root,app)
            capture(root,"03-conversation")
            check_idle_exercise_controls(root,app)
            original_choice = app.avatar.cycle.choose
            compact_geometry = root.geometry()
            root.geometry("1280x720")
            check_layout(root, app)
            capture(root, "registered-idle-1280x720")
            for activity in app.avatar.art.activities("gym"):
                app.avatar.cycle.choose = lambda _, selected=activity: selected
                app.entry.insert(0,"/chat Verify the activity frames")
                answer_gate.clear()
                try:
                    app.send()
                    wait(root, lambda: app.avatar.cycle.active)
                    clip, first = app.avatar.cycle.current()
                    length = app.avatar.cycle.lengths[activity]
                    assert clip == activity and first in (0, length // 2)
                    seen = []

                    def observed_full_loop():
                        clip, phase = app.avatar.cycle.current()
                        assert app.busy and clip == activity
                        assert app.avatar.image is app.avatar.art.frame("gym", clip, phase, app.avatar.divisor)
                        assert app.portrait.image is app.avatar.art.frame("gym", clip, phase, app.portrait.divisor)
                        if not seen or seen[-1] != phase:
                            seen.append(phase)
                        return len(seen) == length + 1

                    # Inspect both views at the phase just captured. wait()
                    # runs Tk events before testing and could lose this pose.
                    observed_full_loop()
                    wait(root, observed_full_loop, seconds=4)
                    expected = [(first + offset) % length for offset in range(length + 1)]
                    assert seen == expected, (activity, seen, expected, app.avatar.timing_summary())
                    capture(root,"activity-"+activity)
                    print(f"Native timer played and wrapped {length} frames for {activity} in both views.", flush=True)
                finally:
                    answer_gate.set()
                wait(root,lambda:not app.busy)
                assert app.avatar.cycle.current()==("down",0)
                assert app.avatar.last_completed_activity["clip"] == activity
                assert app.avatar.last_completed_activity["cycles"] >= 1
            root.geometry(compact_geometry)
            check_layout(root, app)
            # Every rejected exercise must stay out of the live renderer.
            # All raw legacy cells still undergo check_character_art above.
            for rejected in sorted(QUARANTINED_ACTIVITIES):
                app.avatar.cycle.choose = lambda _, selected=rejected: selected
                app.entry.insert(0,"/chat Check quarantined animation")
                app.send()
                assert app.avatar.cycle.current()[0] in app.avatar.art.activities("gym")
                assert app.avatar.cycle.current()[0] not in QUARANTINED_ACTIVITIES
                wait(root,lambda:not app.busy)
            app.avatar.cycle.choose = original_choice
            app.performance_action("performance_selective_repair")
            wait(root,lambda:not app.busy)
            assert "Selective transcription repair enabled" in app.chat.get("1.0","end")
            app.entry.insert(0,"Unsent draft: mañana")
            app.listen()
            wait(root,lambda:app.recording and app.mic_button.cget("text")=="Done")
            assert app.busy
            assert str(app.entry.cget("state"))=="normal"
            app.entry.insert("end"," — todavía")
            app.keyboard_button.invoke()
            root.update()
            assert app.keyboard.window is not None
            app.keyboard.navigate("space")
            app.keyboard.navigate("backspace")
            assert app.entry.get()=="Unsent draft: mañana — todavía"
            app.send()  # busy: cannot submit this draft
            app.mic_button.invoke()
            wait(root,lambda:app.pending and not app.busy)
            assert app.entry.get()=="Hola"
            assert app.keyboard.window is None, "Gesture surface survived ASR buffer retarget"
            assert app.entry_value.get()=="Unsent draft: mañana — todavía"
            assert app.mic_button.cget("text")=="Mic"
            root.update()
            original_size=(root.winfo_width(),root.winfo_height())
            original_stage=(app.stage.winfo_width(),app.stage.winfo_height())
            original_scale=app.portrait.divisor
            original_avatar_height=app.portrait.image.height() if app.portrait.image else None
            app.keyboard_button.invoke()
            root.update()
            assert app.keyboard.window is not None and app.keyboard_visible
            assert (root.winfo_width(),root.winfo_height())==original_size
            assert (app.stage.winfo_width(),app.stage.winfo_height())==original_stage
            assert app.portrait.divisor==original_scale
            if original_avatar_height is not None:
                assert app.portrait.image.height()==original_avatar_height
            capture(root,"14-keyboard-avatar-preserved")
            # Moving the floating keyboard must not move or resize MIA.
            from types import SimpleNamespace
            win=app.keyboard.window
            app.keyboard.move_start(SimpleNamespace(x_root=win.winfo_rootx(),y_root=win.winfo_rooty()))
            app.keyboard.move_window(SimpleNamespace(x_root=win.winfo_rootx()+20,y_root=win.winfo_rooty()+10))
            root.update()
            assert (root.winfo_width(),root.winfo_height())==original_size
            assert app.portrait.divisor==original_scale
            if original_avatar_height is not None:
                assert app.portrait.image.height()==original_avatar_height
            # Repositioning via touch must leave the input field editable.
            app.entry.icursor("end")
            app.keyboard.put("ñ")
            assert app.entry.get()=="Holañ"
            app.keyboard.backspace()
            assert app.entry.get()=="Hola"
            # Use actual Tk key positions to simulate a finger gesture, then
            # controller navigation in the same open keyboard without mode switches.
            from types import SimpleNamespace
            keyboard=app.keyboard
            keys={char:key for key,char in keyboard.key_chars.items()}
            app.entry.delete(0,"end")
            root.update()
            def pointer(char):
                key=keys[char]
                return SimpleNamespace(widget=key,x_root=key.winfo_rootx()+key.winfo_width()//2,
                                       y_root=key.winfo_rooty()+key.winfo_height()//2)
            keyboard.pointer_down(pointer("h"))
            for char in "elo":
                keyboard.pointer_move(pointer(char))
            keyboard.pointer_up(pointer("o"))
            assert app.entry.get()=="hello ", app.entry.get()
            # Exercise actual Tk binding dispatch, not just direct handler calls.
            app.entry.delete(0,"end")
            start=pointer("h")
            keys["h"].event_generate("<ButtonPress-1>",rootx=start.x_root,rooty=start.y_root)
            for char in "elo":
                point=pointer(char)
                win.event_generate("<Motion>",rootx=point.x_root,rooty=point.y_root)
            win.event_generate("<ButtonRelease-1>",rootx=point.x_root,rooty=point.y_root)
            assert app.entry.get()=="hello ", app.entry.get()
            assert not keyboard.dragging and keyboard.owned_pointer_grab is None
            # B and X must act on the composer rather than the selected key.
            keyboard.navigate("space")
            assert app.entry.get()=="hello  "
            keyboard.navigate("backspace")
            assert app.entry.get()=="hello "
            keyboard.select_key(keys["h"])
            keyboard.navigate("select")
            assert app.entry.get()=="hello h"
            keyboard.navigate("backspace")
            assert app.entry.get()=="hello "
            # Clipboard from another application: exact command is inserted,
            # not executed. Cursor bumpers edit text, not highlighted keys.
            app.entry.delete(0,"end")
            root.clipboard_clear()
            root.clipboard_append("/location Test City, Test Region")
            keyboard.toggle_clipboard()
            assert "Clipboard: /location Test City" in keyboard.clipboard_preview.cget("text")
            keyboard.paste()
            assert app.entry.get()=="/location Test City, Test Region"
            assert not app.worker.jobs.qsize()
            cursor=app.entry.index("insert")
            selected=keyboard.selection
            keyboard.navigate("cursor_left")
            assert app.entry.index("insert")==cursor-1
            keyboard.navigate("cursor_right")
            assert app.entry.index("insert")==cursor
            assert keyboard.selection==selected
            keyboard.select_all()
            assert keyboard.copy()
            keyboard.cut()
            assert app.entry.get()==""
            keyboard.paste()
            assert app.entry.get()=="/location Test City, Test Region"
            app.entry.delete(0,"end")
            for char in "hel":
                keyboard.put(char)
            assert "hello" in keyboard.options
            keyboard.choose_word(keyboard.options.index("hello"))
            assert app.entry.get()=="hello "
            app.entry.delete(0,"end")
            app.entry.insert(0,"Hola")
            app.keyboard.hide()
            assert app.keyboard.clipboard_timer is None
            assert app.keyboard.controller_timer is None
            assert not app.keyboard_visible
            assert app.portrait.divisor==original_scale
            check_layout(root,app)
            assert "Transcription" in app.elapsed_label.get() and app.elapsed_phase is None
            capture(root,"04-voice-review")
            assert app.spoken.get(), "Owner auto speak should default on"
            app.send()
            wait(root,lambda:speech_started.is_set() and app.portrait.active)
            speech_release.set()
            wait(root,lambda:not app.busy)
            speech_started.clear()
            speech_release.clear()
            assert "¡Hola! Soy Mia" in app.chat.get("1.0","end")
            assert app.entry.get()=="Unsent draft: mañana — todavía"
            assert not app.pending and app.transcript_value.get()==""
            # Discard must not erase an existing draft; no confirmation submitted.
            app.listen()
            wait(root,lambda:app.recording and app.mic_button.cget("text")=="Done")
            app.mic_button.invoke()
            wait(root,lambda:app.pending and not app.busy)
            app.discard()
            wait(root,lambda:not app.busy)
            assert app.entry.get()=="Unsent draft: mañana — todavía"
            assert not app.pending and app.transcript_value.get()==""
            assert not app.begin_transcript_review("stale review")
            spoken="Porque una botella pierde 25 mililitros durante la prueba."
            question="¿Por qué una botella pierde 25 mililitros durante la prueba?"
            app.current_job="listen"
            app.set_busy(True)
            assert app.begin_transcript_review(spoken,question)
            assert app.entry.get()==spoken
            app.question_button.invoke()
            assert app.entry.get()==question and app.pending and not app.worker.jobs.qsize()
            assert app.entry_value.get()=="Unsent draft: mañana — todavía"
            app.restore_draft()
            app.set_busy(False)
            assert app.entry.get()=="Unsent draft: mañana — todavía"
            app.entry.delete(0,"end")
            assert {"Transcription", "Reply"} == set(app.elapsed_times)
            assert "Reply" in app.elapsed_label.get() and app.elapsed_phase is None
            app.spoken.set(True)
            app.save_settings()
            wait(root,lambda:not app.busy)
            app.entry.insert(0,"/chat Explain memory")
            # Slash commands do not speak; use a normal neural conversation turn.
            app.entry.delete(0,"end")
            app.entry.insert(0,"Tell me something interesting about astronomy.")
            speech_mode["hold_prepare"]=True
            before=app.chat.get("1.0","end").count("Synthetic desktop response")
            app.send()
            wait(root,lambda:preparation_started.is_set() and app.status.get()=="MIA is preparing her reply...")
            assert app.chat.get("1.0","end").count("Synthetic desktop response")==before
            assert not app.portrait.active and app.busy
            assert app.replay_button.cget("text")=="Stop talking"
            assert str(app.replay_button.cget("state"))=="normal"
            speech_mode["hold_prepare"]=False
            preparation_release.set()
            wait(root,lambda:speech_started.is_set() and app.status.get()=="MIA is speaking...")
            assert app.chat.get("1.0","end").count("Synthetic desktop response")==before+1
            assert app.last_visible_text_seconds is not None and app.last_visible_text_seconds > 0
            assert app.busy
            assert app.portrait.available and app.portrait.active, "Speaking portrait unavailable"
            assert app.portrait.index==3, "Viseme cue not reflected in portrait"
            assert not app.avatar.cycle.active
            check_layout(root,app)
            check_full_body(app)
            capture(root,"05-speaking-locked")
            # K01-A deliberate UX change: local draft is editable, submissions
            # and other worker jobs stay locked. Historical old gate preserved
            # in previous commits; no queued or duplicate request is allowed.
            assert str(app.entry.cget("state"))=="normal"
            app.keyboard_button.invoke()
            root.update()
            key=next(k for k,c in app.keyboard.key_chars.items() if c=="ñ")
            x=key.winfo_rootx()+key.winfo_width()//2;y=key.winfo_rooty()+key.winfo_height()//2
            key.event_generate("<ButtonPress-1>",rootx=x,rooty=y)
            key.event_generate("<ButtonRelease-1>",rootx=x,rooty=y)
            root.update()
            assert app.entry.get()=="ñ",app.entry.get()
            app.keyboard.hide()
            app.entry.focus_force()
            root.update()
            app.entry.event_generate("<KeyPress-a>")
            app.entry.event_generate("<KeyRelease-a>")
            root.update()
            assert app.entry.get()=="ña",app.entry.get()
            app.entry.insert("end"," — Draft during playback: español")
            assert str(app.send_button.cget("state"))=="disabled"
            assert str(app.mic_button.cget("state"))=="disabled"
            assert not hasattr(app,"top_voice")
            assert str(app.update_button.cget("state"))=="disabled"
            app.send()
            app.listen()
            app.command("/newchat")
            assert app.worker.jobs.empty()
            speech_release.set()
            wait(root,lambda:not app.busy)
            assert str(app.entry.cget("state"))=="normal"
            assert app.entry.get()=="ña — Draft during playback: español"
            app.entry.delete(0,"end")
            assert not app.portrait.active
            assert str(app.replay_button.cget("state"))=="normal"
            previous_chat=app.chat.get("1.0","end")
            speech_started.clear()
            speech_release.clear()
            speech_mode["pcm"]=True
            root.geometry("1280x720")
            assert app.speech_rate.get()=="1×"
            app.speech_rate_box.set("1.5×")
            app.speech_rate_box.event_generate("<<ComboboxSelected>>")
            wait(root,lambda:not app.busy)
            assert app.speech_rate.get()=="1.5×"
            app.replay_voice()
            wait(root,lambda:speech_started.is_set() and app.portrait.active and app.portrait.index==2)
            assert app.busy and str(app.replay_button.cget("state"))=="normal"
            assert app.replay_button.cget("text")=="Stop talking"
            assert str(app.entry.cget("state"))=="normal"  # Drafting is allowed; submission stays locked.
            assert str(app.send_button.cget("state"))=="disabled"
            app.entry.insert(0,"unsent replay draft")
            check_full_body(app)
            capture(root,"13-full-body-replay-1280x720")
            assert app.portrait.image.height() >= 176, "Wide view lost full-size avatar"
            app.replay_voice()
            app.send()
            assert app.worker.jobs.empty()
            # Exercise the real UI button, not a synthetic completion signal.
            app.replay_button.invoke()
            assert app.worker.speech_stop.is_set()
            assert not app.portrait.active
            wait(root,lambda:not app.busy)
            assert not speech_release.is_set(), "Interrupted playback needed manual release"
            assert app.entry.get()=="unsent replay draft"
            app.entry.delete(0,"end")
            assert str(app.entry.cget("state"))=="normal"
            assert app.replay_button.cget("text")=="Speak aloud"
            assert str(app.replay_button.cget("state"))=="normal"
            assert app.chat.get("1.0","end")==previous_chat, "Replay duplicated or altered the chat"
            assert not app.portrait.active
            speech_started.clear()
            speech_release.clear()
            saved_voice=app.voice_choice.get()
            app.voice_previews.invoke("Claude · Español (México)")
            wait(root,lambda:speech_started.is_set() and app.portrait.active and app.portrait.index==2)
            assert app.status.get()=="Playing Claude preview..."
            check_full_body(app)
            speech_release.set()
            wait(root,lambda:not app.busy)
            assert speech_mode["preview"]==("Claude","es"), "Audition used a different voice or language"
            assert app.voice_choice.get()==saved_voice, "Audition modified the voice preference"
            assert app.chat.get("1.0","end")==previous_chat, "Audition modified the chat"
            speech_started.clear()
            speech_release.clear()
            app.voice_previews.invoke("Claude · English greeting")
            wait(root, lambda: speech_started.is_set() and app.portrait.active and app.portrait.index == 2)
            assert speech_mode["preview"] == ("Claude", "en")
            assert speech_mode["preview_text"] == CLAUDE_ENGLISH_PREVIEW_TEXT
            assert app.busy and app.status.get() == "Playing Claude preview..."
            speech_release.set()
            wait(root, lambda: not app.busy)
            assert app.voice_choice.get() == saved_voice
            assert app.chat.get("1.0", "end") == previous_chat
            speech_started.clear()
            speech_release.clear()
            app.regional_previews.invoke("Claude · Spanglish")
            wait(root, lambda: speech_started.is_set() and app.portrait.active)
            assert speech_mode["preview"] == ("Claude","mixed") and speech_mode["regional"]
            speech_release.set()
            wait(root, lambda: not app.busy)
            assert app.regional_voice.get() and app.voice_choice.get() == saved_voice
            assert app.chat.get("1.0", "end") == previous_chat
            toggle="Use Venezuelan-influenced pronunciation"
            app.submit("choose_voice","Claude",False,True)
            wait(root,lambda:not app.busy and app.regional_voice.get() and app.voice_choice.get()=="Claude")
            assert app.status.get()=="Claude accent selected"
            app.submit("choose_voice","Dora",False,True)
            wait(root,lambda:not app.busy and app.regional_voice.get() and app.voice_choice.get()=="Dora")
            assert app.status.get()=="Dora accent selected"
            app.voice_menu.invoke(toggle)
            wait(root,lambda:not app.busy and not app.regional_voice.get())
            app.voice_menu.invoke(toggle)
            wait(root,lambda:not app.busy and app.regional_voice.get())
            app.voice_menu.invoke(toggle)
            wait(root,lambda:not app.busy and not app.regional_voice.get())
            assert not app.worker.speech_stop.is_set(), "New utterance inherited cancellation"
            # Cancel while preparing a normal reply: the final text must still
            # appear exactly once, without speech, fallback or a stale viseme.
            speech_started.clear()
            speech_release.clear()
            preparation_started.clear()
            preparation_release.clear()
            speech_mode["hold_prepare"]=True
            before=app.chat.get("1.0","end").count("Synthetic desktop response")
            app.entry.insert(0,"Tell me about astronomy again.")
            app.send()
            wait(root,lambda:preparation_started.is_set() and app.status.get()=="MIA is preparing her reply...")
            app.entry.insert(0,"Draft before cancellation")
            app.replay_button.invoke()
            wait(root,lambda:not app.busy)
            assert app.entry.get()=="Draft before cancellation"
            app.entry.delete(0,"end")
            assert not speech_started.is_set()
            assert not app.portrait.active
            assert app.chat.get("1.0","end").count("Synthetic desktop response")==before+1
            assert "Speech playback failed." not in app.chat.get("1.0","end")
            assert app.replay_button.cget("text")=="Speak aloud"
            assert str(app.entry.cget("state"))=="normal"
            speech_mode["hold_prepare"]=False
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
            # The old transitions are retained in the source for offline review,
            # but live playback must reject every wardrobe and shower request.
            assert app.avatar.wardrobe.available==("gym",)
            assert app.avatar.wardrobe.outfit=="gym"
            assert not app.avatar.change_outfit("shower",lambda _:None,lambda _:None)
            assert not app.avatar.change_outfit("outfit:business",lambda _:None,lambda _:None)
            stages=[]
            with patch.object(app.avatar,"begin_stage",side_effect=AssertionError("Rejected animation started")):
                for request in ("Wear Charcoal suit","Ponte blusa y falda","take a shower","shuffle your wardrobe","change into gym attire"):
                    app.command(request)
                    wait(root,lambda:not app.busy)
                    assert app.avatar.wardrobe.outfit=="gym"
                    assert not app.avatar.wardrobe.active
                    assert app.avatar.stage is None
                    assert str(app.entry.cget("state"))=="normal"
            capture(root,"09-approved-gym-only")
            app.spoken.set(True)
            app.save_settings()
            wait(root,lambda:not app.busy)
            app.submit("choose_voice","Claude",False)
            wait(root,lambda:not app.busy)
            assert app.selected_voice=="Claude"
            app.submit("choose_voice","Dora",False)
            wait(root,lambda:not app.busy)
            assert app.selected_voice=="Dora"
            # Exercise the actual new-profile dialog using its own keyboard,
            # rather than bypassing the interface with a worker submission.
            old_mode=app.keyboard_mode.get()
            app.keyboard_mode.set("Always pop up")
            dialog_checks=[]
            def fill_profile():
                try:
                    dialog=root.nametowidget("profile_name_dialog")
                    def widgets(parent):
                        for child in parent.winfo_children():
                            yield child
                            yield from widgets(child)
                    overlay=next((w for w in dialog.winfo_children()
                                  if isinstance(w,tk.Toplevel)),None)
                    if overlay is None:
                        root.after(40,fill_profile)
                        return
                    keys={w.cget("text"):w for w in widgets(overlay)
                          if w.winfo_class()=="TButton"}
                    assert "Confirm" in keys and "Paste" in keys
                    root.clipboard_clear()
                    root.clipboard_append("Test family member")
                    keys["Paste"].invoke()
                    keys["Confirm"].invoke()
                    dialog_checks.append(True)
                except Exception as exc:
                    dialog_checks.append(exc)
                    try:
                        root.nametowidget("profile_name_dialog").event_generate("<Escape>")
                    except tk.TclError:
                        pass
            root.after(100,fill_profile)
            app.add_profile()
            assert dialog_checks==[True],dialog_checks
            app.keyboard_mode.set(old_mode)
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
            assert app.avatar.wardrobe.outfit=="gym"
            app.toggle_settings()
            check_layout(root,app)
            capture(root,"07-settings")
            app.toggle_settings()
            root.geometry("1280x720")
            check_layout(root,app)
            capture(root,"08-wide-layout")
            check_display_transitions(app,root)
            # Simulate keyboard attachment independent of display/docking state.
            assert app.keyboard_mode.get()=="Automatic"
            for label,expected in (("Off (manual only)",False),("Always pop up",True)):
                app.keyboard_mode.set(label)
                app.save_settings()
                wait(root,lambda:not app.busy)
                with patch.object(ui.sys,"platform","win32"),patch.object(ui,"external_keyboard_present",return_value=True) as detect:
                    app.touch_entry()
                    root.update()
                    assert (app.keyboard.window is not None)==expected
                    detect.assert_not_called()
                    if not expected:
                        app.keyboard_button.invoke()
                        assert app.keyboard.window is not None
                    app.keyboard.hide()
            app.keyboard_mode.set("Automatic")
            app.save_settings()
            wait(root,lambda:not app.busy)
            from types import SimpleNamespace
            with patch.object(ui.sys,"platform","win32"):
                for connected in (False,True,False,True):
                    with patch.object(ui,"external_keyboard_present",return_value=connected) as detect:
                        app.touch_entry(SimpleNamespace())
                        root.update()
                        assert (app.keyboard.window is not None)==(not connected)
                        detect.assert_called_once()
                        if connected:
                            app.keyboard_button.invoke()
                            assert app.keyboard.window is not None, "Manual keyboard unavailable"
                        app.keyboard.hide()
            root.geometry("1280x720")
            root.update()
            assert app.app_icon is not None, "Project Mia icon failed to load"
            assert "Project Mia" in root.title()
            # Exercise the real update button with a simulated public release.
            # Do not publish or install an actual release from the GUI fixture.
            fake_release=Release("9.0.0","a"*40,"b"*40)
            with patch.object(ui,"check_release",return_value=fake_release) as discovery, \
                    patch.object(ui.messagebox,"askyesno",return_value=False) as confirm:
                app.update_button.invoke()
                wait(root,lambda:not app.update_checking and app.update_target==fake_release)
                discovery.assert_called_once()
                confirm.assert_called_once()
            assert "9.0.0" in app.update_button.cget("text")
            assert app.restart_release is None and not app.closing
            with patch.object(ui,"check_release",return_value=fake_release) as discovery, \
                    patch.object(ui.messagebox,"askyesno",return_value=True), patch.object(app,"close") as close:
                app.update_button.invoke()
                wait(root,lambda:close.called)
                discovery.assert_called_once()
                close.assert_called_once_with()
                assert app.restart_release==fake_release
            app.restart_release=None
            app.update_target=None
            with patch.object(ui,"check_release",side_effect=OSError("offline fixture")), \
                    patch.object(ui.messagebox,"showerror") as warning:
                app.update_button.invoke()
                wait(root,lambda:not app.update_checking)
                warning.assert_called_once()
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
    if len(sys.argv)==3 and sys.argv[1]=="--scaled-layout" and sys.argv[2] in ("125","150"):
        check_scaled_layout(int(sys.argv[2]))
    elif sys.argv[1:]==["--speech-overlap"]:
        check_progressive_speech_worker()
        benchmark_speech_overlap()
    elif sys.argv[1:]==["--runtime-import"]:
        check_managed_runtime_import()
    elif sys.argv[1:]==["--runtime-baseline"]:
        check_runtime_baseline_menu()
    else:
        main()
