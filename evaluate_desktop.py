"""Display smoke test for the native window with a synthetic local backend."""
import importlib.machinery
import importlib.util
import tempfile
import time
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

def main():
    with tempfile.TemporaryDirectory() as folder:
        original=ui.Worker
        ui.Worker=lambda:original(lambda:DesktopSession(Path(folder)/"test.sqlite3",Model(),Speech()))
        root=tk.Tk()
        app=ui.App(root)
        try:
            wait(root,lambda:not app.busy and "5: Synthetic microphone" in app.devices)
            assert app.home.winfo_ismapped() and not app.chat.winfo_ismapped()
            assert not app.options.winfo_ismapped()
            app.toggle_settings()
            root.update()
            assert app.options.winfo_ismapped()
            app.toggle_settings()
            root.geometry("640x400")
            root.update()
            assert app.composer.winfo_width()>500
            app.entry.insert(0,"/chat Explain learning")
            app.send()
            assert app.busy
            wait(root,lambda:not app.busy)
            assert "Synthetic desktop response" in app.chat.get("1.0","end")
            assert app.chat.winfo_ismapped() and not app.home.winfo_ismapped()
            app.listen()
            wait(root,lambda:app.pending and not app.busy)
            assert app.entry.get()=="Hola"
            app.send()
            wait(root,lambda:not app.busy)
            assert "¡Hola! Soy Mia" in app.chat.get("1.0","end")
            app.command("/memory")
            wait(root,lambda:not app.busy)
            assert "None." in app.chat.get("1.0","end")
            app.command("/newchat")
            wait(root,lambda:not app.busy)
            assert app.home.winfo_ismapped() and not app.chat.winfo_ismapped()
            assert not app.chat.get("1.0","end").strip()
            print("Desktop smoke test passed: native window, worker, typed reply, reviewed speech and memory.")
        finally:
            app.worker.submit("close")
            app.worker.thread.join(timeout=10)
            assert not app.worker.thread.is_alive()
            root.destroy()

if __name__=="__main__":
    main()
