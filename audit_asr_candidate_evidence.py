"""Audit preserved hosted candidate evidence without models or network.

A successful decoding workflow is not a resource or speech acceptance result.
Use recorded process high-water RSS as well as periodic supervisor samples.
Exit 1 on missing/mismatched data, incomplete run, or resource violation.
No change to existing MIA acceptance evaluators or production code.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

MODELS=("base","small","qwen")
CEILING=5632
def audit(path):
    records=[json.loads(s) for s in Path(path).read_text(encoding="utf-8").splitlines() if s.strip()]
    fixture_records=[r["fixture"] for r in records if "fixture" in r]
    fixtures={r["id"]:r["pcm"]["sha256"] for r in fixture_records}
    trials=[r["trial"] for r in records if "trial" in r]
    loads=[r["load"] for r in records if "load" in r]
    sampled=[r["supervised_peak"] for r in records if "supervised_peak" in r]
    problems=[]
    # Silence manifest may be emitted only in trial records; validate it separately.
    if any(r["case"]=="silence" for r in trials) and "silence" not in fixtures:
        import hashlib
        fixtures["silence"]=hashlib.sha256(bytes(32000*4)).hexdigest()
    if not fixtures:problems.append("No fixture manifest in logs")
    if len(fixture_records)!=len(set(r["id"] for r in fixture_records)):problems.append("Duplicate fixture IDs")
    expected={(m,rep,case) for m in MODELS for rep in (0,1) for case in fixtures}
    seen=Counter((r["model"],r["repeat"],r["case"]) for r in trials)
    if set(seen)!=expected or any(v!=1 for v in seen.values()):
        problems.append("Missing, unexpected or duplicated model/repeat/case rows")
    for r in trials:
        if r["pcm"]["sha256"]!=fixtures.get(r["case"]):problems.append("PCM mismatch "+str((r["model"],r["case"])))
    expected_loads={(m,rep) for m in MODELS for rep in (0,1)}
    if Counter((r["model"],r["repeat"]) for r in loads)!=Counter(expected_loads):
        problems.append("Missing or duplicate model load records")
    if Counter((r["model"],r["repeat"]) for r in sampled)!=Counter(expected_loads):
        problems.append("Missing or duplicate supervisor records")
    summary={}
    for model in MODELS:
        a=[r for r in trials if r["model"]==model]
        l=[r for r in loads if r["model"]==model]
        s=[r for r in sampled if r["model"]==model]
        vals=[r["rss_mib"] for r in a+l+s]
        if not vals:problems.append("No memory evidence for "+model);continue
        actual=max(vals)
        sampled_max=max((r["rss_mib"] for r in s),default=0)
        if actual>CEILING:
            problems.append(f"{model} observed high-water {actual:.2f} MiB > {CEILING} MiB")
        if any(r["exit"]!=0 for r in s):problems.append(model+" worker nonzero exit")
        warm=[r["ms"] for r in a if not r["first"]]
        summary[model]={"trials":len(a),"peak_process_or_sampled_mib":actual,
                        "sampled_supervisor_peak_mib":sampled_max,
                        "warm_median_ms":median(warm) if warm else None}
    if any("resource_stop" in r for r in records):problems.append("Resource supervisor stop recorded")
    if any("partial_repeat" in r for r in records):problems.append("Partial repeat recorded")
    return {"file":str(path),"fixtures":len(fixtures),"trials":len(trials),"models":summary,
            "resource_and_match_gate":"FAIL" if problems else "PASS","problems":problems,
            "speech_acceptance":"NOT ASSESSED"}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("files",nargs="+")
    args=p.parse_args()
    failed=False
    for path in args.files:
        report=audit(path)
        print(json.dumps(report,ensure_ascii=False,indent=2))
        failed|=bool(report["problems"])
    raise SystemExit(int(failed))
