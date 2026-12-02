"""Cold-start readiness for the already installed local Ollama model.
Never pulls a model, uses an external endpoint, or terminates a pre-existing server.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.request import Request, build_opener, ProxyHandler
from mia_mind import DEFAULT_MODEL, NoRedirect

def local_models():
    opener=build_opener(ProxyHandler({}),NoRedirect())
    req=Request("http://127.0.0.1:11434/api/tags")
    with opener.open(req,timeout=2) as response:
        raw=response.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise ValueError("Local model list too large.")
    models=json.loads(raw)["models"]
    return {item.get("name") for item in models if isinstance(item,dict)}

def locate_ollama():
    found=shutil.which("ollama")
    if found:
        return found
    if sys.platform=="win32":
        local=os.environ.get("LOCALAPPDATA")
        if local:
            candidate=Path(local)/"Programs"/"Ollama"/"ollama.exe"
            if candidate.is_file():
                return str(candidate)
    return None

class LocalRuntime:
    def __init__(self):
        self.owned=None

    def prepare(self,progress):
        try:
            models=local_models()
            return "ready" if DEFAULT_MODEL in models else "missing_model"
        except (OSError,ValueError,KeyError,TypeError):
            pass
        executable=locate_ollama()
        if not executable:
            return "unavailable"
        progress("Starting local AI engine...")
        try:
            self.owned=subprocess.Popen([executable,"serve"],
                env=dict(os.environ,OLLAMA_HOST="127.0.0.1:11434"),
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except OSError:
            return "unavailable"
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            try:
                models=local_models()
                return "ready" if DEFAULT_MODEL in models else "missing_model"
            except (OSError,ValueError,KeyError,TypeError):
                if self.owned.poll() is not None:
                    break
                time.sleep(.3)
        self.close()
        return "unavailable"

    def close(self):
        if self.owned is not None and self.owned.poll() is None:
            self.owned.terminate()
            try:
                self.owned.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.owned.kill()
                self.owned.wait()
        self.owned=None
