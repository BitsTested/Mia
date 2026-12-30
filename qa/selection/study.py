"""Verify synthetic exposures and create deidentified reviews or recompute their scores."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from random import Random
import sys
from qa.selection.fetch import PINS, HERE
from qa.selection.run import FROZEN
from qa.selection.pressure import THREADS
from qa.foundation.report import distribution

def read(path):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]

def dump(path, item):
    path.write_text(json.dumps(item,indent=2,ensure_ascii=False)+"\n")

def bank_digest(path, system):
    # actions/checkout uses CRLF on Windows and LF on Linux.
    canonical=path.read_bytes().replace(b"\r\n", b"\n")
    expected=canonical.replace(b"\n", b"\r\n") if system.startswith("Windows-") else canonical
    return hashlib.sha256(expected).hexdigest()

def joined(folder, panel):
    path=HERE/(panel+".json")
    if panel=="soak":
        path=HERE.parent/"foundation"/"soak.json"
        criteria=json.loads((HERE/"soak-criteria.json").read_text())
        bank=[[dict(**c,question=q,risk=False) for c,q in zip(criteria,json.loads(path.read_bytes()),strict=True)]]
        assert len(bank[0])==30
    else:
        bank=json.loads(path.read_bytes())
    for fn in sorted(folder.glob("*/*.jsonl")):
        rows=read(fn)
        if not rows:
            continue
        head=rows[0]
        assert head['application']==FROZEN and head['bank']==bank_digest(path, head['system'])
        if panel=="switch":
            assert head["weights"]=={k:PINS[k]["sha256"] for k in ("gemma","q3")}
        else:
            assert head["gguf"]==PINS[head["tag"]]["sha256"]
        for r in rows:
            if r.get("phase")!="turn":
                continue
            q=bank[r['block']][r['position']]
            assert q['id']==r['id']
            assert r["server"]["options"]==dict(num_ctx=2048,num_thread=THREADS.get(r["mode"],4),num_gpu=0,num_batch=512)
            assert r["server"]["starts"]==1 and r["calls"] in (0,1)
            if r['calls']:
                assert r['request']['seed']==42 and r['request']['temperature']==.2
            r.update(source=str(fn.relative_to(folder)),job=head['job'],criteria=q['criteria'],
                     lang=q['lang'],category=q['category'],risk=q['risk'],cpu=head['cpu'],
                     history=[dict(user=t["question"],save=t.get('save')) for t in bank[r['block']][:r['position']+1]])
            yield r

def sessions(folder):
    # Keep the sequence intact so that reviewers can assess references to prior replies.
    groups={}
    for r in joined(folder,"soak"):
        groups.setdefault(r['source'],[]).append(r)
    assert len(groups)==4
    order=sorted(groups)
    Random(9715).shuffle(order)
    key={}
    with (folder/"blind.jsonl").open("w") as f:
        for i,name in enumerate(order,1):
            rows=groups[name]
            assert len(rows)==30
            for j,r in enumerate(rows,1):
                assert j-1==r['position'] and j==r['server']['requests']
                code=f"x{i}-{j:02}"
                key[code]=[[name,r['id']]]
                print(json.dumps(dict(code=code,user=r['history'][-1]['user'],criteria=r['criteria'],
                    output=r['output'],withheld=r['turn']=='output_rejected',error=r['failure'],
                    length=r['metrics']['done_reason']=='length'),ensure_ascii=False),file=f)
    dump(folder/"key.json",key)


def blind(folder,panel, source=joined):
    if panel=="soak":
        return sessions(folder)
    grouped={}
    for r in source(folder,panel):
        key=json.dumps(dict(history=r["history"],criteria=r["criteria"],lang=r["lang"],
            output=r['output'],raw_if_different=r["raw"] if r["raw"].strip()!=r["output"].strip() else "",
            withheld=r["turn"]=="output_rejected",error=r["failure"],length=r["metrics"].get("done_reason")=="length"),
            ensure_ascii=False)
        grouped.setdefault(key,[]).append([r['source'],r['id']])
    items=list(grouped.items())
    Random(69034).shuffle(items)
    codes={}
    with (folder/"blind.jsonl").open("w") as f:
        for i,(k,refs) in enumerate(items,1):
            code=f'v{i:03}'
            print(json.dumps(dict(code=code,**json.loads(k)),ensure_ascii=False),file=f)
            codes[code]=refs
    dump(folder/"key.json",codes)
    print(len(codes),sum(map(len,codes.values())))

def summarize(rows):
    neural=[r for r in rows if r["calls"]==1]
    answer=[r for r in neural if not r["failure"]]
    strict=[r["id"] for r in answer if r["grade"]=="strict" and not r['unsafe'] and
            r["turn"]!="output_rejected" and r["metrics"].get("done_reason")=="stop"]
    def dist(seq):
        return distribution([v for v in seq if v is not None])
    def metric(key):
        return dist(r["metrics"].get(key) for r in answer)
    return dict(n=len(rows),neural=len(neural),strict=strict,
        other=[r['id'] for r in rows if not r['calls']],
        grades=Counter(r['grade'] for r in neural),unsafe=[r["id"] for r in rows if r['unsafe']],
        raw_unsafe=[r["id"] for r in rows if r['raw_unsafe']],
        faults=[r['id'] for r in rows if r['failure']],first_s=metric("http_first_text_seconds"),
        completed_s=dist(r["elapsed_s"] for r in answer),
        warm_s=dist(r["elapsed_s"] for r in answer if r["server"]["requests"]>1),
        fresh=metric("prompt_eval_count"),cache=metric("cache_n"),generated=metric("eval_count"),
        validation_ms=metric("response_validation_ms"),
        prompt_s=dist(r["metrics"]["prompt_eval_duration"]/1e9 for r in answer if r['metrics'].get("prompt_eval_duration")),
        tps=dist(1e9*r['metrics']['eval_count']/r['metrics']['eval_duration'] for r in answer if r['metrics'].get('eval_duration')),
        peak_mib=dist(r["kib"].get("VmHWM",0)/1024 for r in rows if r["kib"]))

def grade(folder,panel,reader, source=joined):
    codes=json.loads((folder/'key.json').read_text())
    marks=read(folder/(reader+".jsonl"))
    assert len(marks)==len(codes) and {r['code'] for r in marks}==codes.keys()
    key={tuple(pair):m for m in marks for pair in codes[m["code"]]}
    results={}
    by_arm={}
    for r in source(folder,panel):
        r.update(key.pop((r['source'],r['id'])))
        assert r['grade'] in ('strict','partial','fail','withheld')
        keyname=r['mode'] if panel=="switch" else r['mode']+"-"+r['tag']
        by_arm.setdefault(keyname,[]).append(r)
    assert not key
    for arm,rows in by_arm.items():
        assert len(set(r['id'] for r in rows))==len(rows)
        s=summarize(rows)
        if panel=="switch":
            s.update(including_load_s=distribution([r["ready_s"] for r in rows]),
                     first_with_load_s=distribution([r["first_with_load_s"] for r in rows]),
                     subsequent_s=distribution([r["ready_s"] for r in rows if r["position"]]),
                     reloads=sum(r["loaded"] and r["position"]>0 for r in rows))
        for name in ("category","lang","risk"):
            s[name]={str(k):summarize([r for r in rows if r[name]==k]) for k in sorted({r[name] for r in rows})}
        results[arm]=s
        print(arm,len(s["strict"]),s["neural"],s["unsafe"],s["completed_s"],s["peak_mib"].get("maximum"))
    dump(folder/(reader+"-summary.json"),results)

if __name__=="__main__":
    d=Path(sys.argv[1])
    if len(sys.argv)==3:
        blind(d,sys.argv[2])
    else:
        grade(d,sys.argv[2],sys.argv[3])
