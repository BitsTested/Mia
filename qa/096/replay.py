"""Replay the observed token load using synthetic profile data, no injected answer.
Use an empty dedicated Ollama on port 19365, debug log in $M/server.log.
Run once per version under its source directory on PYTHONPATH.
"""

import json
import os
from pathlib import Path
from contextlib import closing
import re
from tempfile import TemporaryDirectory
import time
import urllib.request
import runpy

fixture = runpy.run_path(
    str(
        Path(__file__).resolve().parents[2]
        / "docs/roadmaps/evidence/095-ally-correction/review/request-audit.py.txt"
    )
)
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_acceleration import AllyRequestPolicy, CPU_FALLBACK, Z2_A
from mia_runtime_probe import PINNED_DIGEST
import sys
from threading import Event

m = Path(os.environ["M"])
model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True, api_port=19365)
model.cancel_event = Event()
model.runner_options = CPU_FALLBACK.copy()


def api(method):
    return json.load(urllib.request.urlopen("http://127.0.0.1:19365/api/" + method, timeout=4))


def observe():
    r, t = fixture["sample"]()
    r.update(engine_cpu_slots=2, runner_threads=2)
    if not api("ps")["models"]:
        r.update(
            available_ram_bytes=4047654912,
            resident_models_count=0,
            allocation={"placement": "not_loaded"},
            backend=None,
        )
    return r, t


model.request_policy = AllyRequestPolicy(
    dict(device=Z2_A, operating_system="Windows", logical_cpus=8), observe, lambda x: None
)
log = m / "server.log"
connect = model._connect
rows = []
key = sys.argv[1]


def wrap(req, timeout):
    p = json.loads(req.data)
    row["options"] = p["options"]
    return connect(req, timeout)


model._connect = wrap
assert (
    api("version")["version"] == "0.15.6"
    and api("tags")["models"][0]["digest"] == PINNED_DIGEST
    and not api("ps")["models"]
)
with (
    TemporaryDirectory() as folder,
    closing(DesktopSession(Path(folder) / "test.db", model=model, speech=object())) as ui,
):
    # Extra benign text in the synthetic preference makes the published
    # English second turn 1,974 tokens with the original preceding answer.
    fixture["facts"][1] += " blue" * 99
    fixture["seed"](ui)
    ui.mind.clear_context()
    for q in [
        "I like quiet places.",
        "Could you help me choose a color for a poster about a music festival?",
    ]:
        row = {"question": q}
        off = log.stat().st_size
        start = time.monotonic()
        ans = ui.respond(q, lambda x: None, voice_language="en")
        elapsed = time.monotonic() - start
        lines = log.read_bytes()[off:]
        row.update(
            seconds=round(elapsed, 3),
            answer=ans["text"],
            outcome=ui.mind.turn_outcome,
            cache=re.findall(
                r"loading cache slot.*?prompt=(\d+) used=(\d+) remaining=(\d+)",
                lines.decode(errors="replace"),
            ),
            allocation=[(x["size"], x["size_vram"], x["context_length"]) for x in api("ps")["models"]],
            metrics={
                k: model.last_metrics.get(k)
                for k in (
                    "context_scope",
                    "route_reason",
                    "prompt_input_bytes",
                    "prompt_content_bytes",
                    "prompt_eval_count",
                    "eval_count",
                    "wall_seconds",
                    "http_first_text_seconds",
                    "effective_options",
                    "transport_stage",
                )
            },
        )
        rows.append(row)
        (m / (key + ".json")).write_text(json.dumps(rows, indent=2))
        print(row, flush=True)
