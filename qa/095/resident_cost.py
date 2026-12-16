"""Control for runner churn only. Never count a one-token probe as a reply.

Requires a dedicated, isolated engineering listener, idle at the start, with
only the pinned model. This is not a measurement of the handheld or GPU.
"""
import argparse
import json
from pathlib import Path
import re
import time
from urllib.request import build_opener, ProxyHandler, Request

from compare import TAG, PIN


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--isolated-port", type=int, required=True)
    cli.add_argument("--log", type=Path, required=True)
    cli.add_argument("output", type=Path)
    cli.add_argument("--compact", action="store_true", help="Use 4k and 2k where 8k is unsafe")
    a = cli.parse_args()
    if a.isolated_port == 11434:
        cli.error("Do not use a normal service")
    http = build_opener(ProxyHandler({}))

    def api(path, obj=None):
        req = Request(f"http://127.0.0.1:{a.isolated_port}/api/{path}",
                      json.dumps(obj).encode() if obj else None, {"Content-Type": "application/json"})
        with http.open(req, timeout=60) as file:
            return json.load(file)

    if (api("version")["version"] != "0.15.6" or api("ps")["models"]
            or [(m["name"],m["digest"]) for m in api("tags")["models"]] != [(TAG,PIN)]):
        raise ValueError("Expected isolated unloaded 0.15.6 with exact Qwen")
    report = dict(model=TAG, digest=PIN, version="0.15.6", purpose="one-token allocation only", arms={})
    large = 4096 if a.compact else 8192
    for arm, sizes in [("alternating", [large,large//2]*2), ("stable", [large]*4)]:
        if api("ps")["models"]:
            raise RuntimeError("Runner busy at arm start")
        report["arms"][arm] = []
        for size in sizes:
            offset = a.log.stat().st_size
            start = time.perf_counter()
            data = api("generate", dict(model=TAG, prompt="count from one", raw=True, stream=False,
                       keep_alive="5m", options=dict(num_predict=1, num_gpu=0, num_thread=2,
                                                   num_ctx=size, num_batch=512, seed=42)))
            elapsed = time.perf_counter() - start
            with a.log.open("rb") as log:
                log.seek(offset)
                info = log.read()
            model, = api("ps")["models"]
            assert model["digest"] == PIN and model["size_vram"] == 0
            sample = dict(requested=size, resident=model["context_length"], seconds=round(elapsed,4),
                          bytes=model["size"], vram=model["size_vram"], load_ns=data["load_duration"],
                          prompt_tokens=data.get("prompt_eval_count"), output_tokens=data["eval_count"],
                          offload=[s.decode() for s in re.findall(rb'offloaded \d+/\d+ layers to GPU',info)],
                          runner_starts=info.count(b'msg="starting runner"'))
            report["arms"][arm].append(sample)
            print(arm, sample, flush=True)
            a.output.write_text(json.dumps(report,indent=2)+"\n")
        api("generate", dict(model=TAG, keep_alive=0))
        for _ in range(100):
            if not api("ps")["models"]:
                break
            time.sleep(.1)


if __name__ == "__main__":
    main()
