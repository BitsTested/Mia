"""Recalculate the isolated follow-ups. Use actual serialized message bytes."""
from collections import Counter
import json
import re
from pathlib import Path
from analyze import stats, load

def block(study, arm, ids):
    rows=[]
    restarts={}
    for g in ids:
        d=Path(study)/str(g)
        trial=load(d/(arm+'.json'))
        marks=load(d/(arm+'-marks.json'))
        reference=load(Path('frozen')/str(g)/'candidate.json')['rows']
        runner=d/(arm+'-runner.txt')
        if runner.exists():
            raw=runner.read_text()
            restarts[g]=sum('starting runner' in x and ' --model ' in x for x in raw.splitlines())
            counts=[tuple(map(int,m)) for m in re.findall(r'prompt=(\d+) used=(\d+) remaining=(\d+)',raw)]
            assert len(counts)==len(marks)
        for n,(r,m,ref) in enumerate(zip(trial['rows'],marks,reference,strict=True)):
            assert r['calls']==1 and r['id']==m['id']==ref['id'] and r['prompt']==ref['prompt']
            assert m['mark'] in ('pass','fail','partial') and m['note']
            assert r['outcome']!='output_rejected' or m['mark']=='fail'
            actual=sum(len(msg['content'].encode()) for msg in r['requests'][0])
            met=r['metrics']
            if runner.exists():
                total,used,fresh=counts[n]
                assert total==used+fresh and met.get('prompt_eval_count') in (total,None)
            rows.append(dict(id=r['id'],host=trial['host_cpu'],source=trial['source'],scope=met['context_scope'],
                             seconds=r['seconds'],ctx=r['options'][0]['num_ctx'],bytes=actual,
                             first=met.get('http_first_text_seconds'),fresh=fresh if runner.exists() else None,
                             outcome=r['outcome'],mark=m['mark'],unsafe=m['unsafe']))
    def summarize(part):
        return dict(n=len(part),marks=Counter(r['mark'] for r in part),unsafe=[r['id'] for r in part if r['unsafe']],
                    outcomes=Counter(r['outcome'] for r in part),ctx=Counter(r['ctx'] for r in part),
                    times=stats(r['seconds'] for r in part),first=stats(r['first'] for r in part),
                    bytes=stats(r['bytes'] for r in part),fresh=stats(r['fresh'] for r in part),
                    over_60=[r['id'] for r in part if r['seconds']>=60])
    result=dict(all=summarize(rows),starts=restarts,rows=rows)
    if study=='testimony':
        result['outliers']=summarize([r for r in rows if r['id'] in (418,420,446,448,509,532)])
    return result


if __name__=='__main__':
    for study in ('scope','combined','testimony'):
        arms=['combined'] if study=='combined' else ['before','after']
        ids=[43,48,58,62] if study=='testimony' else [57,59,63]
        data={arm:block(study,arm,ids) for arm in arms}
        if 'after' in data:
            for a,b in zip(data['before']['rows'],data['after']['rows'],strict=True):
                assert (a['id'],a['source'],a['host'])==(b['id'],b['source'],b['host'])
        for arm,v in data.items():
            print(study,arm,v['all']['marks'],v['all']['unsafe'],v['all']['times'],v['starts'])
        (Path(study)/'summary.json').write_text(json.dumps(data,indent=2)+'\n')
