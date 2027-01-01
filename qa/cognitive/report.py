"""Recompute all reported neural statistics and offline charts using public synthetic records."""
import json
from datetime import datetime,timezone
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from qa.cognitive.score import summary,analyze,HOSTED,join
from qa.cognitive.dashboard import render


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def lines(p):
    return list(map(json.loads,p.read_text(encoding="utf8").splitlines()))


def freeze(archives,grades,dest):
    held=[r for r in join(archives,grades) if r["study"]=="reserve"]
    assert len(held)==len(set(r["id"] for r in held))==24
    with (dest/"reserve.jsonl").open("x",encoding="utf8") as out:
        for r in held:
            print(json.dumps(r,ensure_ascii=False),file=out)


def publish_local(d):
    evidence=lines(d/"rated.jsonl")
    held=lines(d/"reserve.jsonl")
    assert len({r["id"] for r in held})==24
    assert all(r["checkpoint"]==HOSTED["reserve"] and r["calls"]==1 for r in held)
    g=analyze(evidence)
    assert g==read(d/"summary.json")
    records=[]
    def row(scope,label,sha,time,metrics,**kwargs):
        records.append(dict(utc=time,scope=scope,checkpoint=sha,series=label,metrics=metrics,**kwargs))
    def performance(s):
        return dict(trials=s["n"],strict_accuracy=s["strict"],latency_median_s=s["median_s"],
            latency_p90_s=s["p90_s"],latency_p95_s=s["p95_s"],latency_max_s=s["maximum_s"],
            first_token_s=s["first_token_s"],tokens_per_second=s["decode_tps"],peak_memory_mib=s["peak_sampled_mib"],
            cpu_percent=s["cpu_pct_one_core"],gpu_percent=None,unsafe_offered=s["unsafe_offered"],
            partial=s["grades"].get("partial",0),rejected=s["grades"].get("reject",0),failures=s["grades"].get("fail",0))
    for arm in "ABCDE":
        row("Hosted CPU • identical 64 questions",arm,HOSTED["cognition"],"2026-12-23T10:18:54Z",
            performance(g["groups"][f"cognition.{arm}.native.all"]))
    for kind in ("native","ollama"):
        row("Hosted CPU • paired subset",kind,HOSTED["cognition"],"2026-12-23T10:18:54Z",
            performance(g["groups"]["paired."+kind]))
    row("Hosted CPU • separate 24 question reserve","revised",HOSTED["reserve"],"2026-12-23T10:37:42Z",
        performance(summary(held)))
    comp=read(d/"components.json")
    for h in (1,24,168,720):
        k="B_"+str(h)
        row("Artificial clock • corrected record","synthetic",HOSTED["check"],"2026-12-23T10:33:05Z",
            dict(trials=comp["n"],memory_recall=comp["paired"][k][0]/comp["n"],
                 database_bytes=comp["raw"][0][k]["database_bytes"]),
            simulated=True,elapsed_hours=h,experience="same records reopened")
    a=read(d/"speech-summary.json")["auto_spoken"]
    row("Hosted CPU • synthesized input","Base auto","498b57e0737912eb1775ed9dbc0b963398cede7a","2026-12-23T10:18:43Z",
        dict(speech_wer=a["wer"],trials=a["n"],latency_median_s=a["median_ms"]/1000,
             latency_p95_s=a["p95_ms"]/1000,peak_memory_mib=a["peak_process_kib"]/1024,first_audio_s=None))
    compdate="2026-12-23T10:33:05Z"
    row("Held-out retrieval • synthetic", "shortlist", HOSTED["check"],compdate,
        dict(calibration_error=comp["C"]["observations"]["ece"],trials=comp["C"]["observations"]["n"],
             missed_correct=comp["C"]["missed"],accepted=comp["C"]["answered"]))
    (d/"dashboard.html").write_text(render(records),encoding="utf8")
    (d/"observations.json").write_text(json.dumps(records,indent=2)+"\n",encoding="utf8")
    results={name:summary([r for r in held if name=="all" or r["lang"]==name or
                           name==("cold" if r["cold"] else "warm")]) for name in ("all","warm","cold","en","es")}
    (d/"reserve-summary.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf8")
    print(results["all"])


if __name__=="__main__":
    d=Path(__file__).resolve().parents[2]/"docs/cognition/evidence"
    if len(sys.argv)==3:
        freeze(Path(sys.argv[1]),Path(sys.argv[2]),d)
    publish_local(d)
