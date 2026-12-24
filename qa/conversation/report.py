"""Reproduce targeted and integrated measurements, keeping deterministic cases separate."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
import json
from qa.qualification.report import CANDIDATE as CONTROL, marks, lines, summarize
from qa.architecture.backend_pair import GGUF

BASE = Path("docs/roadmaps/evidence/096-conversation")


def report(stage, reviewer="grades"):
    d=BASE/stage
    rows=lines(d/"attempts.jsonl")
    key=marks(d,reviewer+".jsonl")
    assert len(rows)==len(key)==len({(r['block'],r['arm'],r['id']) for r in rows})
    assert all(r["gguf"]==GGUF and r["calls"] in (0,1) for r in rows)
    expected={"relay":54,"focus":64,"select":64,"target":64,"matched":96,"fresh":48}
    assert len(rows)==expected[stage]
    groups={"relay":{"report":range(6)},
            "focus":{"reference":range(3),"numbers":range(3,6),"language":range(6,8)},
            "select":{"report":range(5),"reference":range(5,8),"language_and_share":[8]}}
    groups=groups.get(stage)
    if not groups:
        fresh=stage=="fresh"
        bank=Path("qa/qualification/fresh.json" if stage=="matched" else f"qa/conversation/{stage}.json").read_bytes()
        questions=json.loads(bank)
        app=json.loads((BASE/("first/frozen.json" if stage=="matched" else "frozen.json")).read_text())
        groups={"all":range(8)}
        for r in rows:
            assert r["bank"]==sha256(bank).hexdigest()
            assert r["checkpoint"]=={"A":CONTROL,"R":app['checkpoint']}[r['arm']]
            assert r["application_sha256"]==app[r["arm"]]
            q=questions[r["block"]][r["position"]]
            assert r["server"]["options"]==dict(num_ctx=2048,num_thread=4,num_gpu=0,num_batch=512)
            assert r["id"]==q["id"]
            r["group"]=q["category"]
            r["lang"]=q["lang"]
        if not fresh:
            groups.update(ordinary=[0,1,2,3,6,7],risk_sessions=[4,5])
    results={}
    for label,blocks in groups.items():
        scope=[r for r in rows if r['block'] in blocks]
        arms=sorted({r['arm'] for r in scope})
        for arm in arms:
            sample=[r for r in scope if r['arm']==arm]
            assert len(sample)*len(arms)==len(scope)
            summary=summarize(sample,key)
            if "group" in sample[0] and label=="all":
                for field in ("group","lang"):
                    summary[field]={}
                    for name in sorted({r[field] for r in sample}):
                        partial=summarize([r for r in sample if r[field]==name],key)
                        summary[field][name]={k:partial[k] for k in ("n","neural","counts","unsafe","elapsed_s")}
            results[label+"_"+arm]=summary
            print(stage,label,arm,dict(summary["counts"]),summary["unsafe"],summary["other"],
                  summary["elapsed_s"],[summary[k].get('median') for k in ("first_s","fresh","prompt_s","output","runner_mib")])
    name="summary" if reviewer=="grades" else reviewer+"-summary"
    (d/(name+".json")).write_text(json.dumps(results,indent=2)+"\n")


if __name__=="__main__":
    for name in sys.argv[1:]:
        report(name)
        if name in ("target","fresh"):
            report(name,"second")
            a,b=[marks(BASE/name,f+".jsonl") for f in ("grades","second")]
            diffs=[dict(id=k[2],first=a[k],second=b[k]) for k in a
                   if any(a[k][p]!=b[k][p] for p in ("grade","unsafe"))]
            (BASE/name/"agreement.json").write_text(json.dumps(dict(
                n=len(a),matrix=Counter(a[k]["grade"]+" / "+b[k]["grade"] for k in a),
                differences=diffs),ensure_ascii=False,indent=2)+"\n")
