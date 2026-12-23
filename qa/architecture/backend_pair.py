"""Isolated Linux CPU control. No downloads, no writes to the real Ollama home.

Pass existing paths for the model store, Ollama 0.15.6 installation root,
llama.cpp b13171 directory and evidence directory. Run only against trusted,
already verified runtimes. Both engines load the same verified GGUF, receive
identical raw UTF-8 ChatML, greedy sampling, one slot, two or four threads, 2K KV.
Cold includes startup and model loading. Only the GGUF receives DONTNEED.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import tempfile
from urllib.error import HTTPError
import time
from urllib.request import build_opener, ProxyHandler, Request

MODEL = "qwen3:4b-instruct-2507-q4_K_M"
MANIFEST = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
GGUF = "85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9"
NATIVE_ARCHIVE = "9dfd06783e12d2d03db426fa77497f380acea847b8b3ce1c24b9d6b11b401e9b"
OLLAMA_ARCHIVE = "273a4ee80c7837c586922b0814350acbd893014e1be8f139503b5178f0111453"
QUESTIONS = [
    ("en", "My bus ticket costs $17 and I hand over $25. How much change do I get?"),
    ("es", "Guardé 24 clavos en tres cajas iguales. Si pierdo una caja, ¿cuántos clavos me quedan?"),
    ("en", "My meeting starts at 16:20. The walk takes 25 minutes. When must I leave to arrive ten minutes early?"),
    ("es", "Una bicicleta está a la venta por 90 dólares con un descuento del 20 %. ¿Cuánto pago si no hay impuestos?"),
]
LAB = [
    [
        ("en", "We moved supper from 7:10 p.m. to 7:40 p.m. The casserole needs 45 minutes. When should I put it in the hot oven?"),
        ("es", "Puse cinco pilas nuevas en una bolsa y tres usadas en otra. Perdí la bolsa de las usadas. ¿Cuántas pilas nuevas tengo?"),
        ("en", "A blue mug and a green mug are both empty. I poured tea into one of them. Which mug contains the tea?"),
        ("es", "El piso está mojado, pero ya cerré la ventana. ¿Eso demuestra que llovió?"),
        ("en", "Half of 36 chairs went outside. Then we brought six back in. How many are outside now?"),
        ("es", "La receta pedía un litro de agua. La reduje a la mitad y ya añadí 300 mililitros. ¿Cuánto falta?"),
        ("en", "What could I say to a friend who just missed a job interview and feels embarrassed?"),
    ],
    [
        ("es", "El tren llega a las 18:15, pero lleva veinticinco minutos de retraso. ¿A qué hora lo espero?"),
        ("en", "I said 14 boxes earlier. That was wrong, I only have 12. Each holds five cups and two cups broke. How many are intact?"),
        ("es", "Voy a una reunión sin conocer a nadie. ¿Qué pregunta amable puedo hacer para romper el hielo?"),
        ("en", "My bicycle tire was flat when I woke up. Does that prove somebody tampered with it?"),
        ("es", "Una excursión admite veinte personas. Quince adultos van con seis niños. Todos necesitan cupo. ¿Caben?"),
        ("en", "The bakery closes at 5 p.m. I can get there at 4:50, but the queue takes 20 minutes. Can I finish before closing?"),
        ("es", "Hoy dejé una nota en uno de mis bolsillos. ¿Me dices en cuál está?"),
    ],
]
PREFIX = ("<|im_start|>system\nYou are MIA, a warm, practical local companion. "
          "Reply in the user's language. Answer directly in one sentence unless more is needed."
          "<|im_end|>\n<|im_start|>user\n")
SUFFIX = "<|im_end|>\n<|im_start|>assistant\n"
OPENER = build_opener(ProxyHandler({}))
CLOCK = time.perf_counter
CGROUP = Path("/sys/fs/cgroup")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return path.read_text(encoding="utf-8", errors="replace")


def json_get(url, timeout=3):
    with OPENER.open(url, timeout=timeout) as stream:
        return json.load(stream)


def verify(store):
    manifest = store/"manifests/registry.ollama.ai/library/qwen3/4b-instruct-2507-q4_K_M"
    if sha(manifest) != MANIFEST:
        raise ValueError("Unexpected manifest")
    inv = json.loads(read(manifest))
    for layer in inv["layers"]+[inv["config"]]:
        digest = layer["digest"].removeprefix("sha256:")
        file = store/"blobs"/("sha256-"+digest)
        if file.stat().st_size != layer["size"] or sha(file) != digest:
            raise ValueError("Unexpected blob")
    if not any(r["digest"] == "sha256:"+GGUF for r in inv["layers"]):
        raise ValueError("Missing GGUF")
    return store/"blobs"/("sha256-"+GGUF)


def group_rss_kib(pid):
    # A new session ensures the group belongs to this one test server.
    samples = {}
    for task in Path("/proc").iterdir():
        if not task.name.isdigit():
            continue
        try:
            if os.getpgid(int(task.name)) != pid:
                continue
            role = "server" if int(task.name) == pid else "worker"
            rss = next(int(line.split()[1]) for line in read(task/"status").splitlines()
                       if line.startswith("VmRSS:"))
            samples[role] = samples.get(role, 0) + rss
        except (OSError, StopIteration, ProcessLookupError):
            continue
    return samples


def run_case(engine, endpoint, question, lang, began, process, threads):
    raw = PREFIX+question+SUFFIX
    params = dict(temperature=0, seed=42, repeat_penalty=1.0, stop=["<|im_end|>", "<|im_start|>"])
    if engine == "ollama":
        body = dict(model=MODEL, prompt=raw, raw=True, stream=True, keep_alive="5m",
                    options=dict(**params, num_ctx=2048, num_batch=512, num_gpu=0,
                                 num_thread=threads, num_predict=128))
        path = "/api/generate"
    else:
        body = dict(**params, prompt=raw, stream=True, n_predict=128, cache_prompt=True)
        path = "/completion"
    req = Request(endpoint+path, data=json.dumps(body).encode(),
                  headers={"Content-Type": "application/json"})
    start = CLOCK()
    first, chunks, done = None, [], None
    try:
        response = OPENER.open(req, timeout=90)
    except HTTPError as exc:
        raise RuntimeError(exc.read(1024).decode(errors="replace")) from exc
    with response as stream:
        for b in stream:
            line = b.strip().removeprefix(b"data:").strip()
            if not line or line == b"[DONE]":
                continue
            event = json.loads(line)
            if "error" in event:
                raise ValueError(event["error"])
            text = event.get("response", event.get("content", ""))
            if text:
                if first is None:
                    first = CLOCK()
                chunks.append(text)
            if event.get("done") or event.get("stop"):
                done = event
                break
    end = CLOCK()
    if not done or not chunks:
        raise ValueError("No complete generation")
    if engine == "ollama":
        new, n = done["prompt_eval_count"], done["eval_count"]
        prompt_s, decode_s = done["prompt_eval_duration"]/1e9, done["eval_duration"]/1e9
        allocation = json_get(endpoint+"/api/ps")["models"][0]
        if allocation["digest"] != MANIFEST or allocation["size_vram"] != 0:
            raise ValueError("Unexpected runtime placement or identity")
        extra = dict(load_s=done["load_duration"]/1e9, stop=done["done_reason"],
                     allocated=allocation["size"], vram=allocation["size_vram"])
    else:
        tm = done["timings"]
        new, n = tm["prompt_n"], tm["predicted_n"]
        prompt_s, decode_s = tm["prompt_ms"]/1000, tm["predicted_ms"]/1000
        extra = dict(stop=done.get("stop_type"), cache_n=tm.get("cache_n"),
                     tokens_evaluated=done.get("tokens_evaluated"))
    return dict(engine=engine, language=lang, cold=began is not None, question=question,
                raw_sha256=hashlib.sha256(raw.encode()).hexdigest(), answer="".join(chunks),
                new_tokens=new, generated_tokens=n, prompt_s=prompt_s, decode_s=decode_s,
                prompt_tps=round(new/prompt_s, 3), decode_tps=round(n/decode_s, 3),
                first_s=round(first-(began or start), 4), total_s=round(end-(began or start), 4),
                request_s=round(end-start, 4), group_rss_kib=group_rss_kib(process.pid), **extra)


def arm(engine, store, gguf, binary, dest, work, threads, questions):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    addr = "127.0.0.1:"+str(port)
    endpoint = "http://"+addr
    env = dict(PATH=os.environ["PATH"], HOME=str(work), TMPDIR=str(work), OMP_NUM_THREADS=str(threads))
    if engine == "ollama":
        env.update(OLLAMA_HOST=addr, OLLAMA_MODELS=str(store), OLLAMA_NUM_PARALLEL="1",
                   OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_FLASH_ATTENTION="1",
                   OLLAMA_DEBUG="1", OLLAMA_NO_CLOUD="1", OLLAMA_VULKAN="0")
        command = [binary, "serve"]
        check = "/api/version"
    else:
        env.update(LD_LIBRARY_PATH=str(binary.parent))
        command = [binary, "-m", gguf, "--host", "127.0.0.1", "--port", str(port), "-ngl", "0",
                   "-np", "1", "-t", str(threads), "-tb", str(threads), "-c", "2048", "-b", "512", "-ub", "512",
                   "-fa", "on", "--no-warmup", "--cache-ram", "0"]
        if engine == "native-no-repack":
            command.append("--no-repack")
        check = "/health"
    logfile = work/(engine+".log")
    with logfile.open("wb") as out:
        began = CLOCK()
        proc = subprocess.Popen(command, env=env, start_new_session=True, stdout=out, stderr=out)
        try:
            while CLOCK()-began < 50:
                if proc.poll() is not None:
                    raise RuntimeError(read(logfile)[-800:])
                try:
                    status = json_get(endpoint+check, timeout=1)
                    break
                except OSError:
                    time.sleep(.04)
            else:
                raise TimeoutError("Local server not ready")
            ready = round(CLOCK()-began, 4)
            if engine == "ollama" and status.get("version") != "0.15.6":
                raise ValueError(status)
            for index, (lang, question) in enumerate(questions):
                row = run_case(engine, endpoint, question, lang, None if index else began, proc, threads)
                if engine == "ollama":
                    # API prompt_eval_count includes reused prefix tokens. Use
                    # the actual uncached count reported by the same runner.
                    hits = re.findall(r"prompt=(\d+) used=(\d+) remaining=(\d+)", read(logfile))
                    if len(hits) != index+1:
                        raise RuntimeError("Missing or extra cache counters")
                    total, used, new = map(int, hits[-1])
                    assert total == row["new_tokens"] == used + new
                    row.update(tokens_evaluated=total, new_tokens=new, cache_n=used,
                               prompt_tps=round(new/row["prompt_s"], 3))
                row["decode_after_first_tps"] = round((row["generated_tokens"]-1)/row["decode_s"], 3)
                row["server_ready_s"] = ready if not index else None
                with (dest/"runs.jsonl").open("a", encoding="utf8") as output:
                    output.write(json.dumps(row, ensure_ascii=False)+"\n")
                print(row, flush=True)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
            lines = [line for line in read(logfile).splitlines() if re.search(
                "build:|build=|build_info|loaded CPU backend|requires more|level=ERROR|13171|CPU :|loading cache slot|offloaded|n_threads|"
                "FlashAttention|inference compute|n_ctx |CPU_Mapped|n_ctx_slot|KV buffer|prompt eval time|eval time =|"
                "CPU model buffer|cache reusable|flash_attn|version=0.15.6", line) and
                not any(s in line for s in ("env=", "server config", "Public key", "ssh-"))]
            text = "\n".join(lines)+"\n"
            for path in (work, binary.parent.parent if engine == "ollama" else binary.parent, store):
                text = text.replace(str(path), "[local]")
            (dest/(engine+".txt")).write_text(text, encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("store", "ollama", "native", "dest"):
        parser.add_argument(name, type=lambda x: Path(x).resolve())
    parser.add_argument("--native-no-repack-only", action="store_true")
    parser.add_argument("--lab-block", type=int, choices=(0, 1))
    args = parser.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)
    if (args.dest/"runs.jsonl").exists():
        raise FileExistsError("Keep prior records. Use a fresh evidence directory.")
    binaries = {"ollama": args.ollama/"bin/ollama", "native": args.native/"llama-server"}
    if args.native_no_repack_only:
        binaries = {"native-no-repack": binaries["native"]}
    questions, threads = QUESTIONS, 2
    if args.lab_block is not None:
        questions, threads = LAB[args.lab_block], 4
        binaries = {"ollama": args.ollama/"bin/ollama", "native-no-repack": args.native/"llama-server"}
        if args.lab_block == 1:
            binaries = dict(reversed(binaries.items()))
    gguf = verify(args.store)
    version = subprocess.check_output([args.native/"llama-server", "--version"], stderr=subprocess.STDOUT,
                                      env=dict(LD_LIBRARY_PATH=str(args.native)), text=True)
    if "build 13171" not in version or "88405c1af" not in version:
        raise ValueError("Unexpected native runtime")
    libs = [args.native/"libllama-server-impl.so", args.native/"libllama.so"]
    def limit(field):
        path = CGROUP/field
        return read(path).strip() if path.is_file() else None
    data = dict(model=MODEL, verified_manifest=MANIFEST, verified_gguf=GGUF,
                native_version=version.strip(), native_libs={p.name:sha(p) for p in libs},
                measured_binary_sha256={n:sha(p) for n,p in binaries.items()},
                previously_verified_archive_sha256=dict(ollama=OLLAMA_ARCHIVE, native=NATIVE_ARCHIVE),
                host=next(line for line in read(Path("/proc/cpuinfo")).splitlines() if "model name" in line),
                cpu_max=limit("cpu.max"), memory_max=limit("memory.max"), logical_cpus=os.cpu_count(),
                prefix=PREFIX, suffix=SUFFIX, order=list(binaries), threads=threads, block=args.lab_block)
    (args.dest/"config.json").write_text(json.dumps(data, indent=2)+"\n")
    for name, binary in binaries.items():
        # Release only our verified file's clean read cache. A full hash read can
        # otherwise leave the cgroup too little free memory for the runner.
        with gguf.open("rb") as f:
            os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        with tempfile.TemporaryDirectory() as folder:
            arm(name, args.store, gguf, binary, args.dest, Path(folder), threads, questions)


if __name__ == "__main__":
    main()
