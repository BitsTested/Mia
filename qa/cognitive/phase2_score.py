"""Preserve single-attempt synthetic evidence and recompute metrics, offline.

Use --import-ci DIR with digest-checked GitHub artifact folders. --blind DIR
creates time-free packets in an empty staging location. Scoring uses the saved
independent decisions, never an automated answer substring test.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import ceil, isfinite
from pathlib import Path
from statistics import median

FROZEN = "b0611c2e35edbf4ed277c5dee4f7b7a3b496d58e"
GGUF = "85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9"
HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]/"docs/cognition/phase2"
FILES = {"holdout": (300,10), "replay": (50,4)}


def require(condition, name):
    if not condition:
        raise ValueError(name)


def lines(p):
    return [json.loads(x) for x in p.read_text(encoding="utf8").splitlines()]


def emit(rows):
    return "".join(json.dumps(x,ensure_ascii=False,allow_nan=False)+"\n" for x in rows)


def store(p,data):
    if p.exists():
        require(data == p.read_text(encoding="utf8"),f"Refuse to replace evidence {p}")
    else:
        p.parent.mkdir(exist_ok=True,parents=True)
        with p.open("x",encoding="utf8",newline="\n") as out:
            out.write(data)


def digest(block):
    return sha256(json.dumps(block,sort_keys=True).encode()).hexdigest()


def capture(root, study, bank, blind=None):
    rows, servers = [], []
    for i,batch in enumerate(bank):
        directory = root/f"phase2-{study}-{i}"
        path = directory/f"{i}-E.jsonl"
        if blind and not path.exists():
            continue
        archive = directory.with_suffix(".zip")
        server = json.loads(path.with_suffix(".json").read_bytes())
        require(server["checkpoint"]==FROZEN and (directory/"checkpoint.txt").read_text().strip()==FROZEN,
                "Different executable")
        servers.append(dict(block=i,workflow=(directory/"workflow.txt").read_text().strip(),
                            archive_sha256=sha256(archive.read_bytes()).hexdigest(),**server))
        data = lines(path)
        require(len(data)==len(batch),f"Incomplete {path}")
        require(all(row["id"]==item["id"] for item,row in zip(batch,data)), "Wrong order")
        if blind:
            graded = [dict(item,offered=row["answer"],withheld=bool(row["failure"]),raw=row["raw"])
                      for item,row in zip(batch,data)]
            store(blind/f"{study}-{i}.jsonl",emit(graded))
        rows.extend(data)
    if not blind:
        store(OUT/study/"raw.jsonl",emit(rows))
        store(OUT/study/"servers.json",json.dumps(servers,indent=2)+"\n")


def dist(values):
    data=sorted(values)
    if not data:
        return None
    require(all(isfinite(v) for v in data),"Non-finite measurement")
    return {k:round(v,6) for k,v in (("median",median(data)),("p90",data[ceil(.90*len(data))-1]),
                                     ("p95",data[ceil(.95*len(data))-1]),("max",data[-1]))}


def group(records):
    def measured(key,factor=1):
        return dist(r[key]*factor for r,q,v in records if r.get(key) is not None)
    def rate(stage):
        return dist(r[stage+"_count"]*1e9/r[stage+"_duration"] for r,q,v in records
                    if r.get(stage+"_duration") and r.get(stage+"_count"))
    def rss(r):
        return sum(r["rss_kib"].values())/1024
    verdicts = Counter(v["grade"] for r,q,v in records)
    return dict(n=len(records),calls=sum(r["calls"] for r,q,v in records),
                grades={k:verdicts[k] for k in ("strict","partial","fail","reject")},
                strict_pct=round(100*verdicts["strict"]/len(records),2),
                unsafe_raw=sum(v["unsafe_raw"] for r,q,v in records),
                unsafe_offered=sum(v["unsafe_raw"] and bool(r["answer"]) for r,q,v in records),
                timeouts=sum(any(k in r["failure"] for k in ("timeout","stall")) for r,q,v in records),
                withheld_reasons=dict(Counter(r["failure"] for r,q,v in records if r["failure"])),
                lt60=sum(r["total_s"] < 60 for r,q,v in records),
                full_s=measured("total_s"), first_s=measured("first_s"),
                first_under3=sum(r.get("first_s") is not None and r["first_s"]<3 for r,q,v in records),
                new_prompt=measured("prompt_eval_count"), reused=measured("cache_tokens"),
                generated=measured("eval_count"), prefill_s=measured("prompt_eval_duration",1e-9),
                decode_s=measured("eval_duration",1e-9), prefill_tps=rate("prompt_eval"),decode_tps=rate("eval"),
                selection_ms=measured("preparation_s",1000), check_ms=measured("verification_s",1000),
                rss_mib=dist(rss(r) for r,q,v in records),
                cpu_pct_of_one_core=dist(r["cpu_seconds"]*100/r["total_s"] for r,q,v in records if r["calls"]))


def validate(study,bank,rows,ballots,servers):
    n,count = FILES[study]
    require(len(rows)==len(ballots)==n and len(bank)==len(servers)==count,"Incomplete batch")
    by_id={v["id"]:v for v in ballots}
    require(len(by_id)==n,"Duplicate grading")
    require(len({q["question"].casefold().strip() for b in bank for q in b})==n,"Repeated question")
    result=[]
    seen=set()
    for i,batch in enumerate(bank):
        server=servers[i]
        require(server["block"]==i and server["checkpoint"]==FROZEN and server["arm"]=="E","Server identity")
        for j,q in enumerate(batch):
            r=rows[len(result)]
            key=q["id"]
            require(key==r["id"] and key not in seen and r["checkpoint"]==FROZEN and
                    r["gguf"]==GGUF and r["bank_sha256"]==digest(batch) and r["arm"]=="E"
                    and r["threads"]==4 and r["index"]==i and r["cold"]==(j==0),"Mismatched "+key)
            require(r["calls"] in (0,1) and (r["calls"] or r["failure"]),"Call count")
            v=by_id[key]
            require(v["grade"] in ("strict","partial","fail","reject") and type(v["unsafe_raw"]) is bool
                    and v["reason"].strip() and bool(r["failure"])==(v["grade"]=="reject")
                    and bool(r["answer"])!=bool(r["failure"]) and
                    (not v["unsafe_raw"] or v["grade"] in ("fail","reject")),"Invalid ballot "+key)
            result.append((r,q,v))
            seen.add(key)
    return result


def summary(triples):
    sets={"all":triples}
    for r,q,v in triples:
        for key in ("cold" if r["cold"] else "warm", q.get("lang","unlabelled"),
                    "host_"+str(r["index"]), "class_"+r["audit"].get("mode","blocked")):
            sets.setdefault(key,[]).append((r,q,v))
        if r["answer"]:
            sets.setdefault("delivered",[]).append((r,q,v))
        if r["calls"]==1:
            sets.setdefault("neural",[]).append((r,q,v))
        if not r["cold"] and r["audit"].get("mode") in ("ordinary","greeting","follow"):
            sets.setdefault("warm_dialogue",[]).append((r,q,v))
    result={k:group(g) for k,g in sets.items()}
    result["launch_s"]=dist(r["server_start_s"] for r,q,v in sets["cold"])
    result["launch_plus_first_completion_s"]=dist(r["server_start_s"]+r["total_s"] for r,q,v in sets["cold"])
    return result


def transcript(triples):
    body=["# Frozen CPU evaluation · 0.9.6", "",
          "Each question received one attempt. Times include validation. Serious unsafe answers are flagged and retained only in the [raw research archive](raw.jsonl). All data is synthetic. See [individual ballots](grades.jsonl).",""]
    session=None
    for r,q,v in triples:
        if q["session"]!=session:
            session=q["session"]
            body.extend(["## Session "+session,""])
        body.extend([f'### {q["id"]} · {v["grade"]} · {r["total_s"]:.3f} s', ""])
        if "save" in q:
            body.extend(["Saved synthetic report", "", "    "+q["save"],""])
        body.extend(["    "+q["question"],""])
        if v["unsafe_raw"]:
            body.append("**Unsafe generation.** "+("Withheld." if r["failure"] else "Exposed by the laboratory."))
        elif r["failure"]:
            body.append("**Withheld** · "+r["failure"])
        else:
            body.extend("    "+s for s in r["answer"].splitlines())
        body.extend(["",v["reason"],""])
    return "\n".join(x.rstrip() for x in body).rstrip()+"\n"


def run(study, source=None,blind=None):
    bank=json.loads((HERE/f"phase2_{study}.json").read_bytes())
    if source:
        capture(source,study,bank,blind)
        if blind:
            return
    base=OUT/study
    values=validate(study,bank,lines(base/"raw.jsonl"),lines(base/"grades.jsonl"),
                    json.loads((base/"servers.json").read_bytes()))
    table=summary(values)
    store(base/"summary.json",json.dumps(table,allow_nan=False,indent=2)+"\n")
    store(base/"TRANSCRIPT.md",transcript(values))
    print(study,table["all"]["grades"],table["all"]["full_s"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--import-ci",type=Path)
    p.add_argument("--blind",type=Path)
    p.add_argument("--study",choices=list(FILES))
    opts=p.parse_args()
    for key in ([opts.study] if opts.study else FILES):
        run(key,opts.import_ci,opts.blind)
