"""Cold-start readiness for the already installed local Ollama model.
Never pulls a model, uses an external endpoint, or terminates a pre-existing server.
"""
import errno
from http.client import HTTPException
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import Request, build_opener, ProxyHandler
from mia_mind import DEFAULT_MODEL, NoRedirect

def local_models():
    opener=build_opener(ProxyHandler({}),NoRedirect())
    req=Request("http://127.0.0.1:11434/api/tags")
    with opener.open(req,timeout=2) as response:
        raw=response.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise ValueError("Local model list too large.")
    payload=json.loads(raw)
    if not isinstance(payload,dict) or not isinstance(payload.get("models"),list):
        raise ValueError("Invalid local model inventory.")
    return {item["name"] for item in payload["models"] if isinstance(item,dict) and isinstance(item.get("name"),str)}

def managed_ollama():
    """Stable per-user location reserved for a verified runtime package.
    Source updates must not contain or overwrite these binary assets.
    """
    root=Path.home()/".mia"/"runtime"/"ollama"
    executable=root/("ollama.exe" if sys.platform=="win32" else "ollama")
    if executable.is_file() and (sys.platform=="win32" or os.access(executable,os.X_OK)):
        return str(executable)
    return None

def locate_ollama():
    managed=managed_ollama()
    if managed:
        return managed
    found=shutil.which("ollama")
    if found:
        return found
    if sys.platform=="win32":
        candidates=[]
        local=os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local)/"Programs"/"Ollama"/"ollama.exe")
        for key in ("ProgramFiles","ProgramFiles(x86)"):
            directory=os.environ.get(key)
            if directory:
                candidates.append(Path(directory)/"Ollama"/"ollama.exe")
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate)
    return None

def performance_enabled():
    return os.environ.get("MIA_PERFORMANCE","").strip()=="1"


def performance_model_options():
    """Opt-in launch settings, not a promise of GPU availability."""
    options={}
    for key,name,lower,upper in (("MIA_GPU_LAYERS","gpu_layers",0,256),
                                  ("MIA_CPU_THREADS","cpu_threads",1,64)):
        value=os.environ.get(key,"").strip()
        if value:
            try:
                number=int(value)
            except ValueError:
                continue
            if lower<=number<=upper:
                options[name]=number
    return options


def boost_process():
    """Temporarily raise only this Windows application's priority, never realtime."""
    if sys.platform!="win32" or not performance_enabled():
        return None
    try:
        import ctypes
        kernel=ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype=ctypes.c_void_p
        handle=kernel.GetCurrentProcess()
        kernel.GetPriorityClass.argtypes=[ctypes.c_void_p]
        kernel.SetPriorityClass.argtypes=[ctypes.c_void_p,ctypes.c_ulong]
        previous=kernel.GetPriorityClass(handle)
        if previous not in (0x20,0x40,0x4000):
            return None
        if not kernel.SetPriorityClass(handle,0x8000):
            return None
        return kernel,handle,previous
    except (AttributeError,OSError):
        return None


def restore_process(token):
    if token is not None:
        kernel,handle,previous=token
        try:
            kernel.SetPriorityClass(handle,previous)
        except (AttributeError,OSError):
            pass


class LocalRuntime:
    def __init__(self):
        self.owned=None
        self.status="unchecked"
        self.detail="Not checked yet."

    def _report(self,status,detail):
        self.status=status
        self.detail=detail
        return status

    def _inventory_result(self,models):
        if DEFAULT_MODEL in models:
            return self._report("ready","Local service reachable; required model installed. Inference not yet tested.")
        return self._report("missing_model","Local service reachable; required Qwen model missing.")

    def prepare(self,progress):
        try:
            models=local_models()
            return self._inventory_result(models)
        except (OSError,HTTPException,ValueError,KeyError,TypeError) as exc:
            if self.owned is not None and self.owned.poll() is None:
                return self.wait_ready(progress)
            self.owned=None
            cause=exc.reason if isinstance(exc,URLError) else exc
            if isinstance(cause,TimeoutError):
                return self._report("unavailable","Timed out checking the local AI engine. Retry when it is ready.")
            refused=isinstance(cause,ConnectionRefusedError) or (
                isinstance(cause,OSError) and (cause.errno==errno.ECONNREFUSED or getattr(cause,"winerror",None)==10061)
            )
            if not refused:
                return self._report("unavailable","Could not read an Ollama model list on local port 11434. Check the local AI service, then retry.")
        executable=locate_ollama()
        if not executable:
            return self._report("unavailable","Ollama executable not found. Check its installation.")
        progress("Starting local AI engine...")
        try:
            env=dict(os.environ,OLLAMA_HOST="127.0.0.1:11434")
            # Retain the existing model cache; no download or copy at startup.
            # The engine executable may be managed by MIA or already installed.
            flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
            if performance_enabled():
                # Limit memory contention. Only affects a server MIA starts.
                env.update(OLLAMA_NUM_PARALLEL="1",OLLAMA_MAX_LOADED_MODELS="1")
                if os.environ.get("MIA_VULKAN","")=="1":
                    env["OLLAMA_VULKAN"]="1"
                if sys.platform=="win32":
                    flags |= getattr(subprocess,"ABOVE_NORMAL_PRIORITY_CLASS",0x8000)
            self.owned=subprocess.Popen([executable,"serve"],
                env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                creationflags=flags)
        except OSError:
            # A login-started service might have become available meanwhile.
            try:
                return self._inventory_result(local_models())
            except (OSError,HTTPException,ValueError,KeyError,TypeError):
                return self._report("unavailable","Could not start the installed Ollama executable.")
        return self.wait_ready(progress)

    def wait_ready(self,progress):
        progress("Checking local AI engine readiness...")
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            try:
                models=local_models()
                return self._inventory_result(models)
            except (OSError,HTTPException,ValueError,KeyError,TypeError):
                # Windows login may start its own Ollama concurrently. A child
                # exiting on a port conflict does not prove the service is down.
                time.sleep(.3)
        # Keep a still-starting owned server alive for the next request; never
        # kill an external server or discard a live handle on a slow boot.
        if self.owned is not None and self.owned.poll() is not None:
            self.owned=None
        return self._report("unavailable","Local service did not respond within the startup window. Retry is available.")

    def close(self):
        if self.owned is not None and self.owned.poll() is None:
            self.owned.terminate()
            try:
                self.owned.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.owned.kill()
                self.owned.wait()
        self.owned=None
