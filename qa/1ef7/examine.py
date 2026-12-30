"""Matched compact/standalone examination using a local verified Ollama listener."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mia_acceleration import installed_digest
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, read_chat_stream
from mia_runtime import _local_json, model_allocation
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG

CASES = (
    ("en", "everyday", "How does a thermos keep a drink warm?"),
    ("es", "everyday", "¿Por qué una toalla mojada se seca más rápido al aire libre?"),
    ("es", "detailed", "Solo como conocimiento general, explica por qué aumenta la temperatura de ebullición cuando aumenta la presión sobre un líquido."),
)
RECALL_NAME = "Mila Santos Vega"


def run(port, output, threads, detailed, arm, case=None):
    if installed_digest(_local_json("tags", port)) != PINNED_DIGEST:
        raise ValueError("The isolated listener must report the pinned Qwen digest.")
    version = _local_json("version", port)["version"]
    if version != "0.15.6":
        raise ValueError("Expected Ollama 0.15.6.")
    report = {"runtime": version, "model_manifest_sha256": PINNED_DIGEST, "host": os.uname().machine,
              "cpu": next((line.partition(":")[2].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                           if line.startswith("model name")), None),
              "cpu_quota": Path("/sys/fs/cgroup/cpu.max").read_text().strip(), "threads": threads,
              "context": 8192, "gpu_layers": 0, "rows": [], "local": []}
    with TemporaryDirectory() as temp:
        model = LocalModel(PINNED_TAG, api_port=port, cpu_threads=threads, gpu_layers=0, stream=True)
        session = DesktopSession(Path(temp) / "synthetic.sqlite3", model=model, speech=object())
        try:
            for index, (language, name, prompt) in enumerate(CASES if detailed else CASES[:2]):
                if case is not None and index != case:
                    continue
                order = (False, True) if index % 2 == 0 else (True, False)
                for enabled in order if arm == "both" else (arm == "candidate",):
                    # Reset app context, keep the same server, and observe residency.
                    session.configure(language, False, None)
                    session.mind.clear_context()
                    model.standalone_prompt = enabled
                    before = model_allocation(PINNED_TAG, _local_json("ps", port))
                    start = perf_counter()
                    raw = {}
                    def capture(*args, **kwargs):
                        stream = read_chat_stream(*args, **kwargs)
                        raw.update(stream["message"])
                        return stream
                    with patch("mia_mind.read_chat_stream",side_effect=capture):
                        result = session.respond(prompt, lambda _status: None)
                    after = model_allocation(PINNED_TAG, _local_json("ps", port))
                    row = {"case": name, "language": language, "prompt": prompt, "candidate": enabled,
                           "reply_language": result["language"], "answer": result["text"],
                           "elapsed_ms": round((perf_counter()-start)*1000,3),
                           "outcome": session.mind.turn_outcome, "before": before, "after": after, "metrics": model.last_metrics}
                    if result["text"] != raw.get("content"):
                        row["uncommitted_response"] = raw.get("content")
                    report["rows"].append(row)
                    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
                    print(language,enabled,row["outcome"],row["elapsed_ms"],row["metrics"].get("context_scope"),flush=True)
                    if enabled and row["metrics"].get("context_scope") != "fresh_standalone":
                        raise RuntimeError("The configured treatment did not reach the standalone route.")
            for request in (f"Remember that my name is {RECALL_NAME}.", "What is my full name?", "¿Cómo me llamo?"):
                before = model.answer_calls
                result = session.respond(request, lambda _status: None)
                report["local"].append({"prompt": request,"answer":result["text"],"calls":model.answer_calls-before,
                                        "ms":session.voice_timings["reply_generation_ms"]})
        finally:
            session.close()
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, required=True, choices=range(11435,65535), metavar="ISOLATED_PORT")
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--detailed", action="store_true")
    p.add_argument("--arm",choices=("both","baseline","candidate"),default="both")
    p.add_argument("--case",type=int,choices=(0,1,2))
    p.add_argument("output", type=Path)
    a = p.parse_args()
    if a.output.exists():
        p.error("Use a fresh output file.")
    run(a.port, a.output, a.threads, a.detailed, a.arm,a.case)
