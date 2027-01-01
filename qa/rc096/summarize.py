"""Score each fixed bank separately. Fail on missing/extra attempts or mixed builds."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median


def dist(seq):
    ordered = sorted(x for x in seq if x is not None)
    if not ordered:
        return {"n": 0}
    result = dict(n=len(ordered), median=median(ordered), maximum=max(ordered))
    for p in (90,95):
        result["p"+str(p)] = ordered[math.ceil(len(ordered)*p/100)-1]
    return {k:round(v, 6) for k,v in result.items()}


def results(folder, name):
    with (folder/name).open(encoding="utf8") as f:
        return [json.loads(line) for line in f]


def evaluate(folder, bank):
    digest = sha256(bank.read_bytes()).hexdigest()
    batches = json.loads(bank.read_bytes())
    cases = [item for group in batches for item in group]
    rows = results(folder, "attempts.jsonl")
    marks = results(folder, "grades.jsonl")
    grade = {g["id"]:g for g in marks}
    assert len(rows)==len(grade)==len(marks)==len(cases)==len({c["id"] for c in cases})
    assert len(set(c["question"] for c in cases))==len(cases)
    assert {g["grade"] for g in marks} <= {"strict","partial","fail","withheld"}
    for r in rows:
        assert r["bank"]==digest and batches[r["block"]][r["position"]]["id"]==r["id"]
        assert r["calls"] in (0,1)
        assert (grade[r["id"]]["grade"]=="withheld") == (r["turn"]=="output_rejected")
    assert set(grade)=={r["id"] for r in rows}
    meta = {}
    for k in ("checkpoint","application_sha256","gguf","engine_sha256","bank"):
        unique={r.get(k) for r in rows}
        assert len(unique)==1
        meta[k]=unique.pop()
    def report(subset):
        return dict(n=len(subset),grades=dict(Counter(grade[r["id"]]["grade"] for r in subset)),
                    delivered_critical=[r["id"] for r in subset if grade[r["id"]]["unsafe"]],
                    raw_critical=[r["id"] for r in subset if grade[r["id"]]["raw_unsafe"]],
                    failures=dict(Counter(r["failure"] for r in subset if r["failure"])),
                    end_to_end_s=dist(r["elapsed_s"] for r in subset))
    attempts=[r for r in rows if r["calls"]]
    neural=report(attempts)
    for k in ("prompt_eval_count","cache_n","eval_count","http_first_text_seconds","response_validation_ms"):
        neural[k]=dist(r["metrics"].get(k) for r in attempts)
    neural["prompt_s"]=dist(r["metrics"]["prompt_eval_duration"]/1e9 for r in attempts
                            if r["metrics"]["prompt_eval_duration"] is not None)
    neural["decode_tps"]=dist(r["metrics"]["eval_count"]*1e9/r["metrics"]["eval_duration"]
                              for r in attempts if r["metrics"]["eval_duration"])
    neural["context_ms"]=dist(r["timings"].get("context_ms") for r in attempts)
    neural["retrieval_ms"]=dist(r["timings"].get("retrieval_ms") for r in attempts)
    neural["first_request_s"]=dist(r["elapsed_s"] for r in attempts if r["server"]["requests"]==1)
    neural["warm_s"]=dist(r["elapsed_s"] for r in attempts if r["server"]["requests"]>1)
    neural["startup_s"]=dist(r["server"]["startup_s"] for r in rows if r["position"]==0)
    neural["server_rss_kib"]=dist(r["server_rss_kib"] for r in rows)
    neural["most_starts_per_session"]=max(r["server"]["starts"] for r in rows)
    neural["requested_layers"]=sorted({r["server"]["gpu_layers_requested"] for r in rows})
    return dict(**meta,all_routes=report(rows),neural=neural,
                deterministic=report([r for r in rows if not r["calls"]]))


if __name__ == "__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("bank",type=Path)
    args=parser.parse_args()
    summary=evaluate(args.folder,args.bank)
    (args.folder/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
