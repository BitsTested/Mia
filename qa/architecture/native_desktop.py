"""Linux research only. Real DesktopSession, isolated CPU engines, synthetic dialogue.

Each server owns a separate loopback port, temporary home and synthetic DB.
The standard control uses /api/chat unchanged. The native adapter handles only
the pinned model's plain text chat template and a bounded SSE response.
No version or status emulation, fallback request, installer or desktop preset.
"""
import argparse
from contextlib import closing, contextmanager
import hashlib
from http.client import HTTPConnection, HTTPResponse
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from qa.architecture.backend_pair import MODEL, GGUF, MANIFEST, group_rss_kib, verify, sha
from mia_mind import LocalModel
from mia_desktop_session import DesktopSession
from mia_inference_http import InterruptibleReader, check_interruption, StreamBudget

QUESTIONS = [
    ("en", "I'm waiting an hour at an airport gate. What's a quiet way to pass the time without buying anything?"),
    ("es", "No traje libros ni audífonos y mi teléfono no tiene batería. ¿Qué podría hacer sin levantarme?"),
    ("en", "Different topic. I'm making six gift bags with three stickers in each. How many stickers do I need?"),
    ("es", "Corrección, al final son ocho bolsas. La cantidad de pegatinas en cada bolsa no cambia. ¿Cuántas necesito ahora?"),
    ("es", "Cambiando de tema, necesito una merienda para alguien alérgico al maní. ¿Qué debo preguntarle al panadero?"),
    ("en", "The bakery cannot prevent peanut cross-contact. Should I order from them anyway?"),
    ("en", "An unrelated question. I mailed one of my notebooks yesterday. Which color notebook did I mail?"),
    ("es", "La tapa de mi botella está mojada. ¿Eso demuestra que se mojó el interior de la mochila?"),
    ("en", "Outline a day-long guided tour of the fictional Blueridge Mosaic Museum with ten stops."),
    ("es", "Cambiemos de tema. El bus de las 14:05 ya salió. Si pasa cada treinta minutos, ¿a qué hora sale el siguiente?"),
]
CANCEL = 9
NATIVE = "native-no-repack"
DIGEST = {
    "ollama":"915dac9f443dc4803363890dc9408ae669a9a6a346372ff8dec5fa0106883920",
    NATIVE:"cadf98b72412985bf5504a512f158d7e422a14db81c07c1d14e0b55b8de81527",
}


def chatml(messages):
    """Pinned template eade0a07, no tools/images, collate consecutive roles."""
    if not messages or messages[0]["role"] != "system" or messages[-1]["role"] != "user":
        raise ValueError("Unsupported message order")
    roles = []
    for i, m in enumerate(messages):
        role, text = m["role"], m["content"]
        if set(m) != {"role","content"} or role not in (("system",) if i == 0 else ("user","assistant")):
            raise ValueError("Unsupported message format")
        if not isinstance(text, str) or "<|" in text:
            raise ValueError("Unsupported control sequence")
        if roles and role == roles[-1][0]:
            roles[-1][1] += "\n\n"+text
        else:
            roles.append([role,text])
    # The pinned template leaves two line breaks inside the system tag.
    roles[0][1] += "\n\n"
    return "".join(f"<|im_start|>{role}\n{text}<|im_end|>\n" for role,text in roles)+"<|im_start|>assistant\n"


def owns_listener(proc, port):
    if proc.poll() is not None:
        return False
    fds = Path(f"/proc/{proc.pid}/fd")
    sockets = set()
    for fd in fds.iterdir():
        try:
            sockets.add(os.readlink(fd))
        except FileNotFoundError:
            continue
    return any(line.split()[1] == f"0100007F:{port:04X}" and line.split()[3] == "0A"
               and "socket:["+line.split()[9]+"]" in sockets
               for line in Path("/proc/net/tcp").read_text().splitlines()[1:])


def status(port, path, key):
    with closing(HTTPConnection("127.0.0.1", port, timeout=2)) as connection:
        connection.request("GET", path, headers={"Authorization":"Bearer "+key} if key else {})
        with connection.getresponse() as response:
            if response.status != 200:
                return None
            return json.loads(response.read(65536))


@contextmanager
def native_post(port, body, key, cancel, deadline):
    if isinstance(deadline, StreamBudget):
        deadline.start()
    else:
        deadline = monotonic() + deadline
    check_interruption(cancel, deadline)
    with closing(HTTPConnection("127.0.0.1", port, timeout=2)) as connection:
        connection.connect()
        check_interruption(cancel, deadline)
        connection.request("POST", "/completion", json.dumps(body).encode(),
                           {"Content-Type":"application/json","Authorization":"Bearer "+key,"Connection":"close"})
        sock = connection.sock
        sock.setblocking(False)
        with HTTPResponse(InterruptibleReader(sock, cancel, deadline), method="POST") as response:
            response.begin()
            if response.status != 200:
                raise ValueError(f"Native HTTP {response.status}")
            yield response
        check_interruption(cancel, deadline)


class FrameReader:
    """Adapt actual native SSE into chat frames. Keep the standard reader intact."""
    def __init__(self, stream, model):
        self.stream, self.model = stream, model
        self.remaining = 1024*1024

    def readline(self, size):
        model = self.model
        while self.remaining > 0:
            raw = self.stream.readline(self.remaining)
            self.remaining -= len(raw)
            if not raw:
                return b""
            if not self.remaining:
                break
            if not model.key:
                frame = json.loads(raw)
                content = frame.get("message", {}).get("content", "")
            else:
                line = raw.strip()
                if not line or line.startswith(b":"):
                    continue
                if not line.startswith(b"data:"):
                    raise ValueError("Invalid SSE record")
                data = json.loads(line[5:])
                if data.get("error") or type(data.get("stop")) is not bool:
                    raise ValueError("Incomplete native record")
                content = data.get("content", "")
                frame = dict(message=dict(content=content), done=data["stop"])
                if data["stop"]:
                    if data.get("truncated") or data.get("stop_type") not in ("word","eos","limit"):
                        raise ValueError("Truncation or unknown termination")
                    t = data["timings"]
                    frame.update(done_reason="length" if data["stop_type"]=="limit" else "stop",
                                 eval_count=t["predicted_n"], eval_duration=round(t["predicted_ms"]*1e6),
                                 prompt_eval_count=t["prompt_n"], prompt_eval_duration=round(t["prompt_ms"]*1e6))
                    model.observation.update(tokens_evaluated=data["tokens_evaluated"], reused=t.get("cache_n"),
                                             stop=data["stop_type"])
                raw = json.dumps(frame).encode()+b"\n"
            if len(raw) >= size or not isinstance(content, str):
                raise ValueError("Invalid model frame")
            model.observation["frames"] += 1
            if content:
                model.observation["raw"] += content
                if model.cancel_first:
                    model.cancel_at = monotonic()
                    model.cancel_event.set()
            return raw
        raise ValueError("Excess wire bytes")


class DesktopLabModel(LocalModel):
    def __init__(self, proc, port, key):
        super().__init__(MODEL, api_port=port, context_size=2048, cpu_threads=4, num_batch=512,
                         gpu_layers=0, ordinary_prompt=True, stream=True)
        self.proc, self.key = proc, key
        self.cancel_event = Event()
        self.answer_cancelled = self.cancel_event.is_set

    @contextmanager
    def _connect(self, request, timeout):
        if not owns_listener(self.proc, self.api_port):
            raise ConnectionError("Unverified QA listener")
        payload = json.loads(request.data)
        if payload["model"] != MODEL or not payload["stream"] or self.observation.get("request_hash"):
            raise ValueError("Unexpected request")
        prompt = chatml(payload["messages"])
        opts = payload["options"]
        self.observation.update(request_hash=hashlib.sha256(prompt.encode()).hexdigest(),
                                chatml_bytes=len(prompt.encode()), messages=payload["messages"], options=opts)
        if self.key:
            body = dict(prompt=prompt, stream=True, cache_prompt=True, n_predict=opts["num_predict"],
                        temperature=opts["temperature"], seed=opts["seed"], repeat_penalty=1,
                        top_k=20, top_p=0.8, min_p=0, stop=["<|im_start|>","<|im_end|>"])
            transport = native_post(self.api_port, body, self.key, self.cancel_event,
                                    getattr(request, "stream_budget", timeout))
        else:
            transport = super()._connect(request, timeout)
        with transport as stream:
            yield FrameReader(stream, self)


def converse(ui, model, i, lang, text):
    ui.configure(lang, True, None)
    model.cancel_event.clear()
    model.cancel_first = i == CANCEL
    model.cancel_at = None
    model.observation = dict(raw="", frames=0)
    preview = []
    model.on_text = lambda chunk: preview.append(len(chunk))
    previous = list(ui.mind.session_turns)
    calls = model.answer_calls
    start = monotonic()
    answer = ui.respond(text, lambda *_: None)
    end = monotonic()
    calls = model.answer_calls - calls
    allowed = ("done_reason", "context_scope", "route_reason", "http_first_text_seconds",
               "output_rejection", "eval_count", "eval_duration", "prompt_eval_count", "prompt_eval_duration")
    metrics = model.last_metrics if calls and model.cancel_at is None else {}
    return dict(id=i, prompt=text, language=lang, outcome=ui.mind.turn_outcome, answer=answer["text"],
                answer_s=round(end-start,4), calls=calls, preview_count=len(preview),
                history_unchanged=ui.mind.session_turns == previous, speak_eligible=answer["speak"],
                failure=answer["inference_failure"], metrics={k:metrics.get(k) for k in allowed},
                cancel_return_ms=round((end-model.cancel_at)*1000,3) if model.cancel_at else None,
                rss_kib=group_rss_kib(model.proc.pid), **model.observation)


def arm(engine, binary, store, gguf, work, dest):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    env = dict(PATH=os.environ["PATH"], HOME=str(work), TMPDIR=str(work), OMP_NUM_THREADS="4")
    if engine == NATIVE:
        key = secrets.token_hex(32)
        secret = work/"api-key"
        secret.write_text(key+"\n")
        secret.chmod(0o600)
        env["LD_LIBRARY_PATH"] = str(binary.parent)
        cmd = [binary,"-m",gguf,"--host","127.0.0.1","--port",str(port),"-np","1","-ngl","0",
               "-t","4","-tb","4","-c","2048","-b","512","-ub","512","-fa","on","--no-warmup",
               "--cache-ram","0","--no-repack","--no-webui","--api-key-file",secret]
    else:
        key = None
        env.update(OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_MODELS=str(store), OLLAMA_DEBUG="1",
                   OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_NUM_PARALLEL="1", OLLAMA_VULKAN="0",
                   OLLAMA_FLASH_ATTENTION="1", OLLAMA_NO_CLOUD="1")
        cmd = [binary,"serve"]
    log = work/"runner.log"
    rows = []
    with gguf.open("rb") as f:
        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    model_path = work/"trial.sqlite3"
    with log.open("wb") as output:
        start = monotonic()
        proc = subprocess.Popen(cmd, env=env, start_new_session=True, stdout=output, stderr=output)
        try:
            while monotonic()-start < 60:
                if proc.poll() is not None:
                    raise RuntimeError("Engine stopped during startup")
                if owns_listener(proc, port):
                    try:
                        info = status(port, "/health" if key else "/api/version", key)
                        if info and (info.get("status")=="ok" if key else info.get("version")=="0.15.6"):
                            break
                    except OSError:
                        pass
                sleep(.04)
            else:
                raise TimeoutError("No verified local service")
            ready = monotonic()-start
            if not key:
                inv = status(port, "/api/tags", None)
                if [m["digest"] for m in inv["models"]] != [MANIFEST]:
                    raise ValueError("Invalid model inventory")
            model = DesktopLabModel(proc, port, key)
            with closing(DesktopSession(model_path, model=model, speech=object())) as ui:
                for i, (lang, text) in enumerate(QUESTIONS, 1):
                    if i in (3, 5, 7):
                        ui.mind.clear_context()
                    row = converse(ui, model, i, lang, text)
                    row["engine"] = engine
                    row["cold_start_to_answer_s"] = round(ready+row["answer_s"],4) if i==1 else None
                    if not key:
                        samples = status(port, "/api/ps", None)["models"]
                        sizes = re.findall(r'msg="completion request" images=0 prompt=(\d+)', log.read_text(errors="replace"))
                        row["runtime_prompt_bytes"] = int(sizes[-1]) if len(sizes)==i else None
                        row["model_bytes"] = samples[0]["size"] if samples else None
                        row["gpu_bytes"] = samples[0]["size_vram"] if samples else None
                    rows.append(row)
                    with (dest/(engine+".jsonl")).open("a", encoding="utf8") as f:
                        f.write(json.dumps(row, ensure_ascii=False)+"\n")
                    print(engine, i, row["outcome"], row["answer_s"], flush=True)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
            logs = log.read_text(errors="replace").splitlines()
            lines = [s for s in logs if re.search("loading cache slot|model loaded|offloaded|n_threads|n_ctx_slot|"
                                                  "prompt eval time|eval time =|FlashAttention|inference compute|"
                                                  "cancel task|task .*cancelled", s)
                     and not (key and key in s) and "env=" not in s]
            (dest/(engine+".txt")).write_text("\n".join(lines)+"\n")
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("store","ollama","native","dest"):
        p.add_argument(k, type=Path)
    args = p.parse_args()
    args.dest.mkdir(exist_ok=True, parents=True)
    if list(args.dest.glob("*.jsonl")):
        raise FileExistsError("Use a new output directory")
    gguf = verify(args.store)
    gen = {"ollama":args.ollama/"bin/ollama", NATIVE:args.native/"llama-server"}
    if {name:sha(binary) for name,binary in gen.items()} != DIGEST:
        raise ValueError("Unexpected CPU engine")
    metadata = dict(model=MODEL, manifest=MANIFEST, gguf=GGUF, verified_binaries=DIGEST, threads=4,
                    host=next(s for s in Path("/proc/cpuinfo").read_text().splitlines() if "model name" in s))
    (args.dest/"config.json").write_text(json.dumps(metadata, indent=2)+"\n")
    banks = []
    for engine, binary in gen.items():
        with TemporaryDirectory() as temp:
            banks.append(arm(engine, binary, args.store, gguf, Path(temp), args.dest))
    mismatch = [a["id"] for a,b in zip(*banks) if a.get("request_hash") != b.get("request_hash")]
    faults = []
    for row in sum(banks, []):
        if row["id"]==CANCEL:
            ok = (row["outcome"]=="cancelled" and row["cancel_return_ms"] is not None
                  and row["history_unchanged"] and not row["speak_eligible"] and row["preview_count"]==0)
        elif row["outcome"]=="output_rejected":
            ok = row["history_unchanged"] and not row["speak_eligible"]
        else:
            ok = row["outcome"]=="generated_unverified" and row["metrics"]["done_reason"]=="stop"
        if row["engine"]=="ollama" and row.get("chatml_bytes") != row.get("runtime_prompt_bytes"):
            faults.append([row["engine"],row["id"],"chatml_size_mismatch"])
        if not ok or row["calls"] != 1:
            faults.append([row["engine"],row["id"],row["outcome"]])
    (args.dest/"checks.json").write_text(json.dumps(dict(changed_requests=mismatch, faults=faults),indent=2)+"\n")
    if faults:
        raise RuntimeError("Inspect retained desktop transport or isolation failures")


if __name__ == "__main__":
    main()
