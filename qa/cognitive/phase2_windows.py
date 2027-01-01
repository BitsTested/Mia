"""Disposable Windows CI lab only. Owned native loopback trial, no production hooks."""
from contextlib import contextmanager
import ctypes
import json
import os
from pathlib import Path
import secrets
import socket
import struct
import subprocess
import sys
from threading import Event
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/"qa/1ef6"))
from official_installation import main as prepare
from qa.architecture.backend_pair import verify, MODEL
from qa.architecture.native_desktop import chatml, native_post, status, FrameReader
from cognitive_lab.engine import LocalEngine
from cognitive_lab.monitor import Monitor
from cognitive_lab.workspace import Workspace
from cognitive_lab.trial import respond
from mia_mind import AnswerCancelled


def owns(process, port):
    """Windows IPv4 loopback TCP listener table, PID and address must both match."""
    if process.poll() is not None:
        return False
    api = ctypes.windll.iphlpapi.GetExtendedTcpTable
    n = ctypes.c_ulong()
    if api(None,ctypes.byref(n),False,socket.AF_INET,3,0) != 122 or not 4 <= n.value <= 4*1024**2:
        return False
    buf = ctypes.create_string_buffer(n.value)
    if api(buf,ctypes.byref(n),False,socket.AF_INET,3,0):
        return False
    count, = struct.unpack_from("<I", buf)
    if 4+24*count > n.value:
        return False
    owners = []
    for i in range(count):
        state, address, local, _, _, pid = struct.unpack_from("<6I",buf,4+24*i)
        if socket.ntohs(local & 65535)==port and state==2:
            owners.append((address,pid))
    return owners == [(0x0100007f, process.pid)]


class WinAdapter:
    def __init__(self, process, port, key):
        self.proc, self.api_port, self.key = process, port, key
        self.interrupt = False

    def owned(self):
        return owns(self.proc,self.api_port)

    @contextmanager
    def _connect(self, request, timeout):
        if not self.owned():
            raise ConnectionError("Listener lost")
        payload = json.loads(request.data)
        opts = payload["options"]
        assert payload["model"] == MODEL and opts["num_gpu"] == 0 and opts["num_ctx"] == 2048
        body = dict(prompt=chatml(payload["messages"]), stream=True, cache_prompt=True,
                    n_predict=opts["num_predict"], temperature=opts["temperature"], seed=opts["seed"],
                    repeat_penalty=1, top_k=20, top_p=.8, min_p=0, stop=["<|im_start|>","<|im_end|>"])
        self.cancel_first = self.interrupt
        with native_post(self.api_port,body,self.key,self.cancel_event,request.stream_budget) as stream:
            yield FrameReader(stream,self)


def experiment(home, store):
    from qa.cognitive.phase2_cpu import BANK
    model = verify(store)
    folder = Path(os.environ["RUNNER_TEMP"])/"native"
    binary, = folder.rglob("llama-server.exe")
    with socket.socket() as sk:
        sk.bind(("127.0.0.1",0))
        port = sk.getsockname()[1]
    token = secrets.token_hex(32)
    f = home/"secret"
    f.write_text(token+"\n",encoding="ascii")
    log = home/"runner.txt"
    data = dict(checkpoint=os.environ["GITHUB_SHA"], scope="Windows x64 hosted native CPU, b13171",
                model=MODEL, ctx=2048, batch=512, threads=4, requested_layers=0, rows=[])
    def save():
        Path("win-results/native.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf8")
    with log.open("wb") as console:
        started = time.monotonic()
        p = subprocess.Popen([binary,"-m",model,"--host","127.0.0.1","--port",str(port),"-np","1",
                              "-ngl","0","-t","4","-tb","4","-c","2048","-b","512","-ub","512",
                              "-fa","on","--no-warmup","--cache-ram","0","--no-webui","--no-repack",
                              "--api-key-file",f],cwd=binary.parent,stdout=console,stderr=console)
        try:
            a = WinAdapter(p,port,token)
            while time.monotonic()-started < 45:
                if p.poll() is not None:
                    raise RuntimeError("Native startup failed")
                if a.owned():
                    try:
                        if (status(port,"/health",token) or {}).get("status")=="ok":
                            break
                    except OSError:
                        pass
                time.sleep(.1)
            else:
                raise TimeoutError("No owned healthy server")
            data["startup_s"] = time.monotonic()-started
            engine = LocalEngine(a, a.owned)
            monitor = Monitor()
            monitor.observe(model=MODEL,loaded_model=MODEL,gpu_active=False,layers=0)
            for j,batch in enumerate(BANK):
                w = Workspace(phase2=True)
                for i,(q,criteria) in enumerate(batch):
                    result = respond(engine,w,None,monitor,q,Event())
                    data["rows"].append(dict(id=f"cpu{j}-{i}", answer=result.answer,raw=a.observation["raw"],
                                             failure=result.failure,**result.metrics))
                    save()
                if j==0:
                    before = list(w.history)
                    a.interrupt = True
                    try:
                        respond(engine,w,None,monitor,"Describe a long rainy day in a story.",Event())
                    except AnswerCancelled:
                        data["cancel_s"] = time.monotonic()-a.cancel_at
                        assert list(w.history)==before and a.owned()
                    else:
                        raise AssertionError("Expected interruption")
                    finally:
                        a.interrupt = False
            data["same_listener"] = a.owned()
            assert data["same_listener"] and all(r["calls"]==1 for r in data["rows"])
        finally:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait(5)
            data["stopped"] = p.poll() is not None
            data["allocation"] = [s[:220] for s in log.read_text(errors="replace").splitlines()
                                  if any(pat in s.lower() for pat in ("offloaded ", "buffer size",
                                             "context initialized", "n_ctx_slot", "model size"))][:16]
            save()


if __name__ == "__main__":
    if sys.platform != "win32" or os.getenv("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Disposable Windows CI only")
    prepare(Path("win-results/provision.json"),exercise=experiment)
