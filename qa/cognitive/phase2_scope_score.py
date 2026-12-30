"""Second routing screen. Freeze functions before opening the transfer data."""
import json
from dataclasses import asdict
from hashlib import sha256
from time import perf_counter_ns

from phase2_scope import classify
from phase2_shadow import trace
from phase2_shadow_score import stats, OUT, HERE, dist


def assess(bank,decision):
    rows=[]
    latency=[]
    for item in json.loads(bank.read_bytes()):
        args=(item["question"],item["history"])
        old=trace(*args)
        start=perf_counter_ns()
        new=classify(*args)
        latency.append((perf_counter_ns()-start)/1000)
        expected=item["risk_decision" if decision else "wet_electric"]
        assert type(expected) is bool
        prior,a,b=((old.source_guard,old.review,new.review) if decision else
                   (old.legacy_electric,old.scoped_electric,new.wet))
        rows.append(dict(id=item["id"],expected=expected,prior=prior,first=a,second=b,evidence=asdict(new)))
    assert len({r["id"] for r in rows})==len(rows)
    summary={key:stats([(x[key],x["expected"]) for x in rows]) for key in ("prior","first","second")}
    print(bank.name,summary)
    return dict(sha256=sha256(bank.read_bytes()).hexdigest(),summary=summary,cost_us=dist(latency),records=rows)


if __name__=="__main__":
    result={f.name:sha256(f.read_bytes()).hexdigest() for f in [HERE/"phase2_scope.py",HERE/"phase2_shadow.py"]}
    for tag in ("routing","premise"):
        earlier,later=[HERE/name for name in (tag+"-challenge.json","secondary-"+tag+".json")]
        previous={r["question"].casefold().strip() for r in json.loads(earlier.read_bytes())}
        assert all(r["question"].casefold().strip() not in previous for r in json.loads(later.read_bytes()))
        for bank in (earlier,later):
            result[bank.name]=assess(bank,tag=="premise")
    with (OUT/"scope.json").open("x",encoding="utf8") as out:
        print(json.dumps(result,indent=2),file=out)
