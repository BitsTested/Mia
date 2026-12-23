"""Single Linux CPU lab server with pinned GGUF, binary identity and listener."""
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
from tempfile import TemporaryDirectory
import time

from qa.architecture.native_desktop import (DesktopLabModel, DIGEST, NATIVE, MANIFEST,
                                             verify, sha, owns_listener, status)
from cognitive_lab.engine import LocalEngine


@contextmanager
def cpu(kind, binary, store, *, threads=4, batch=512, microbatch=512, repack=False, kv="f16"):
    if kind not in DIGEST or sha(binary) != DIGEST[kind]:
        raise ValueError("Unverified CPU server")
    if kv not in ("f16", "q8_0") or kind != NATIVE and kv != "f16":
        raise ValueError("Unsupported lab KV configuration")
    gguf = verify(store)
    with gguf.open("rb") as handle:
        os.posix_fadvise(handle.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    with TemporaryDirectory() as work:
        t = Path(work)
        with socket.socket() as sk:
            sk.bind(("127.0.0.1",0))
            port = sk.getsockname()[1]
        env = dict(PATH=os.environ["PATH"], HOME=work, TMPDIR=work, OMP_NUM_THREADS=str(threads))
        if kind == NATIVE:
            key = secrets.token_hex(32)
            keyfile = t/"key"
            keyfile.write_text(key+"\n")
            keyfile.chmod(0o600)
            env["LD_LIBRARY_PATH"] = str(binary.parent)
            cmd = [binary,"-m",gguf,"--host","127.0.0.1","--port",str(port),"-np","1","-ngl","0",
                   "-t",str(threads),"-tb",str(threads),"-c","2048","-b",str(batch),"-ub",str(microbatch),
                   "-fa","on","--no-warmup","--cache-ram","0","--no-webui","--api-key-file",keyfile]
            if kv != "f16":
                cmd.extend(["-ctk",kv,"-ctv",kv])
            if not repack:
                cmd.append("--no-repack")
        else:
            key = None
            env.update(OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_MODELS=str(store), OLLAMA_DEBUG="1",
                       OLLAMA_FLASH_ATTENTION="1", OLLAMA_NO_CLOUD="1", OLLAMA_MAX_LOADED_MODELS="1",
                       OLLAMA_NUM_PARALLEL="1", OLLAMA_VULKAN="0")
            cmd = [binary,"serve"]
        log = t/"runner"
        with log.open("wb") as console:
            started = time.monotonic()
            process = subprocess.Popen(cmd, env=env, stdout=console, stderr=console, start_new_session=True)
            try:
                while time.monotonic()-started < 45:
                    if process.poll() is not None:
                        raise RuntimeError("Startup failed")
                    if owns_listener(process,port):
                        try:
                            info = status(port, "/health" if key else "/api/version", key)
                            if info and (info.get("status")=="ok" if key else info.get("version")=="0.15.6"):
                                break
                        except OSError:
                            pass
                    time.sleep(.04)
                else:
                    raise TimeoutError("No owned server")
                if not key and [m["digest"] for m in status(port,"/api/tags",None)["models"]] != [MANIFEST]:
                    raise ValueError("Model inventory mismatch")
                adapter = DesktopLabModel(process,port,key)
                engine = LocalEngine(adapter, lambda: owns_listener(process,port),
                                     {"num_thread":threads,"keep_alive":"5m"})
                def resident(*,probe=False):
                    from qa.architecture.backend_pair import MODEL
                    if key:
                        # One slot, immutable model path, no dynamic model switching.
                        return MODEL if process.poll() is None else None
                    if probe and engine.owned():
                        try:
                            inventory = status(port, "/api/ps", None)
                            models = inventory.get("models") if isinstance(inventory,dict) else None
                            if (isinstance(models,list) and len(models)==1 and isinstance(models[0],dict)
                                    and models[0].get("digest")==MANIFEST and engine.owned()):
                                return MODEL
                        except (OSError,ValueError):
                            pass
                    return None
                engine.resident = resident
                engine.startup = round(time.monotonic()-started,4)
                yield engine, log
            finally:
                if process.poll() is None:
                    os.killpg(process.pid,signal.SIGTERM)
                    try:
                        process.wait(timeout=7)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid,signal.SIGKILL)
                        process.wait()
