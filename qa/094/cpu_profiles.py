"""Measure cold and warm CPU options against one isolated listener and model."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter, sleep
from urllib.request import ProxyHandler, Request, build_opener


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--port", type=int, default=11597)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--quantized", action="store_true", help="Examine the separate flash/q8 listener with the matched control.")
    parser.add_argument("--flash-off", action="store_true", help="Examine the separate f16 listener with flash attention disabled.")
    parser.add_argument("--micro", action="store_true", help="Use short synthetic literal-marker requests to measure allocation.")
    parser.add_argument("--allocation", action="store_true", help="Use one-token raw probes for allocation and dispatch only.")
    parser.add_argument("--control-only", action="store_true", help="Run the matched four-thread control only.")
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from mia_acceleration import installed_digest
    from mia_desktop_session import DesktopSession
    from mia_mind import LocalModel, literal_ack_request
    from mia_runtime import _local_json, model_allocation
    from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG

    assert _local_json("version", args.port)["version"] == "0.15.6"
    assert installed_digest(_local_json("tags", args.port)) == PINNED_DIGEST
    variants = [
        ("cpu4-8192", 4, 8192, 512), ("cpu8-8192", 8, 8192, 512),
        ("cpu-auto-8192", None, 8192, 512), ("cpu4-4096", 4, 4096, 512),
        ("cpu4-2048", 4, 2048, 512), ("cpu4-batch256", 4, 8192, 256),
    ]
    if args.allocation:
        # The eight-thread stress arm can starve even /api/ps on a
        # four-CPU host. Run every control before the oversubscribed arm.
        variants.sort(key=lambda spec: spec[1] == 8)
    if args.quantized or args.flash_off or args.control_only:
        variants = variants[:1]
    report = {"comparison": "isolated hosted CPU, equal prompts, cold load then warm follow-up",
              "runtime": "0.15.6", "digest": PINNED_DIGEST,
              "flash_and_q8_requested": args.quantized, "flash_off_requested": args.flash_off,
              "synthetic_literal_probes": args.micro, "raw_allocation_probes": args.allocation, "profiles": []}
    probes = (("cold", "en", "Hey MIA, how are you doing?"), ("warm", "es", "Hola MIA, ¿me oyes?"))
    if args.micro:
        probes = (("cold", "en", 'Reply only with "violet-731".'),
                  ("warm", "es", 'Responde solo con "azul-482".'))
        if any(literal_ack_request(prompt) is None for _, _, prompt in probes):
            raise ValueError("A synthetic probe fell outside the short literal request path.")
    opener = build_opener(ProxyHandler({}))
    generate = f"http://127.0.0.1:{args.port}/api/generate"

    def save():
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def allocation_probe(label, text, options, before):
        request = Request(generate, json.dumps({
            "model": PINNED_TAG, "prompt": text, "raw": True, "stream": False,
            "options": {**options, "num_predict": 1, "temperature": 0},
        }).encode(), {"Content-Type": "application/json"})
        started = perf_counter()
        try:
            with opener.open(request, timeout=45) as response:
                result = json.load(response)
            metrics = {key: result[key] for key in ("load_duration", "prompt_eval_count", "prompt_eval_duration",
                                                    "eval_count", "eval_duration", "total_duration")
                       if type(result.get(key)) is int}
            outcome = "completed" if result.get("done") is True else "invalid_response"
        except OSError as exc:
            outcome = "timed_out" if isinstance(getattr(exc, "reason", exc), TimeoutError) else "request_failed"
            metrics = {}
        return {"trial": label, "prompt": text, "wall_seconds": round(perf_counter() - started, 3),
                "outcome": outcome, "metrics": metrics, "before": before,
                "after": {"placement": "unknown"}}

    for name, threads, context, batch in variants:
        # This CLI is used only with the isolated engineering listener.
        request = Request(generate,
                          json.dumps({"model": PINNED_TAG, "keep_alive": 0}).encode(),
                          {"Content-Type": "application/json"})
        with opener.open(request, timeout=15) as response:
            assert json.load(response)["done"]
        deadline = perf_counter() + 15
        while model_allocation(PINNED_TAG, _local_json("ps", args.port))["placement"] != "not_loaded":
            if perf_counter() >= deadline:
                raise RuntimeError("The isolated listener did not release its model before the cold trial.")
            sleep(.1)
        offset = args.log.stat().st_size
        model = LocalModel(PINNED_TAG, api_port=args.port, cpu_threads=threads, context_size=context,
                           num_batch=batch, gpu_layers=0, ordinary_prompt=True, stream=True)
        model.cancel_event = Event()
        profile = {"name": name, "requests": model.runner_options, "turns": []}
        report["profiles"].append(profile)
        if args.allocation:
            for label, prompt in (("cold", "Number:"), ("warm", "Letter:")):
                before = model_allocation(PINNED_TAG, _local_json("ps", args.port))
                turn = allocation_probe(label, prompt, model.runner_options, before)
                profile["turns"].append(turn)
                # Keep the original timing and outcome even if the next
                # status request fails. Never replace a missing sample with
                # the previous placement or retry an inference.
                try:
                    turn["after"] = model_allocation(PINNED_TAG, _local_json("ps", args.port))
                except (OSError, ValueError) as error:
                    turn["status_error"] = type(error).__name__
                    save()
                    raise
                save()
                if turn["outcome"] != "completed":
                    break
        else:
            with TemporaryDirectory() as directory, closing(DesktopSession(
                    Path(directory) / "cpu-test.sqlite3", model=model, speech=object())) as session:
                for label, language, prompt in probes:
                    session.configure(language, False, None)
                    before = model_allocation(PINNED_TAG, _local_json("ps", args.port))
                    started = perf_counter()
                    result = session.respond(prompt, lambda _: None)
                    profile["turns"].append({"trial": label, "prompt": prompt, "answer": result["text"],
                                             "wall_seconds": round(perf_counter() - started, 3),
                                             "outcome": session.mind.turn_outcome, "metrics": model.last_metrics,
                                             "before": before, "after": model_allocation(PINNED_TAG, _local_json("ps", args.port))})
        with args.log.open("r", encoding="utf-8", errors="replace") as output:
            output.seek(offset)
            # Keep attribution lines only. Do not persist unrelated runtime
            # paths, network addresses, or environment from a debug log.
            excerpt = output.read()
            expressions = {
                "cpu_library": r"libggml-cpu-[A-Za-z0-9_-]+\.so",
                "offloaded_layers": r"offloaded \d+/\d+ layers to GPU",
                "kv_cache": r"K \((?:q8_0|q4_0|f16)\).+V \((?:q8_0|q4_0|f16)\)",
                "flash_attention": r'FlashAttention:(?:Auto|Enabled|Disabled)',
                "runner_threads": r"Threads:\d+",
            }
            profile["runner_evidence"] = {key: sorted(set(re.findall(pattern, excerpt)))
                                          for key, pattern in expressions.items()}
        save()
        print(name, [(row["wall_seconds"], row["outcome"]) for row in profile["turns"]], flush=True)


if __name__ == "__main__":
    main()
