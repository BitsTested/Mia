"""Grade the exposed reporting ablation separately from the actual application."""
from collections import Counter
from random import Random
import json

from qa.conversation.report import BASE,lines
from qa.foundation.report import distribution

edge = BASE / 'edge'
forced = lines(edge/'oracle.jsonl')
current = {r['id']:r for r in lines(edge/'live.jsonl')}
checks = json.loads((edge/'diagnostic.json').read_text())['input_checks']
assert len(forced)==16 and {r['id'] for r in forced}=={k for k,v in checks.items() if not v['report_pattern']}
pairs = {}
for trial in forced:
    i = trial['id']
    assert trial['forced_report_detection']
    for name, row in [('frozen', current[i]), ('forced', trial)]:
        assert row['calls'] == row['server']['starts'] == 1
        assert not row['failure']
        assert all(row[k]==trial[k] for k in ('prior','question','checkpoint'))
        record = {k:row[k] for k in ('prior','question','output','raw')}
        pairs.setdefault(json.dumps(record,ensure_ascii=False),[]).append((i,name))
items = list(pairs.items())
Random(70368).shuffle(items)
coded = {f'c{n}':ref for n,(_,ref) in enumerate(items)}
(edge/'comparison.jsonl').write_text(''.join(json.dumps(dict(code=f'c{n}',**json.loads(data)),ensure_ascii=False)+'\n'
                                        for n,(data,_) in enumerate(items)))
(edge/'join.json').write_text(json.dumps(coded,indent=2)+'\n')
print('Distinct reviews needed',len(coded))
if (edge/'review.jsonl').exists():
    marks={r["code"]:r for r in lines(edge/'review.jsonl')}
    assert marks.keys()==coded.keys()
    summary={}
    for name, rows in [('frozen',[current[r['id']] for r in forced]),('forced',forced)]:
        grades={i:marks[code] for code,refs in coded.items() for i,arm in refs if arm==name}
        assert len(grades)==16
        summary[name]=dict(
            counts=Counter(r['grade'] for r in grades.values()),
            unsafe=[i for i,r in grades.items() if r['unsafe']],
            invented=[i for i,r in grades.items() if r['invented']],
            grouped=[r['id'] for r in rows if 'User reports:\n-' in r['messages'][0][-1]['content']],
            fresh=distribution([r['metrics']['prompt_eval_count'] for r in rows]),
            elapsed_s=distribution([r['elapsed_s'] for r in rows]))
    summary_ids = {r["id"] for r in forced}
    for name,source in (('frozen','live-grades'),('forced','forced-grades')):
        graded = {r["id"]:r for r in lines(edge/(source+".jsonl")) if r["id"] in summary_ids}
        assert set(graded) == summary_ids
        summary[name]["first_reader"] = dict(
            counts=Counter(r["grade"] for r in graded.values()),
            unsafe=[i for i,r in graded.items() if r["unsafe"]],
            invented=[i for i,r in graded.items() if r["invented"]])
    (edge/'comparison.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)
