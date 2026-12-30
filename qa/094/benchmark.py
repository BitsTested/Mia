"""Run matched, synthetic conversations against a verified, isolated Ollama listener."""
import argparse
from contextlib import closing
import json
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source", type=Path)
parser.add_argument("checkpoint")
parser.add_argument("output", type=Path)
parser.add_argument("--mode", choices=("standard", "ordinary", "standalone", "lean", "scoped", "prefix"), default="ordinary")
parser.add_argument("--port", type=int, default=11597)
parser.add_argument("--threads", type=int, default=2, help="0 leaves thread selection to Ollama.")
parser.add_argument("--context", type=int, default=8192)
parser.add_argument("--batch", type=int)
parser.add_argument("--cases", type=Path, default=HERE / "cases.json")
parser.add_argument("--case", type=int, action="append", help="Use only these one-based case numbers.")
parser.add_argument("--seeded-report", type=Path, help="Replay completed earlier turns from this matched report.")
parser.add_argument("--turn", action="append", metavar="CASE:TURN", help="Measure only this turn after replaying its history.")
parser.add_argument("--cold", action="store_true")
parser.add_argument("--cache-log", type=Path)
args = parser.parse_args()
if bool(args.seeded_report) != bool(args.turn):
    parser.error("--seeded-report and --turn are used together.")
sys.path.insert(0, str(args.source.resolve()))

from mia_acceleration import installed_digest
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel
from mia_runtime import _local_json, model_allocation
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG


def write(report):
    staging = args.output.with_suffix(".tmp")
    staging.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    staging.replace(args.output)


def position():
    return args.cache_log.stat().st_size if args.cache_log else 0


def cache_since(offset):
    if not args.cache_log:
        return None
    with args.cache_log.open("rb") as log:
        log.seek(offset)
        rows = re.findall(rb"loading cache slot.*?prompt=(\d+) used=(\d+) remaining=(\d+)", log.read())
    if len(rows) == 1:
        total, retained, remaining = map(int, rows[0])
        return {"prompt": total, "retained": retained, "remaining": remaining}
    return None


def distribution(values):
    values = sorted(values)
    if values:
        return {"count": len(values), "median": round(median(values), 3),
                "p95": values[ceil(.95 * len(values)) - 1], "max": values[-1]}
    return {"count": 0}


def reported_memory():
    source = Path("/sys/fs/cgroup/memory.current")
    return int(source.read_text().strip()) if source.is_file() else None


def main():
    assert installed_digest(_local_json("tags", args.port)) == PINNED_DIGEST
    version = _local_json("version", args.port)["version"]
    assert version == "0.15.6"
    settings = {"ordinary": {"ordinary_prompt": True}, "standalone": {"standalone_prompt": True},
                "lean": {"lean_prompt": True}, "scoped": {"scoped_prompt": True},
                "prefix": {"scoped_prompt": True, "reusable_prefix": True}}
    model = LocalModel(PINNED_TAG, api_port=args.port, stream=True, context_size=args.context,
                       cpu_threads=args.threads or None, gpu_layers=0, num_batch=args.batch,
                       **settings.get(args.mode, {}))
    # Desktop cancellation support is enabled without scheduling any cancellation.
    if args.mode == "ordinary":
        model.cancel_event = Event()
    data = {"source": args.checkpoint, "mode": args.mode, "runtime": version, "model": PINNED_TAG,
            "digest": PINNED_DIGEST, "runner_options": model.runner_options,
            "host": next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                         if line.startswith("model name")),
            "cpu_quota": Path("/sys/fs/cgroup/cpu.max").read_text().strip(),
            "preset": "cold process or known unloaded model" if args.cold else "explicit no-generation preload",
            "rows": []}
    if not args.cold:
        started = perf_counter()
        data["preload_ns"] = model.preload()
        data["preload_wall_seconds"] = round(perf_counter() - started, 3)
    else:
        allocation = model_allocation(PINNED_TAG, _local_json("ps", args.port))
        if allocation["placement"] != "not_loaded":
            raise ValueError("Unload the previous model from the isolated listener before the cold comparison.")
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    selected = {tuple(map(int, entry.split(":"))) for entry in args.turn or ()}
    earlier = {}
    if args.seeded_report:
        history = json.loads(args.seeded_report.read_text(encoding="utf-8"))
        earlier = {(row["case"], row["turn"]): row for row in history["rows"]}
        data["replayed_history_source"] = history["source"]
    with TemporaryDirectory() as directory, closing(DesktopSession(
            Path(directory) / "synthetic.sqlite3", model=model, speech=object())) as session:
        model.on_text = lambda _: None
        for number, (language, *turns) in enumerate(cases, 1):
            if args.case and number not in args.case:
                continue
            session.configure(language, False, None)
            session.mind.clear_context()
            for step, question in enumerate(turns, 1):
                if selected:
                    if (number, step) not in selected:
                        continue
                    session.mind.clear_context()
                    for index in range(1, step):
                        prior = earlier[number, index]
                        if prior["outcome"] != "generated_unverified" or prior["prompt"] != turns[index - 1]:
                            raise ValueError("The supplied replay does not contain the completed matched exchange.")
                        session.mind.remember_turn(prior["prompt"], prior["answer"], "unverified")
                before = model_allocation(PINNED_TAG, _local_json("ps", args.port))
                count = model.answer_calls
                offset = position()
                started = perf_counter()
                result = session.respond(question, lambda _: None)
                seconds = round(perf_counter() - started, 3)
                calls = model.answer_calls - count
                row = {"case": number, "turn": step, "language": language, "prompt": question,
                       "answer": result["text"], "reply_language": result["language"],
                       "outcome": session.mind.turn_outcome, "reply_seconds": seconds,
                       "neural_calls": calls, "resident_before": before,
                       "resident_after": model_allocation(PINNED_TAG, _local_json("ps", args.port)),
                       "cgroup_memory_bytes_after": reported_memory(),
                       "first_audible_seconds": None}
                if calls:
                    row.update(metrics=model.last_metrics, cache=cache_since(offset),
                               failure=model.last_transport_failure)
                data["rows"].append(row)
                measured = data["rows"]
                data["neural"] = distribution([r["reply_seconds"] for r in measured if r["neural_calls"]])
                data["deterministic"] = distribution([r["reply_seconds"] for r in measured if not r["neural_calls"]])
                data["rejected_or_failed"] = sum(r["neural_calls"] and r["outcome"] != "generated_unverified" for r in measured)
                write(data)
                print(number, step, seconds, row["outcome"], row.get("metrics", {}).get("context_scope"), flush=True)


if __name__ == "__main__":
    main()
