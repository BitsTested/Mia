"""Owned, offline b13171 adapter for the verified Qwen3 4B Instruct 2507 package.

The caller selects verified local files. No engine discovery, network downloads,
system service changes, prompt logging or generation replay occur here.
"""
from contextlib import closing, contextmanager
import ctypes
from http.client import HTTPConnection, HTTPException, HTTPResponse
import json
import math
import os
from pathlib import Path
import secrets
import socket
import struct
import subprocess
import sys
from threading import Event, RLock
from time import monotonic, sleep

from mia_acceleration import GIB, memory_headroom
from mia_awareness import device_status
from mia_inference_http import AnswerCancelled, InterruptibleReader, StreamBudget, check_interruption
from mia_mind import DEFAULT_MODEL, InferenceFailure, LocalModel, RuntimeNotReady, read_chat_stream


MODEL = DEFAULT_MODEL
_HOST = "127.0.0.1"
_OPTIONS = dict(num_ctx=2048, num_thread=4, num_gpu=0, num_batch=512)


def _windows_owns(pid, port, peer):
    """Require one loopback listener and, before sending secrets, its accepted connection."""
    # TCP_TABLE_OWNER_PID_ALL returns MIB_TCPROW_OWNER_PID rows (six DWORDs).
    table = ctypes.windll.iphlpapi.GetExtendedTcpTable
    n = ctypes.c_ulong()
    for _ in range(3):
        buf = ctypes.create_string_buffer(n.value) if n.value else None
        result = table(buf, ctypes.byref(n), False, socket.AF_INET, 5, 0)
        if not result and buf is not None:
            break
        if result != 122 or not 4 <= n.value <= 4 * 1024**2:
            return False
    else:
        return False
    count, = struct.unpack_from("<I", buf)
    if 4 + count * 24 > len(buf):
        return False
    listeners = []
    connected = peer is None
    loopback = 0x0100007f
    for i in range(count):
        state, address, local, remote, other, owner = struct.unpack_from("<6I", buf, 4 + i * 24)
        if socket.ntohs(local & 65535) != port:
            continue
        if state == 2:
            listeners.append((address, owner))
        elif (state == 5 and address == remote == loopback and owner == pid
              and socket.ntohs(other & 65535) == peer):
            connected = True
    return connected and listeners == [(loopback, pid)]


def _linux_owns(pid, port, peer):
    sockets = set()
    for fd in Path(f"/proc/{pid}/fd").iterdir():
        try:
            sockets.add(os.readlink(fd))
        except FileNotFoundError:
            continue
    listeners = []
    connected = peer is None
    for line in Path("/proc/net/tcp").read_text().splitlines()[1:]:
        fields = line.split()
        if not fields[1].endswith(f":{port:04X}"):
            continue
        ours = f"socket:[{fields[9]}]" in sockets and fields[1].startswith("0100007F:")
        if fields[3] == "0A":
            listeners.append(ours)
        elif (ours and peer is not None and fields[3] == "01"
              and fields[2] == f"0100007F:{peer:04X}"):
            connected = True
    return connected and listeners == [True]


def _windows_job(proc):
    """Confine our own child to a kill-on-close Job Object, including on desktop crash."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel.CreateJobObjectW(None, None))
    if not handle.value:
        raise ctypes.WinError(ctypes.get_last_error())
    # Windows x64 JOBOBJECT_EXTENDED_LIMIT_INFORMATION. The first two LARGE_INTEGERs
    # precede BasicLimitInformation.LimitFlags. The remaining fields stay zero.
    info = ctypes.create_string_buffer(144)
    struct.pack_into("<I", info, 16, 0x2000)  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if (not kernel.SetInformationJobObject(handle, 9, info, len(info))
            or not kernel.AssignProcessToJobObject(handle, ctypes.c_void_p(int(proc._handle)))):
        error = ctypes.WinError(ctypes.get_last_error())
        kernel.CloseHandle(handle)
        raise error
    return handle


def _chatml(messages, *, embedded=False):
    """Plain text only. Match the pinned template, including adjacent user premises."""
    if not messages or messages[0]["role"] != "system" or messages[-1]["role"] != "user":
        raise ValueError("Unsupported message order")
    turns = []
    for i, item in enumerate(messages):
        role, text = item["role"], item["content"]
        if (set(item) != {"role", "content"} or not isinstance(text, str) or "<|" in text
                or role not in (("system",) if i == 0 else ("user", "assistant"))):
            raise ValueError("Unsupported message")
        # In the pinned native template a separate user message keeps a prior
        # report distinct from the active question after a withheld draft.
        if not embedded and turns and role == turns[-1][0]:
            turns[-1][1] += "\n\n" + text
        else:
            turns.append([role, text])
    if not embedded:  # Ollama template. The embedded GGUF omits this padding.
        turns[0][1] += "\n\n"
    return "".join(f"<|im_start|>{role}\n{text}<|im_end|>\n" for role, text in turns) + "<|im_start|>assistant\n"


class _Frames:
    """Bound both SSE bytes and converted frames. Never retain raw prompt echoes."""
    def __init__(self, stream, metrics):
        self.stream = stream
        self.metrics = metrics
        self.remaining = 1024 * 1024

    def readline(self, size):
        while self.remaining:
            raw = self.stream.readline(self.remaining)
            if not raw:
                return b""
            self.remaining -= len(raw)
            if not self.remaining or not raw.endswith(b"\n"):
                raise ValueError("Invalid native frame length")
            line = raw.strip()
            if not line or line.startswith(b":"):
                continue
            if not line.startswith(b"data:"):
                raise ValueError("Invalid native event")
            event = json.loads(line[5:])
            if (not isinstance(event, dict) or event.get("error") or type(event.get("stop")) is not bool
                    or not isinstance(event.get("content"), str)):
                raise ValueError("Malformed native event")
            frame = dict(message=dict(content=event["content"]), done=event["stop"])
            if event["stop"]:
                stop, t = event.get("stop_type"), event.get("timings")
                if (event.get("truncated") is not False or stop not in ("word", "eos", "limit")
                        or event.get("id_slot") != 0 or not isinstance(t, dict)
                        or any(type(t.get(k)) is not int or not 0 <= t[k] <= 2048
                               for k in ("cache_n", "prompt_n", "predicted_n"))
                        or any(type(t.get(k)) not in (float, int) or not 0 <= t[k] <= 1e9
                               for k in ("prompt_ms", "predicted_ms"))):
                    raise ValueError("Invalid native termination or timings")
                frame.update(done_reason="length" if stop == "limit" else "stop",
                             eval_count=t["predicted_n"], eval_duration=round(t["predicted_ms"] * 1e6),
                             prompt_eval_count=t["prompt_n"], prompt_eval_duration=round(t["prompt_ms"] * 1e6))
                self.metrics.update(cache_n=t["cache_n"], native_stop=stop)
            out = json.dumps(frame).encode() + b"\n"
            if len(out) >= size:
                raise ValueError("Native response too large")
            return out


class NativeModel(LocalModel):
    """One serialized, resident CPU slot. Retain the desktop's prompt and output contracts."""
    native_rc = True
    foundation = True

    def _answer(self, message, context):
        if context.get("foundation") is True:
            from mia_foundation import answer
            return answer(self, message, context)
        # Preserve the isolated file task and non-conversation health checks.
        return super()._answer(message, context)

    def __init__(self, binary, gguf, *, startup_timeout=60, verify=None):
        super().__init__(MODEL, context_size=2048, cpu_threads=4, num_batch=512, gpu_layers=0,
                         stream=True, ordinary_prompt=True, api_port=1)
        if not math.isfinite(startup_timeout) or not 0 < startup_timeout <= 180:
            raise ValueError("Invalid startup timeout")
        self.binary, self.gguf = Path(binary).absolute(), Path(gguf).absolute()
        self._verify = verify
        self._timeout = startup_timeout
        self._lock = RLock()
        self._stopping = Event()
        self._closed = False
        self.cancel_event = Event()
        self.answer_cancelled = self.is_set
        self.proc = self._job = self._key = None
        self.startup_progress = lambda text: None
        self._stats = dict(starts=0, requests=0, startup_s=None, failure=None, headroom_bytes=None)
        self.verification_failed = False

    def is_set(self):
        """Cancellation source for the interruptible reader, including window close."""
        cancel = self.cancel_event
        return self._closed or self._stopping.is_set() or (cancel is not None and cancel.is_set())

    def owned(self, peer=None):
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return False
        try:
            check = _windows_owns if sys.platform == "win32" else _linux_owns
            return check(proc.pid, self.api_port, peer) and proc.poll() is None
        except (OSError, ValueError, IndexError, struct.error):
            return False

    def diagnostics(self):
        proc = self.proc
        return dict(self._stats, engine="llama.cpp b13171", model=MODEL, owned=self.owned(),
                    verification_failed=self.verification_failed,
                    pid=proc.pid if proc else None, options=dict(_OPTIONS), kv="f16", slots=1,
                    repack=False, mmap=True, gpu_layers_requested=0)

    def _retire(self):
        # Only signal the child process handle we created. Never signal by listener PID.
        proc = self.proc
        if self._job is not None:
            ctypes.windll.kernel32.CloseHandle(self._job)
            self._job = None
        if proc is not None:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2)
        self.proc = self._key = self._previous_prefix = None

    def stop(self):
        self._stopping.set()
        with self._lock:
            self._retire()
            self._stopping.clear()

    def request_close(self):
        """Signal immediately from the UI. The worker owns process cleanup."""
        self._closed = True
        self._stopping.set()

    def close(self):
        self.request_close()
        self.stop()

    def _memory_ok(self, resident):
        snapshot = device_status(include_commit=True)
        if sys.platform == "win32":
            snapshot.setdefault("available_commit_bytes", None)
        free = memory_headroom(snapshot)
        self._stats["headroom_bytes"] = free
        # Hosted measurements peaked near 2.8 GiB. Keep a separate 0.8 GiB
        # reserve and never charge already-resident model pages twice.
        return free is not None and free >= (0.8 if resident else 3.6) * GIB

    def _launch(self):
        with socket.socket() as sock:
            sock.bind((_HOST, 0))
            self.api_port = sock.getsockname()[1]
        self._key = secrets.token_hex(32)
        # b13171 reads LLAMA_API_KEY. A child-only environment avoids both a
        # credential on the command line and stale key files after a power loss.
        env = {k: v for k, v in os.environ.items() if k.upper() in
               {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LOCALAPPDATA", "USERPROFILE"}}
        env.update(LLAMA_API_KEY=self._key, OMP_NUM_THREADS="4")
        if sys.platform == "linux":
            env["LD_LIBRARY_PATH"] = str(self.binary.parent)
        elif sys.platform != "win32" or struct.calcsize("P") != 8:
            raise OSError("Unsupported native runtime platform")
        args = [self.binary, "-m", self.gguf, "--host", _HOST, "--port", str(self.api_port),
                "-np", "1", "-ngl", "0", "-t", "4", "-tb", "4", "-c", "2048", "-b", "512", "-ub", "512",
                "-ctk", "f16", "-ctv", "f16", "-fa", "on", "--load-mode", "mmap", "--no-repack",
                "--cache-ram", "0", "--no-context-shift", "--no-warmup", "--offline", "--no-webui",
                "--no-slots", "--cors-origins", "localhost", "--log-disable"]
        self.proc = subprocess.Popen(args, cwd=self.binary.parent, env=env, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self._stats["starts"] += 1
        if sys.platform == "win32":
            self._job = _windows_job(self.proc)

    @contextmanager
    def _http(self, path, deadline, body=None, *, authenticated=True):
        remaining = check_interruption(self, deadline)
        with closing(HTTPConnection(_HOST, self.api_port, timeout=min(2, remaining))) as connection:
            connection.connect()
            sock = connection.sock
            peer = sock.getsockname()[1]
            # Verify the connected peer, not just the port observed before connect.
            # An accept thread can briefly trail the handshake on loopback.
            for _ in range(10):
                if self.owned(peer):
                    break
                check_interruption(self, deadline)
                sleep(.01)
            else:
                raise ConnectionError("Native listener ownership lost")
            check_interruption(self, deadline)
            headers = {"Content-Type": "application/json", "Connection": "close"}
            if authenticated:
                headers["Authorization"] = "Bearer " + self._key
            method = "POST" if body is not None else "GET"
            if path == "/completion":
                self._stats["requests"] += 1
            connection.request(method, path, body, headers)
            sock.setblocking(False)
            with HTTPResponse(InterruptibleReader(sock, self, deadline), method=method) as response:
                response.begin()
                yield response
            check_interruption(self, deadline)

    def _ready(self, deadline, *, starting):
        if not self.owned():
            return False
        with self._http("/health", deadline) as response:
            if response.status != 200 or json.loads(response.read(4096)).get("status") != "ok":
                return False
        if starting:
            # /health is intentionally public. Confirm the binary actually enforces
            # the generated credential before sending any private text.
            for authenticated, expected in ((False, 401), (True, 200)):
                with self._http("/props", deadline, authenticated=authenticated) as response:
                    if response.status != expected:
                        raise RuntimeNotReady("startup_failed")
        return True

    def _check_listener(self, deadline, *, starting):
        # A local socket can disappear between ownership and the first health
        # handshake. Retry only connection setup, on the same child and clock.
        for attempt in range(3):
            check_interruption(self, deadline)
            try:
                return self._ready(deadline, starting=starting)
            except (ConnectionRefusedError, ConnectionResetError, ConnectionAbortedError):
                if attempt == 2 or self.proc is None or self.proc.poll() is not None:
                    raise
                sleep(.08)

    def ensure_ready(self):
        """One bounded start at most. A lost generation is never resubmitted."""
        with self._lock:
            if self._closed:
                return "startup_failed"
            start = monotonic()
            deadline = start + self._timeout
            check_interruption(self, deadline)
            self._stats["failure"] = None
            try:
                resident = self.owned()
                if not resident:
                    self._retire()
                    # A managed verification reads the entire 2.5 GB model.
                    # Avoid repeating that I/O while a cold start is impossible.
                    # Always sample again after hashing, immediately before spawn.
                    if self._verify is not None and not self._memory_ok(False):
                        raise RuntimeNotReady("memory_exhausted")
                    self.startup_progress("Verifying local Qwen model and engine…")
                    self.verification_failed = False
                    try:
                        if not self.gguf.is_file():
                            raise RuntimeNotReady("missing_model")
                        if not self.binary.is_file() or (self._verify and self._verify(self.binary, self.gguf) is False):
                            raise RuntimeNotReady("startup_failed")
                    except AnswerCancelled:
                        raise
                    except Exception as exc:
                        if self.is_set():
                            raise AnswerCancelled() from exc
                        self.verification_failed = True
                        raise
                    check_interruption(self, deadline)
                if not self._memory_ok(resident):
                    raise RuntimeNotReady("memory_exhausted")
                check_interruption(self, deadline)
                if resident:
                    if self._check_listener(min(deadline, monotonic() + 2), starting=False):
                        return "ready"
                    raise RuntimeNotReady("startup_failed")
                self.startup_progress("Loading local Qwen and checking the connection…")
                self._launch()
                while self.proc.poll() is None:
                    check_interruption(self, deadline)
                    if self._check_listener(deadline, starting=True):
                        self._stats["startup_s"] = round(monotonic() - start, 4)
                        return "ready"
                    sleep(.05)
                raise RuntimeNotReady("startup_failed")
            except AnswerCancelled:
                if not resident:
                    self._retire()
                raise
            except Exception as err:
                self._retire()
                failure = err.kind if isinstance(err, RuntimeNotReady) else "startup_failed"
                self._stats["failure"] = failure
                return "missing_model" if failure == "missing_model" else "startup_failed"

    def _require_ready(self):
        # After a failed integrity check only an explicit Retry may recheck
        # this installation. Ordinary turns must not keep hashing a bad cache.
        if self.verification_failed or self.ensure_ready() != "ready":
            raise RuntimeNotReady(self._stats["failure"] or "startup_failed")

    def preload(self, *, options=None):
        if options is not None and options != _OPTIONS:
            raise ValueError("Unsupported native configuration")
        with self._acquire_engine():
            started = monotonic()
            self._require_ready()
            return round((monotonic() - started) * 1e9)

    @contextmanager
    def _connect(self, request, timeout):
        payload = json.loads(request.data)
        opts = payload["options"]
        repair = payload.get("format") == "json" and payload.get("stream") is False
        if (self.model != MODEL or payload["model"] != MODEL or self.request_policy is not None
                or any(opts.get(k) != v for k, v in _OPTIONS.items())
                or type(opts.get("num_predict")) is not int or not 1 <= opts["num_predict"] <= 512
                or (not repair and payload["stream"] is not True)):
            raise ValueError("Unsupported native request")
        messages = payload["messages"]
        simple = payload.get("foundation") is True
        prompt = _chatml(messages, embedded=True) if simple else _chatml(messages)
        body = dict(prompt=prompt, stream=True, cache_prompt=True, id_slot=0,
                    n_predict=opts["num_predict"], temperature=opts["temperature"], seed=opts.get("seed", 42),
                    repeat_penalty=1, top_k=20, top_p=.8, min_p=0, stop=["<|im_start|>", "<|im_end|>"])
        if repair:
            body["json_schema"] = dict(type="object", properties=dict(corrected=dict(type="string")),
                                       required=["corrected"], additionalProperties=False)
        encoded = json.dumps(body, ensure_ascii=False).encode()
        if len(encoded) > 1024 * 1024:
            raise ValueError("Native request too large")
        with self._lock:
            self._require_ready()
            deadline = getattr(request, "stream_budget", StreamBudget(timeout, min(55, timeout), 30))
            deadline.start()
            try:
                # Byte length is a conservative upper bound for this vocabulary.
                # Use the running model's tokenizer before risking overflow. Never
                # crop user facts, active restrictions or the current request.
                metrics = {} if repair else self.dispatch
                limit = 2048 - body["n_predict"]
                if len(prompt.encode())+1 > limit:
                    def count(text):
                        query = json.dumps(dict(content=text, add_special=True, parse_special=True)).encode()
                        with self._http("/tokenize", deadline, query) as response:
                            if response.status != 200:
                                raise InferenceFailure("invalid_response")
                            tokens = json.loads(response.read(1<<20)).get("tokens")
                            if not isinstance(tokens, list) or not tokens:
                                raise InferenceFailure("invalid_response")
                            return len(tokens)
                    used = count(prompt)
                    if simple and used > limit:
                        # Only discard older unverified drafts, retaining the
                        # most recent wording for immediate editing requests.
                        shorter = [m for i,m in enumerate(messages)
                                   if m["role"] != "assistant" or i >= len(messages)-2]
                        if len(shorter) < len(messages):
                            prompt = _chatml(shorter, embedded=True)
                            used = count(prompt)
                            body["prompt"] = prompt
                            encoded = json.dumps(body, ensure_ascii=False).encode()
                            metrics.update(older_drafts_removed=len(messages)-len(shorter))
                    metrics["tokenized_input"] = used
                    if used > limit:
                        raise InferenceFailure("context_limit" if simple else "invalid_response")
                metrics.update(backend="llama.cpp", request_bytes=len(encoded), chatml_bytes=len(prompt.encode()))
                with self._http("/completion", deadline, encoded) as response:
                    if response.status != 200:
                        raise InferenceFailure("invalid_response")
                    yield _Frames(response, metrics)
            except AnswerCancelled:
                raise
            except (OSError, HTTPException, ValueError) as exc:
                if self.is_set():
                    raise AnswerCancelled() from exc
                if self.proc is not None and self.proc.poll() is not None:
                    self._retire()
                    raise InferenceFailure("engine_crashed") from exc
                if isinstance(exc, (TimeoutError, HTTPException, OSError)):
                    self._retire()
                raise

    def _read_chat(self, request, timeout, limit):
        # Preserve the existing transcript correction parser and review gate.
        with self._open_chat(request, timeout) as stream:
            data = read_chat_stream(stream, limit, lambda _: None, self.is_set)
            if data["done_reason"] != "stop":
                raise ValueError("Incomplete transcript correction")
            return json.dumps(data).encode()
