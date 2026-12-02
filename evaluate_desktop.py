"""Display smoke test for the native window with a synthetic local backend."""
import importlib.machinery
import importlib.util
import tempfile
import time
import threading
import os
import subprocess
import tkinter as tk
from pathlib import Path
from mia_desktop_session import DesktopSession
from mia_voice import Transcript

ROOT=Path(__file__).resolve().parent
loader=importlib.machinery.SourceFileLoader("mia_desktop",str(ROOT/"mia_desktop.pyw"))
spec=importlib.util.spec_from_loader(loader.name,loader)
ui=importlib.util.module_from_spec(spec)
loader.exec_module(ui)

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
    def record(self,seconds):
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
    raise AssertionError("UI event did not arrive")

def check_layout(root,app):
    root.update_idletasks()
    root.update()
    assert app.composer.winfo_ismapped(), "Composer disappeared"
    assert app.footer.winfo_ismapped(), "Footer disappeared"
    for widget in (app.entry,app.mic_button,app.send_button,app.replay_button):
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

def main():
    with tempfile.TemporaryDirectory() as folder:
        original=ui.Worker
        speech_started=threading.Event()
        speech_release=threading.Event()
        def make_session():
            session=DesktopSession(Path(folder)/"test.sqlite3",Model(),Speech())
            def say(reply):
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
            capture(root,"01-profile-selection")
            app.profile.set("Owner")
            app.choose_profile()
            wait(root,lambda:not app.busy and "5: Synthetic microphone" in app.devices)
            assert app.home.winfo_viewable() and not app.chat.winfo_viewable()
            assert not app.options.winfo_ismapped()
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
            app.listen()
            wait(root,lambda:app.pending and not app.busy)
            assert app.entry.get()=="Hola"
            check_layout(root,app)
            capture(root,"04-voice-review")
            app.send()
            wait(root,lambda:not app.busy)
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
            app.replay_voice()
            wait(root,lambda:speech_started.is_set() and app.portrait.active)
            assert app.busy and str(app.replay_button.cget("state"))=="disabled"
            assert str(app.entry.cget("state"))=="disabled"
            app.replay_voice()
            app.send()
            assert app.worker.jobs.empty()
            speech_release.set()
            wait(root,lambda:not app.busy)
            assert app.chat.get("1.0","end")==previous_chat, "Replay duplicated the chat"
            assert not app.portrait.active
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
            app.command("change into business attire")
            wait(root,lambda:app.avatar.wardrobe.active)
            assert app.busy and str(app.entry.cget("state"))=="disabled"
            capture(root,"09-changing-outfit")
            wait(root,lambda:not app.busy)
            assert app.avatar.wardrobe.outfit=="business"
            capture(root,"10-business-attire")
            app.command("take a shower")
            wait(root,lambda:app.avatar.dressing_frame=="private")
            assert app.busy and str(app.update_button.cget("state"))=="disabled"
            capture(root,"11-private-shower")
            wait(root,lambda:not app.busy)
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
            root.geometry("920x560")
            capture(root,"06-family-profile")
            app.profile.set("Owner")
            app.choose_profile()
            wait(root,lambda:not app.busy and app.active_name=="Owner")
            assert app.spoken.get()
            app.toggle_settings()
            check_layout(root,app)
            capture(root,"07-settings")
            app.toggle_settings()
            root.geometry("1280x720")
            check_layout(root,app)
            capture(root,"08-wide-layout")
            print("Desktop smoke test passed: native window, worker, typed reply, reviewed speech and memory.")
        finally:
            speech_release.set()
            app.worker.submit("close")
            app.worker.thread.join(timeout=10)
            assert not app.worker.thread.is_alive()
            root.destroy()

if __name__=="__main__":
    main()
