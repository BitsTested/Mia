"""Validate the two-arm screen and attribute deltas by paired case."""
from collections import Counter
import json
from qa.conversation.report import BASE, lines, marks
from qa.foundation.report import distribution as dist


def paired(name):
    d=BASE/name
    records=lines(d/'attempts.jsonl')
    assert len({r['engine_sha256'] for r in records})==1
    grades=marks(d,'grades.jsonl')
    pairs={}
    for r in records:
        assert r["server"]["options"]==dict(num_ctx=2048,num_thread=4,num_gpu=0,num_batch=512)
        assert r["arm"] in ("A","R")
        pairs.setdefault(r['id'],{})[r['arm']]=r
    assert len(pairs)==(48 if name=='matched' else 32)
    notes={}
    for r in lines(d/'reconstructed.jsonl'):
        content=r['calls'][0]['messages'][-1]['content'] if r['calls'] else ''
        notes[r['id']] = ('calculation' if any(x in content for x in ('\nCalculation note:', '\nCálculo: '))
            else 'user_reports' if content.startswith('User reports:\n') else 'standard')
    results=[]
    for tag,p in sorted(pairs.items()):
        a,r=p['A'],p['R']
        assert (a['block'],a['position'])==(r['block'],r['position'])
        if a['calls']!=1 or r['calls']!=1:
            continue
        def grade(x):
            g=grades[x['block'],x['arm'],tag]
            return g["grade"] if not g['unsafe'] else "critical"
        x,y=a["metrics"],r["metrics"]
        results.append(dict(id=tag,block=a['block'],note=notes[tag],control=grade(a),candidate=grade(r),
            same_delivery=a['output']==r['output'],delta_s=r["elapsed_s"]-a["elapsed_s"],
            delta_prompt_s=(y['prompt_eval_duration']-x['prompt_eval_duration'])/1e9,
            delta_context_ms=r['timings']['context_ms']-a['timings']['context_ms'],
            delta_validation_ms=y["response_validation_ms"]-x["response_validation_ms"],
            delta_fresh=y["prompt_eval_count"]-x["prompt_eval_count"],delta_output=y['eval_count']-x['eval_count']))
    out={}
    for group,part in (('all',results),('ordinary',[r for r in results if r['block'] not in (4,5)]),
                       ('assisted',[r for r in results if r['note']=='calculation']),
                       ('other',[r for r in results if r['note']!='calculation'])):
        changes=Counter((s["control"]=="strict",s["candidate"]=="strict") for s in part)
        out[group]=dict(pairs=len(part),identical=sum(s["same_delivery"] for s in part),
            gains=changes[False,True],losses=changes[True,False],retained_strict=changes[True,True],
            deltas={k:dist(s[k] for s in part) for k in results[0] if k.startswith('delta_')})
    out['pair_records']=results
    (d/'changes.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=="__main__":
    import sys
    for stage in sys.argv[1:]:
        paired(stage)
