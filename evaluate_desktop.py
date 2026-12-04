"""Display smoke test for the native window with a synthetic local backend."""
import importlib.machinery
import importlib.util
import tempfile
import time
import threading
import os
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
from mia_character import CLIPS, THINKING, ROUTINES, OUTFITS, automatic_activities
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

def check_animation_previews(app):
    root = app.root
    art = app.avatar.art
    assert art.exercise_data is not None, "Reviewed exercise pack failed integrity validation"
    assert art.gba_runtime_available, "Reviewed walking and jogging pack failed integrity validation"
    avatar_state = app.avatar.state()
    with patch.object(app.worker, "submit", wraps=app.worker.submit) as submit:
        for clip, title, source in (("cycling", "Bicycle", "gym-exercises"), ("jogging", "Jogging", "gym-gba")):
            frames = [art.frame("gym", clip, index, -2) for index in range(CLIPS[clip])]
            names = {str(frame) for frame in frames}
            assert len(names) == CLIPS[clip]
            app.animation_previews.invoke(title)
            window = root.grab_current()
            assert window is not None and window.title() == f"MIA gym animation · {title}"
            sprite, close = window.winfo_children()
            seen = set()

            def all_frames_seen():
                seen.add(str(sprite.cget("image")))
                return seen == names

            wait(root, all_frames_seen, seconds=6)
            assert art.source_for_frame("gym", clip, 0)[0] == source
            assert (frames[0].width(), frames[0].height()) == (224, 352)
            capture(window, f"preview-{clip}")
            close.invoke()
            root.update()
            assert not window.winfo_exists() and root.grab_current() is None
            assert app.avatar.state() == avatar_state
        submit.assert_not_called()
    print("Bicycle and jogging menu previews displayed all reviewed frames without changing the avatar.", flush=True)


def main():
    check_managed_runtime_import()
    with tempfile.TemporaryDirectory() as folder:
        original=ui.Worker
        speech_started=threading.Event()
        speech_release=threading.Event()
        speech_mode={"pcm":False,"hold_prepare":False}
        preparation_started=threading.Event()
        preparation_release=threading.Event()
        def make_session():
            session=DesktopSession(Path(folder)/"test.sqlite3",Model(),Speech())
            def say(reply,on_ready=None):
                if reply.get("audition"):
                    speech_mode["preview"] = (reply["audition_voice"],reply["language"])
                    speech_mode["preview_text"] = reply["text"]
                if speech_mode["hold_prepare"]:
                    preparation_started.set()
                    if not preparation_release.wait(8):
                        raise RuntimeError("Test preparation release timed out")
                if on_ready is not None:
                    on_ready()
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
            check_animation_previews(app)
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
            for activity in automatic_activities("gym",app.avatar.art.gba_available):
                app.avatar.cycle.choose = lambda _, selected=activity: selected
                app.entry.insert(0,"/chat Verify the activity frames")
                app.send()
                assert app.avatar.cycle.current() == (activity,0)
                first = app.avatar.image
                # Display the next frame using the same renderer as its scheduled callback.
                app.avatar.clear_timer()
                app.avatar.tick()
                assert app.avatar.image is not first and app.avatar.cycle.current() == (activity,1)
                capture(root,"activity-"+activity)
                wait(root,lambda:not app.busy)
                assert app.avatar.cycle.current()==("down",0)
            # Reject the unfinished triceps clip even if a chooser returns it.
            # All raw legacy clips still undergo check_character_art above.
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
            keyboard.select_key(keys["h"])
            keyboard.navigate("select")
            assert app.entry.get()=="hello h"
            keyboard.navigate("backspace")
            assert app.entry.get()=="hello "
            app.entry.delete(0,"end")
            app.entry.insert(0,"Hola")
            app.keyboard.hide()
            assert app.keyboard.controller_timer is None
            assert not app.keyboard_visible
            assert app.portrait.divisor==original_scale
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
            speech_mode["hold_prepare"]=True
            before=app.chat.get("1.0","end").count("Synthetic desktop response")
            app.send()
            wait(root,lambda:preparation_started.is_set() and app.status.get()=="MIA is preparing her reply...")
            assert app.chat.get("1.0","end").count("Synthetic desktop response")==before
            assert not app.portrait.active and app.busy
            speech_mode["hold_prepare"]=False
            preparation_release.set()
            wait(root,lambda:speech_started.is_set() and app.status.get()=="MIA is speaking...")
            assert app.chat.get("1.0","end").count("Synthetic desktop response")==before+1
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
            def fail_private_frame(outfit, clip, index, divisor, bathroom=False):
                if clip == "private" and divisor <= 2:
                    raise tk.TclError("synthetic full-body decode failure")
                return render_frame(outfit,clip,index,divisor,bathroom)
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
    if len(sys.argv)==3 and sys.argv[1]=="--scaled-layout" and sys.argv[2] in ("125","150"):
        check_scaled_layout(int(sys.argv[2]))
    elif sys.argv[1:]==["--runtime-import"]:
        check_managed_runtime_import()
    else:
        main()
