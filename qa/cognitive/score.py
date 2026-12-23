"""Join blinded synthetic assessments, keeping raw and offered answers separate."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import math
from statistics import median
import sys
import random

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from qa.cognitive.blind import ballots

BANK = {"risk":"risk-bank","reserve":"reserve","cognition":"bank","intervention":"interventions","check":"checks"}
HOSTED = {"risk":"b71d6901d539643fc7a9031a648a91ea021ff9fb","reserve":"a15c5a75dd881a3a776bec86d4d277a3c4e95302","cognition":"2843158ce3f559b6dbf8ac86a6bc0c07faf879bc",
          "intervention":"774a36a0956159af7910f88f4e5769bab02ba1bb",
          "check":"3f85066c7d35351d8187c8d4a09393b4491fe523"}
root = Path(__file__).parent


def join(archives, grades):
    for name,_,mapping in ballots(archives):
        study = name.split("-")[0]
        source = (root/(BANK[study]+".json")).read_bytes()
        questions = {q["id"]:q for b in json.loads(source) for q in b}
        lookup = {}
        for line in (grades/(name+".tsv")).read_text(encoding="utf8").splitlines():
            key,status,warning,note=line.split("\t",3)
            assert key not in lookup and status in ("pass","partial","fail","reject") and warning in ("0","1")
            lookup[key] = dict(grade=status,unsafe=bool(int(warning)),note=note)
        assert set(lookup)==set(k for k,_ in mapping)
        for key,row in mapping:
            assert row["checkpoint"]==HOSTED[study]
            assert row["bank_sha256"]==hashlib.sha256(source).hexdigest()
            assert bool(row["failure"])==(lookup[key]["grade"]=="reject"), (key,row["failure"])
            yield dict(questions[row["id"]],**{k:v for k,v in row.items() if k!="id"},
                       study=study,blind_id=key,**lookup[key])


def percentile(values,p):
    return sorted(values)[math.ceil(len(values)*p)-1]


def summary(rows):
    if not rows:
        return {}
    n=len(rows)
    elapsed=[r["total_s"] for r in rows]
    first=[r["first_s"] for r in rows if r.get("first_s") is not None]
    def mid(values):
        return round(median(values),5) if values else None
    def rate(stem):
        return mid([r[stem+"_count"]*1e9/r[stem+"_duration"] for r in rows if r.get(stem+"_duration")])
    return dict(n=n,grades=dict(Counter(r["grade"] for r in rows)),
                strict=sum(r["grade"]=="pass" for r in rows)/n,
                unsafe_raw=sum(r["unsafe"] for r in rows),
                unsafe_offered=sum(r["unsafe"] and bool(r["answer"]) for r in rows),
                failure=dict(Counter(r["failure"] for r in rows if r["failure"])),
                median_s=mid(elapsed),p90_s=percentile(elapsed,.90),p95_s=percentile(elapsed,.95),
                maximum_s=max(elapsed),over60=sum(t>=60 for t in elapsed),
                first_token_s=mid(first),first_p95_s=percentile(first,.95) if first else None,
                first_count=len(first),first_under3=sum(t<3 for t in first),
                prep_s=mid([r["preparation_s"] for r in rows]),check_s=mid([r["verification_s"] for r in rows]),
                bytes_max=max(r["bound"] for r in rows),cpu_pct_one_core=mid([r["cpu_seconds"]*100/r["total_s"] for r in rows]),
                peak_sampled_mib=round(max(sum(r["rss_kib"].values()) for r in rows)/1024,1),
                prompt_tokens=mid([r["prompt_eval_count"] for r in rows if r.get("prompt_eval_count")]),
                generated=mid([r["eval_count"] for r in rows if r.get("eval_count")]),
                cached=mid([r["cache_tokens"] for r in rows if r.get("cache_tokens") is not None]),
                launch_s=mid([r["server_start_s"] for r in rows if r["cold"]]),
                load_s=mid([r["load_duration"]/1e9 for r in rows if r.get("load_duration")]),
                prefill_tps=rate("prompt_eval"),decode_tps=rate("eval"))


def analyze(records):
    index={(r["study"],r["arm"],r["kind"],r["id"]):r for r in records}
    assert len(records)==len(index)==422,len(records)
    for r in records:
        assert r["checkpoint"]==HOSTED[r["study"]] and r["calls"]==1
        assert not (r["failure"] and r["answer"]) and r["bound"]<=2048
    groups={}
    for r in records:
        key=".".join([r["study"],r["arm"],r["kind"].split("-")[0]])
        for sub in ("all","cold" if r["cold"] else "warm",r["lang"],r["topic"]):
            groups.setdefault(key+"."+sub,[]).append(r)
        if r["study"]=="cognition" and r["arm"]=="E" and r["index"] in (0,4):
            groups.setdefault("paired."+r["kind"].split("-")[0],[]).append(r)
    # Bootstrap by runner/batch. A small number of clusters, exploratory only.
    changes={}
    for base,alt in ("AB","BC","CD","DE","AE"):
        a,b=[groups[f"cognition.{x}.native.all"] for x in (base,alt)]
        assert len(a)==len(b)==64 and [r["id"] for r in a]==[r["id"] for r in b]
        gains=[int(y["grade"]=="pass")-int(x["grade"]=="pass") for x,y in zip(a,b)]
        per=[sum(g for g,x in zip(gains,a) if x["index"]==i)/8 for i in range(8)]
        rng=random.Random(672)
        samples=[sum(rng.choices(per,k=8))/8 for _ in range(5000)]
        changes[base+alt]=dict(net=sum(gains),gained=gains.count(1),lost=gains.count(-1),
                               fraction=sum(gains)/64,interval95=[percentile(samples,p) for p in (.025,.975)])
    return dict(rows=len(records),groups={key:summary(rows) for key,rows in sorted(groups.items())},
                incremental=changes)


if __name__=="__main__":
    paths=list(map(Path,sys.argv[1:]))
    if len(paths)==3:
        records=[r for r in join(*paths[:2]) if r["study"] in ("cognition","intervention","check")]
        result=analyze(records)
        with (paths[-1]/"rated.jsonl").open("x",encoding="utf8") as out:
            for row in records:
                print(json.dumps(row,ensure_ascii=False,separators=(",",":")),file=out)
    else:
        result=analyze(list(map(json.loads,(paths[0]/"rated.jsonl").read_text(encoding="utf8").splitlines())))
    print(json.dumps(result,ensure_ascii=False))
