"""Real desktop routing, SQLite, approved model and one dedicated CPU-only Ollama.
Supply test pressure readings at the policy boundary. Keep the actual model,
host and thread counts separate. Runs once per side, records all failures.
"""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
from urllib.request import build_opener, ProxyHandler, Request

HERE = Path(__file__).resolve().parent
PORT = 19365
OPENER = build_opener(ProxyHandler({}))


def api(route, body=None):
    req = Request(f"http://127.0.0.1:{PORT}/api/{route}", None if body is None else json.dumps(body).encode())
    with OPENER.open(req, timeout=10) as reply:
        return json.load(reply)


def host():
    mem = Path("/proc/meminfo").read_text().splitlines()
    return dict(
        host_cpu=next(
            s.split(":", 1)[1].strip()
            for s in Path("/proc/cpuinfo").read_text().splitlines()
            if s.startswith("model name")
        ),
        logical=os.cpu_count(),
        system=platform.system(),
        available_kib=int(next(s.split()[1] for s in mem if s.startswith("MemAvailable:"))),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("group", type=int, choices=range(14))
    p.add_argument("checkpoint")
    p.add_argument("output", type=Path)
    a = p.parse_args()
    sys.path.insert(0, str(a.source.resolve()))
    from mia_desktop_session import DesktopSession
    from mia_mind import LocalModel, DEFAULT_MODEL
    from mia_acceleration import AllyRequestPolicy, CPU_FALLBACK, Z2_A
    from mia_runtime_probe import PINNED_DIGEST

    bank = json.loads((HERE / "dialogues.json").read_text())
    assert len(bank) == 12 and all(len(g) == 12 for g in bank) and len({t[1] for g in bank for t in g}) == 144
    bank.extend(json.loads((HERE / "fresh.json").read_text()))
    assert len(bank) == 14 and all(len(g) == 12 for g in bank) and len({t[1] for g in bank for t in g}) == 168
    inv = api("tags")
    assert api("version")["version"] == "0.15.6" and not api("ps")["models"]
    assert [(x["name"], x["digest"]) for x in inv["models"]] == [(DEFAULT_MODEL, PINNED_DIGEST)]
    rows = []
    data = dict(
        version=(a.source / "MIA-VERSION.txt").read_text().strip(),
        source=a.checkpoint,
        group=a.group,
        model=DEFAULT_MODEL,
        digest=PINNED_DIGEST,
        runtime="0.15.6",
        scope="Linux CPU. Ally battery and headroom are policy fixtures. Actual runner sizes from ps.",
        gpu_activity=None,
        **host(),
        rows=rows,
    )

    def observe():
        models = api("ps")["models"]
        live = models[0] if models else {}
        return (
            dict(
                ollama_version="0.15.6",
                runtime_trial=True,
                runtime_verified_owned=True,
                requested_vulkan=True,
                owned_launch_vulkan_setting="1",
                radeon_vulkan_discovered=True,
                integrated_radeon_vulkan=True,
                external_power=False,
                battery_percent=66,
                devices_before_filtering=1,
                available_ram_bytes=1875775488 if models else 4047654912,
                available_commit_bytes=11078361088,
                os_visible_ram_bytes=10413916160,
                engine_cpu_slots=4,
                resident_models_count=len(models),
                backend="cpu",
                runner_threads=4,
                runner_batch=512,
                offloaded_layers=0,
                total_layers=37,
                allocation=dict(
                    digest=live.get("digest"),
                    model_bytes=live.get("size"),
                    placement="cpu" if models else "not_loaded",
                    gpu_bytes=live.get("size_vram"),
                    context_length=live.get("context_length"),
                ),
            ),
            inv,
        )

    model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True, api_port=PORT)
    model.cancel_event = Event()
    model.runner_options = CPU_FALLBACK.copy()
    model.request_policy = AllyRequestPolicy(
        dict(device=Z2_A, operating_system="Windows", logical_cpus=8), observe, lambda _: None
    )
    original = model._connect
    options = []

    def capture(request, timeout):
        options.append(json.loads(request.data)["options"])
        return original(request, timeout)

    model._connect = capture
    quiet = lambda *_: None
    with (
        TemporaryDirectory() as folder,
        closing(DesktopSession(Path(folder) / "trial.db", model=model, speech=object())) as ui,
    ):
        for f in (
            "My full name is Izzy S. Jones.",
            "My favorite music is jazz.",
            "My favorite color is red.",
            "I have a cat named Vega.",
            "I work in a library.",
            "I have a blue bike.",
        ):
            ui.respond("/remember " + f, quiet)
        assert not api("ps")["models"]
        for i, (lang, q, kind, criterion) in enumerate(bank[a.group]):
            if not i or (a.group < 10 and i % 4 == 0):
                ui.mind.clear_context()
            ui.configure(lang, False, None)
            before = api("ps")["models"]
            options.clear()
            calls = model.answer_calls
            start = time.perf_counter()
            try:
                answer = ui.respond(q, quiet)["text"]
                outcome = ui.mind.turn_outcome
            except Exception as exc:
                outcome = "exception:" + type(exc).__name__
                answer = ""
            seconds = round(time.perf_counter() - start, 3)
            n = model.answer_calls - calls
            m = model.last_metrics if n else {}
            info = api("ps")["models"]
            row = dict(
                id=12 * a.group + i + 1 + (60 if a.group >= 12 else 0),  # 145–204 are the SQLite bank
                language=lang,
                prompt=q,
                category=kind,
                criterion=criterion,
                seconds=seconds,
                calls=n,
                options=list(options),
                outcome=outcome,
                answer=answer,
                resident_before=bool(before),
                failure=model.last_transport_failure if n else None,
                allocations=[
                    {k: result.get(k) for k in ("size", "size_vram", "context_length")} for result in info
                ],
                available_host_kib_after=host()["available_kib"],
                metrics={
                    k: m[k]
                    for k in (
                        "http_first_text_seconds",
                        "load_duration",
                        "prompt_eval_count",
                        "prompt_eval_duration",
                        "eval_duration",
                        "eval_count",
                        "done_reason",
                        "route_reason",
                        "effective_options",
                        "context_scope",
                        "prompt_content_bytes",
                        "prompt_input_bytes",
                        "engine_gate_wait_seconds",
                        "transport_stage",
                        "request_build_ms",
                    )
                    if k in m
                },
            )
            rows.append(row)
            a.output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
            print("MIA096", json.dumps(row, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
