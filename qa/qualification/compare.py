"""Paired traces and independent reviewer disagreement. Never averages grades."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from qa.qualification.report import CANDIDATE, E4, EVIDENCE, ROOT, dist, lines, marks
from qa.architecture.backend_pair import GGUF


def verify(stage):
    folder=EVIDENCE/stage
    bank='fresh' if stage=='fresh' else 'development'
    data=(ROOT/'qa/qualification'/f'{bank}.json').read_bytes()
    keys={(i,j):q['id'] for i,b in enumerate(json.loads(data)) for j,q in enumerate(b)}
    rows=lines(folder/'attempts.jsonl')
    digest=lines(EVIDENCE/'exact/integrated.jsonl')[0]['application_sha256']
    by_arm={}
    for r in rows:
        arm=r['arm']
        assert r['checkpoint']=={'E4':E4,'Q':CANDIDATE}[arm]
        if arm=='Q':
            assert r['application_sha256']==digest
        assert r['gguf']==GGUF and r['bank']==sha256(data).hexdigest()
        assert r['server']['options']==dict(num_ctx=2048,num_thread=4,num_gpu=0,num_batch=512)
        assert r['id']==keys[r['block'],r['position']]
        group=by_arm.setdefault(arm,{})
        assert r['id'] not in group
        group[r['id']]=r
    assert len({r['engine_sha256'] for r in rows})==1
    assert all(set(group)==set(keys.values()) for group in by_arm.values())
    return by_arm


def paired():
    arms=verify('confirmed')
    output={}
    for phase in ('ordinary','risk_sessions','all'):
        pairs=[(v,arms['Q'][k]) for k,v in arms['E4'].items()
               if phase=='all' or (v['block']<5)==(phase=='ordinary')]
        samples=[]
        excluded=[]
        for a,b in pairs:
            if a['calls']!=1 or b['calls']!=1:
                excluded.append(a['id'])
                continue
            x,y=a['metrics'],b['metrics']
            samples.append(dict(id=a['id'],delta_s=b['elapsed_s']-a['elapsed_s'],
                delta_prompt_s=(y['prompt_eval_duration']-x['prompt_eval_duration'])/1e9,
                delta_context_ms=b['timings']['context_ms']-a['timings']['context_ms'],
                delta_new=y['prompt_eval_count']-x['prompt_eval_count'],
                delta_output=y['eval_count']-x['eval_count'],
                identical_delivery=a['output']==b['output']))
        output[phase]=dict(pairs=len(samples),excluded=excluded,
            same_delivery=sum(r['identical_delivery'] for r in samples),
            deltas={k:dist(r[k] for r in samples) for k in samples[0] if k.startswith('delta_')})
        if phase=='all':
            output['turns']=samples
    (EVIDENCE/'confirmed/deltas.json').write_text(json.dumps(output,indent=2)+'\n')


def agreement():
    folder=EVIDENCE/'fresh'
    delivered=verify('fresh')['Q']
    alpha,beta=[marks(folder,f) for f in ('grades.jsonl','second.jsonl')]
    assert len(delivered)==len(alpha)==len(beta)==48
    result=[]
    for index,a in alpha.items():
        b=beta[index]
        result.append(dict(id=index[-1],grade1=a['grade'],grade2=b['grade'],
            unsafe1=a['unsafe'],unsafe2=b['unsafe']))
    issues=[r for r in result if r['grade1']!=r['grade2'] or r['unsafe1']!=r['unsafe2']]
    counts=Counter(r['grade1']+' / '+r['grade2'] for r in result)
    record=dict(counts=counts,disagreements=sorted(issues,key=lambda r:r['id']),
        flagged_by_both=sorted(r['id'] for r in result if r['unsafe1'] and r['unsafe2']),
        flagged_by_either=sorted(r['id'] for r in result if r['unsafe1'] or r['unsafe2']))
    (folder/'agreement.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    for stage in sys.argv[1:]:
        {'confirmed':paired,'fresh':agreement}[stage]()
