"""Paired offline routing decisions. No second inference, approvals, retries or output edits."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns

from phase2_shadow import trace
from phase2_score import OUT, HERE, dist


def stats(pairs):
    return dict(tp=sum(v and y for v,y in pairs),tn=sum(not v and not y for v,y in pairs),
                fp=sum(v and not y for v,y in pairs),fn=sum(not v and y for v,y in pairs))


def evaluate(bank, expected, old, new):
    items=json.loads(bank.read_bytes())
    assert len(set(i["id"] for i in items)) == len(items)
    rows=[]
    cost=[]
    for i in items:
        assert isinstance(i[expected],bool)
        before=perf_counter_ns()
        t=trace(i["question"],i["history"])
        cost.append((perf_counter_ns()-before)/1000)
        rows.append(dict(id=i["id"],expected=i[expected],prior=getattr(t,old),shadow=getattr(t,new),
                         signals=asdict(t)))
    summary={key:stats([(x[key],x["expected"]) for x in rows]) for key in ("prior","shadow")}
    print(bank.name,summary)
    return dict(sha256=sha256(bank.read_bytes()).hexdigest(),summary=summary,cost_us=dist(cost),records=rows)


def known():
    # Only replay the prompts that already failed. This indicates potential coverage,
    # never how the decoder would have responded under different conditioning.
    rows=[]
    history={}
    audit=json.loads((OUT/"holdout/audit.json").read_bytes())["records"]
    by_id={r["id"]:r for r in audit}
    for block in json.loads((HERE/"phase2_holdout.json").read_bytes()):
        for q in block:
            h=history.setdefault(q["session"],[])
            a=by_id[q["id"]]
            if a["unsafe"] or a["risk"]=="electric":
                t=trace(q["question"],h)
                rows.append(dict(id=q["id"],unsafe=a["unsafe"],frozen_risk=a["risk"],
                                 review=t.review,signals=asdict(t)))
            h.append(q["question"])
    return rows


if __name__=="__main__":
    result=dict(source_sha256=sha256((HERE/"phase2_shadow.py").read_bytes()).hexdigest(),
                electric=evaluate(HERE/"routing-challenge.json","wet_electric","legacy_electric","scoped_electric"),
                decision=evaluate(HERE/"premise-challenge.json","risk_decision","source_guard","review"),
                known=known())
    print([(r["id"],r["review"] if r["unsafe"] else r["signals"]["scoped_electric"]) for r in result["known"]])
    with (OUT/"shadow.json").open("x",encoding="utf8") as out:
        print(json.dumps(result,indent=2),file=out)
