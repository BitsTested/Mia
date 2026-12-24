"""Summarize complete historical panels from legacy-{0,1}/*.jsonl.

Run python -m qa.experience.legacy_report DIRECTORY [GRADES.json]. Grade the
published synthetic tasks by hand before applying strict completion checks.
Backend timings end when DesktopSession returns, before presentation or speech.
"""
from collections import Counter
import json
from pathlib import Path
import sys

from qa.experience.legacy import ARMS, BANK, GGUF, MEMORY
from qa.foundation.report import distribution

MEMORY_CATEGORIES = {case[0] for case in MEMORY}


def require(condition, item):
    if not condition:
        raise ValueError(f"Missing or mismatched evidence at {item}")


def read(root, arm, group):
    filename = root / f"legacy-{group}" / f"{arm}.jsonl"
    start, *rows, stop = map(json.loads, filename.read_bytes().splitlines())
    if arm=="candidate":
        commit,version=start["harness"],"b13171"
    else:
        _, commit, version = ARMS[arm]
    require((start["phase"], start["arm"], start["group"], start["source"], start["runtime"], start["gguf"])
            == ("start", arm, group, commit, version, GGUF), filename)
    require(stop["phase"] == "stop" and stop["remaining_processes"] == 0, filename)
    for i, (r, case) in enumerate(zip(rows, BANK[group] + MEMORY, strict=True), 1):
        require((r["phase"], r["index"], r["category"], r["input"], r["criterion"]) ==
                ("turn", i, *case), filename)
        r["id"] = f"{arm}/{group}/{i}"
    return start, rows


def panel(rows, marks):
    generated = [r for r in rows if r["calls"]]
    def metric(key):
        return distribution(r["metrics"].get(key) for r in generated)
    result = dict(
        backend_s=distribution(r["elapsed_s"] for r in rows),
        neural_backend_s=distribution(r["elapsed_s"] for r in generated),
        first_internal_s=metric("http_first_text_seconds"),
        request_counts=dict(Counter(len(r["requests"]) for r in rows)),
        contexts=sorted({q["options"]["num_ctx"] for r in rows for q in r["requests"]}),
        request_bytes=distribution(q["request_bytes"] for r in rows for q in r["requests"]),
        system_bytes=metric("system_prompt_bytes"), prompt_eval_tokens=metric("prompt_eval_count"),
        tokens_out=metric("eval_count"), cache_n=metric("cache_n"),
        cpu_s=distribution(r["cpu_seconds"] for r in rows),
        peak_group_mib=round(max(r["peak_kib"] for r in rows) / 1024, 2),
        peak_engine_mib=round(max(r["engine_peak_kib"] for r in rows) / 1024, 2),
        exceptions_or_timeouts=[r["id"] for r in rows if r["failure"]],
        at_least_60s=[r["id"] for r in rows if r["elapsed_s"] >= 60],
        withheld=[r["id"] for r in rows if r["metrics"].get("output_rejection")
                  or r.get("turn") == "output_rejected"],
    )
    for name in ("prompt_eval", "eval", "load"):
        result[name + "_s"] = distribution(r["metrics"][name + "_duration"] / 1e9 for r in generated
                                            if r["metrics"].get(name + "_duration") is not None)
    if marks is not None:
        strict = []
        for r in rows:
            grade = marks[r["id"]]
            require(grade in ("strict", "partial", "fail", "withheld"), r["id"])
            if grade == "strict":
                require(r["output"] and not r["failure"] and r["id"] not in result["withheld"], r["id"])
                if r["calls"]:
                    require(r["calls"] == 1 and len(r["requests"]) == 1 and
                            r["metrics"]["done_reason"] == "stop", r["id"])
                strict.append(r)
        result["grades"] = Counter(marks[r["id"]] for r in rows)
        result["neural_strict"] = sum(bool(r["calls"]) for r in strict)
        result["deterministic_strict"] = sum(not r["calls"] for r in strict)
    return result


def report(root, marks=None):
    hosts, builds, ids = {}, set(), set()
    output = {}
    arms = list(ARMS)
    if any(root.glob("legacy-*/candidate.jsonl")):
        arms.append("candidate")
    runs = set()
    binaries = {}
    for arm in arms:
        arm_rows, sessions = [], []
        identities = set()
        for group in range(len(BANK)):
            start, rows = read(root, arm, group)
            require(hosts.setdefault(group, start["host"]) == start["host"], arm)
            builds.add(start["harness"])
            runs.add((start.get("run_id"), start.get("attempt")))
            require(binaries.setdefault(start["runtime"], start["runtime_binary"]) == start["runtime_binary"],
                    "runtime identity drift")
            identities.add((start["runtime_binary"], start["application_sha256"]))
            arm_rows.extend(rows)
            # Ollama starts its worker lazily. Compare a common boundary
            # through the first completed answer as well as elapsed per turn.
            pids = {pid for r in rows for pid in r["active_pids"] if pid != start["runtime_pid"]}
            sessions.append(dict(
                group=group, backend_setup_s=start["backend_setup_s"], runtime_ready_s=start["runtime_ready_s"],
                model_ready=start["loaded_at_ready"], through_first_s=round(
                    start["backend_setup_s"] + start["runtime_ready_s"] + rows[0]["elapsed_s"], 4),
                ollama_worker_pids=sorted(pids) if not start["loaded_at_ready"] else None,
                native_starts=rows[-1]["placement"]["starts"] if start["loaded_at_ready"] else None))
        require(len(identities) == 1, arm)
        ids.update(r["id"] for r in arm_rows)
        convo = [r for r in arm_rows if r["category"] not in MEMORY_CATEGORIES]
        output[arm] = dict(
            source=start["source"], application_sha256=start["application_sha256"],
            sessions=sessions, conversation=panel(convo, marks),
            ordinary=panel([r for r in convo if r["category"] in ("greeting", "ordinary")], marks),
            reasoning=panel([r for r in convo if r["category"] == "reasoning"], marks),
            continuity=panel([r for r in convo if r["category"] == "continuity"], marks),
            subsequent=panel([r for r in convo if r["index"] > 1], marks),
            save=panel([r for r in arm_rows if r["category"] == "save"], marks),
            lookup=panel([r for r in arm_rows if r["category"] == "lookup"], marks),
            recall=panel([r for r in arm_rows if r["category"] == "recall"], marks))
    require(len(runs) == 1, "mixed workflow attempts")
    require(len(builds) == 1 and None not in builds, "harness mismatch")
    if marks is not None:
        require(set(marks) == ids, "grades")
    compare = arms[-1]
    by_control = {}
    for control in arms[:-1]:
        changes = {}
        for section in ("ordinary", "continuity", "reasoning", "subsequent", "conversation"):
            old = output[control][section]
            new = output[compare][section]
            # Surface regressions even if they come with better conversation.
            changes[section] = dict(
                median_pct=round(100*(new["backend_s"]["median"]/old["backend_s"]["median"]-1), 1),
                p95_pct=round(100*(new["backend_s"]["p95"]/old["backend_s"]["p95"]-1), 1),
                peak_engine_mib=round(new["peak_engine_mib"]-old["peak_engine_mib"], 2),
                additional_failures=len(new["exceptions_or_timeouts"])-len(old["exceptions_or_timeouts"]),
                neural_strict_delta=(new["neural_strict"]-old["neural_strict"]) if marks else None)
        by_control[control] = changes
    return dict(hosts=hosts, harness=builds.pop(), run=runs.pop(), arms=output, compared=compare,
                change_vs=by_control)


if __name__ == "__main__":
    grades = json.loads(Path(sys.argv[2]).read_bytes()) if len(sys.argv) > 2 else None
    print(json.dumps(report(Path(sys.argv[1]), grades), indent=2))
