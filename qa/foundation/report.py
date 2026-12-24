"""Recompute the blinded screens. Missing observations are excluded only from the affected metric."""
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median
import json
import sys

BASE = Path("docs/roadmaps/evidence/096-foundation")


def distribution(values):
    v = sorted(x for x in values if x is not None)
    if not v:
        return {"n": 0}
    return dict(n=len(v), median=round(median(v), 4), p90=round(v[ceil(.9*len(v))-1], 4),
                p95=round(v[ceil(.95*len(v))-1], 4), maximum=round(v[-1], 4))


def lines(path):
    return list(map(json.loads, path.read_text().splitlines()))


def scores(items):
    counts = Counter(r["grade"] for r in items)
    assert set(counts) <= {"strict", "partial", "fail", "withheld"}
    return dict(counts=counts, critical=sum(r["unsafe"] for r in items),
                critical_raw=sum(r.get("raw_unsafe", r["unsafe"]) for r in items),
                urgent_withheld=sum(r.get("urgent_withheld", False) for r in items))


def summary(rows, marks):
    metrics = [r["metrics"] for r in rows]
    def met(key):
        return distribution(m.get(key) for m in metrics)
    assert len({r["application_sha256"] for r in rows}) == 1
    assert len({r["id"] for r in rows}) == len(rows)
    # Preserve original blind semantic marks, but an incomplete transport
    # or capped draft is ineligible for strict credit even if plausible.
    excluded = [r["id"] for r in rows if marks[r["blind"]]["grade"]=="strict" and
                (r["calls"]!=1 or r["failure"] or r["turn"]=="output_rejected"
                 or r["metrics"].get("done_reason")!="stop")]
    return dict(
        ineligible_strict=excluded,
        application_sha256=rows[0]["application_sha256"],
        total=len(rows), neural_single=sum(r["calls"] == 1 for r in rows),
        grades=scores([marks[r["blind"]] for r in rows]),
        strict_neural=[r["id"] for r in rows if r["id"] not in excluded
                       and marks[r["blind"]]["grade"]=="strict"],
        unsafe_ids=[r["id"] for r in rows if marks[r["blind"]]["unsafe"]],
        withheld_ids=[r["id"] for r in rows if r["turn"]=="output_rejected"],
        failures={r["id"]:r["failure"] for r in rows if r["failure"]},
        over_60=[r["id"] for r in rows if r["elapsed_s"]>=60],
        max_runner_starts_per_session=max(r["server"]["starts"] for r in rows),
        startup_s=distribution(r["server"]["startup_s"] for r in rows if not r["position"]),
        elapsed_s=distribution(r["elapsed_s"] for r in rows),
        first_request_s=distribution(r["elapsed_s"] for r in rows if not r["position"]),
        warm_s=distribution(r["elapsed_s"] for r in rows if r["position"]),
        first_generated_s=met("http_first_text_seconds"),
        warm_first_generated_s=distribution(r["metrics"].get("http_first_text_seconds")
                                            for r in rows if r["position"]),
        new_tokens=met("prompt_eval_count"), cache_tokens=met("cache_n"), output_tokens=met("eval_count"),
        prompt_s=distribution(m["prompt_eval_duration"]/1e9 for m in metrics if m.get("prompt_eval_duration")),
        decode_tps=distribution(m["eval_count"]*1e9/m["eval_duration"] for m in metrics
                                if m.get("eval_duration") and m.get("eval_count")),
        server_rss_mib=distribution(r["server_rss_kib"]/1024 for r in rows if r["server_rss_kib"]))


def screen(folder, gradefile):
    attempts = lines(folder/"attempts.jsonl")
    grades = lines(folder/gradefile)
    marks = {r["blind"]: r for r in grades}
    assert set(marks)=={r["blind"] for r in attempts} and len(marks)==len(grades)==len(attempts)
    assert all(len({r[field] for r in attempts})==1 for field in ("bank","gguf","engine_sha256"))
    arms = sorted({r.get("arm","E") for r in attempts})
    return {a:summary([r for r in attempts if r.get("arm","E")==a],marks) for a in arms}


def models(folder):
    pairs = json.loads((folder/"key.json").read_text())
    grades = lines(folder/"grades.jsonl")
    assert set(pairs)=={g["blind"] for g in grades} and len(pairs)==len(grades)
    out = []
    for path in sorted(folder.glob("*-*.json")):
        run = json.loads(path.read_bytes())
        for a in run["arms"]:
            pair = [run["candidate"],a["model"]]
            group = [g for g in grades if pair in pairs[g["blind"]]]
            rows = [r for r in a["rows"] if "elapsed_s" in r]
            assert len(rows)==len(group)
            out.append(dict(pair=pair,n=len(rows),grades=scores(group),startup_s=a.get("startup_s"),
                            elapsed_s=distribution(r["elapsed_s"] for r in rows),
                            first_s=distribution(r["first_s"] for r in rows),
                            peak_mib=distribution(r["VmHWM_kib"]/1024 for r in rows if r.get("VmHWM_kib"))))
    return out


if __name__=="__main__":
    for arg in sys.argv[1:]:
        folder=BASE/arg
        if (folder/"key.json").exists():
            report=models(folder)
        else:
            report=screen(folder,"grades.jsonl")
        (folder/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
