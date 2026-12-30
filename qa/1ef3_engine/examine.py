"""Paired CPU examination for the integrated adapter and isolated native server.

Use one verified model blob. Supply separately started loopback runtimes. No
installation, private data, automatic retries, or production transport changes.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, NoRedirect
from mia_output_contract import rejection_reason
from mia_runtime import model_allocation
from mia_runtime_probe import PINNED_TAG
from tools.acquire_pinned_model import verify_inventory
from evaluate_model import local_runtime_json
from evaluate_context import restrict_network

CASES = (
    ("en", "fixed_load", "How does widening the lifting piston on an ideal hydraulic jack change the effort and input travel when the piston pushing on the fluid and the weight being raised stay the same?"),
    ("es", "fixed_input", "¿Cómo cambia la fuerza de salida de una prensa hidráulica ideal si se reduce el área del émbolo de salida y se mantienen iguales la fuerza aplicada y el área del émbolo de entrada?"),
    ("en", "rigid_sealed", "Why does the internal pressure change when a sealed, rigid vessel containing air cools? What can we tell about the outside pressure?"),
    ("es", "flexible_sealed", "¿Qué ocurre al enfriarse un recipiente flexible sellado que contiene gas y empieza con presión interior superior a la exterior? ¿Tiene que hundirse de inmediato?"),
)


class CaptureModel(LocalModel):
    capture_only = False

    def _connect(self, request, timeout):
        self.sent = json.loads(request.data)
        if self.capture_only:
            raise ConnectionAbortedError("Offline capture of a synthetic QA request")
        return super()._connect(request, timeout)


def write(report, path):
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def examine_ollama(port, output, *, capture_only=False, threads=2, language=None, guarded=False):
    identity = None if capture_only else verify_inventory(port)
    if not capture_only and local_runtime_json("/api/ps", port=port)["models"]:
        raise ValueError("Expected an isolated, unloaded Ollama server")
    rows = []
    model = CaptureModel(PINNED_TAG, api_port=port, context_size=8192, cpu_threads=threads,
                         gpu_layers=0, scoped_prompt=True, native_chat=True,
                         stream=True, reusable_prefix=True, reasoning_guard=guarded)
    model.capture_only = capture_only
    with tempfile.TemporaryDirectory(prefix="mia-1ef3-") as directory:
        session = DesktopSession(Path(directory) / "qa.sqlite3", model=model, speech=object())
        try:
            cases = [case for case in CASES if language is None or case[0] == language]
            for index, (locale, name, prompt) in enumerate(cases):
                session.configure(locale, False, None)
                session.mind.clear_context()
                fragments = []
                model.on_text = fragments.append
                before = model.answer_calls
                started = perf_counter()
                answer = session.respond(prompt, lambda _: None)["text"]
                elapsed = perf_counter() - started
                allocation = None if capture_only else model_allocation(PINNED_TAG, local_runtime_json("/api/ps", port=port))
                row = {"case": name, "language": locale, "prompt": prompt,
                       "phase": "cold" if index == 0 else "warm", "answer": None if capture_only else answer,
                       "last_observed_http_text": fragments[-1] if fragments else None,
                       "wall_seconds": None if capture_only else elapsed,
                       "calls": 0 if capture_only else model.answer_calls - before,
                       "outcome": "payload_only" if capture_only else session.mind.state()["last_decision"]["outcome"],
                       "allocation": allocation,
                       "metrics": dict(model.last_metrics), "payload": model.sent}
                rows.append(row)
                write({"engine": "capture_only" if capture_only else "ollama", "identity": identity,
                       "threads": threads, "reasoning_guard": guarded, "rows": rows}, output)
                if not capture_only:
                    print(name, round(elapsed, 2), answer, flush=True)
                    if row["outcome"] not in ("generated_unverified", "output_rejected") or row["calls"] != 1 or allocation.get("placement") != "cpu":
                        raise RuntimeError("Integrated generation or CPU attribution failed. Partial report retained.")
            if any(row["outcome"] == "output_rejected" for row in rows):
                raise RuntimeError("The application rejected one or more responses. All observed rows retained.")
        finally:
            session.close()
            if not capture_only:
                local_runtime_json("/api/generate", port=port, data={"model": PINNED_TAG, "keep_alive": 0})


def native_completion(opener, port, payload):
    options = payload["options"]
    body = {"model": "pinned-qwen3", "messages": payload["messages"],
            "temperature": options["temperature"], "seed": options["seed"],
            "max_tokens": options["num_predict"], "top_k": 20, "top_p": .8,
            "repeat_penalty": 1, "presence_penalty": 0, "frequency_penalty": 0,
            "min_p": 0, "stop": ["<|im_start|>", "<|im_end|>"],
            "chat_template_kwargs": {"enable_thinking": False},
            "stream": True, "cache_prompt": True, "stream_options": {"include_usage": True}}
    request = Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"})
    started = perf_counter()
    fragments, timing, first, finish = [], {}, None, None
    with opener.open(request, timeout=240) as response:
        for line in response:
            if not line.startswith(b"data: "):
                continue
            data = line[6:].strip()
            if data == b"[DONE]":
                break
            event = json.loads(data)
            if event.get("error"):
                raise ValueError("Native runtime emitted an error")
            timing = event.get("timings") or timing
            for choice in event.get("choices", ()):
                content = choice.get("delta", {}).get("content")
                if content:
                    if first is None:
                        first = perf_counter() - started
                    fragments.append(content)
                finish = choice.get("finish_reason") or finish
    answer = "".join(fragments).strip()
    if not answer or finish is None:
        raise ValueError("Native response did not complete")
    return answer, {"wall_seconds": perf_counter() - started, "first_text_seconds": first,
                    "timings": timing, "finish_reason": finish}


def examine_native(port, source, output):
    baseline = json.loads(source.read_text(encoding="utf-8"))
    verify = baseline["rows"]
    if len(verify) != len(CASES):
        raise ValueError("Complete the integrated request capture first")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    rows = []
    for row, (_, name, prompt) in zip(verify, CASES, strict=True):
        if row["case"] != name or row["prompt"] != prompt:
            raise ValueError("Request capture does not match this examination")
        answer, metrics = native_completion(opener, port, row["payload"])
        rows.append({"case": name, "language": row["language"],
                     "phase": "first_after_startup" if not rows else "warm",
                     "answer": answer, "calls": 1, "metrics": metrics,
                     "output_rejection": rejection_reason(answer, prompt, metrics["finish_reason"])})
        write({"engine": "native llama.cpp", "rows": rows}, output)
        print(name, round(metrics["wall_seconds"], 2), answer, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--native-from", type=Path, help="Saved Ollama examination, including request payloads")
    parser.add_argument("--capture-only", action="store_true", help="Collect synthetic request payloads without inference")
    parser.add_argument("--threads", type=int, choices=(2, 4), default=2)
    parser.add_argument("--language", choices=("en", "es"), help="Examine one language on a fresh runner")
    parser.add_argument("--guarded", action="store_true", help="Use the existing scoped reasoning experiment")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535 or args.port == 11434:
        parser.error("choose an isolated loopback port")
    if args.output.exists():
        parser.error("choose a new report path")
    sys.addaudithook(restrict_network)
    if args.native_from:
        examine_native(args.port, args.native_from, args.output)
    else:
        examine_ollama(args.port, args.output, capture_only=args.capture_only, threads=args.threads,
                       language=args.language, guarded=args.guarded)


if __name__ == "__main__":
    main()
