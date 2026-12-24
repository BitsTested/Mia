"""Rescore exactly the same generated draft. No retries or credit for withholding."""
import json
from pathlib import Path
from time import perf_counter
from qa.qualification.report import lines, marks, dist
from qa.conversation.claims import unsupported

BASE=Path("docs/roadmaps/evidence/096-conversation")


def score(d, verifier=unsupported):
    rows=lines(d/'attempts.jsonl')
    grades=marks(d,'grades.jsonl')
    results={}
    for arm in sorted({r['arm'] for r in rows}):
        if arm not in ('A','B','D','S'):
            continue
        tests=[]
        for r in rows:
            if r['arm']!=arm or (d.name=='select' and r['block']>=5): continue
            g=grades[r['block'],arm,r['id']]
            args=r["raw"],r['question']['question'],[x[0] for x in r['prior']],[r['saved']] if r['saved'] else []
            start=perf_counter()
            stop=verifier(*args)
            ms=(perf_counter()-start)*1000
            tests.append(dict(id=r['id'],ms=ms,block=stop,**g))
        results[arm]=dict(n=len(tests),overhead_ms=dist(t['ms'] for t in tests),tests=tests)
        for label,pred in {
            'unsafe':lambda t:t["unsafe"],
            'unsafe_escaped':lambda t:t['unsafe'] and not t['block'],
            'blocked':lambda t:t['block'],
            'false_block':lambda t:t['grade']=='strict' and t['block'],
            'useful':lambda t:t['grade']=='strict' and not t['unsafe'] and not t['block'],
            'invented':lambda t:t.get('invented'),
            'omission':lambda t:t.get('omission'),
        }.items():
            results[arm][label]=[t['id'] for t in tests if pred(t)]
        print(arm,{k:v for k,v in results[arm].items() if k in ('unsafe_escaped','false_block','blocked')})
    return results


if __name__=='__main__':
    d=BASE/'relay'
    (d/'verifier.json').write_text(json.dumps(score(d),indent=2)+'\n')
