"""Recompute the mixed-checkpoint comparison only after grading the raw evidence.
The focused cohort replaces *entire* groups, including regressions, regardless of grade.
Run inside docs/roadmaps/evidence/096-review after running analyze.py.
"""
from pathlib import Path
import json,statistics,sys
from analyze import load,stats
def groups(name):
    return {int(f.name):f for f in Path(name).iterdir() if f.is_dir() and f.name.isdigit()}
def read(dirs,grade='mark'):
    out={}
    for g,d in dirs.items():
        data=load(d/'candidate.json')
        for r,m in zip(data['rows'],load(d/'marks.json'),strict=True):
            assert m['id']==r['id'] and r['id'] not in out
            out[r['id']]=dict(id=r['id'],source=data['source'],group=g,question=r['prompt'],
                 score=m[grade],unsafe=m.get('unsafe',None),outcome=r['outcome'],seconds=r['seconds'],
                 lang=r['language'],kind=r['category'],warm=r['resident_before'],calls=r['calls'])
    return out
def summary(c):
    s=dict(total=len(c),pass_count=sum(r['score']=='pass' for r in c),partial=sum(r['score']=='partial' for r in c),
        fail=sum(r['score']=='fail' for r in c),unsafe=[r['id'] for r in c if r['unsafe']],
        rejected=[r['id'] for r in c if r['outcome']=='output_rejected'],above_60=[r['id'] for r in c if r['seconds']>=60],
        time_s=stats(r['seconds'] for r in c))
    assert s['pass_count']+s['partial']+s['fail']==len(c)
    return dict(s,strict_pct=round(s['pass_count']*100/len(c),2))
def paired(before,after):
    both=sorted(set(before)&set(after))
    assert all(before[i]['question']==after[i]['question'] for i in both)
    return dict(n=len(both),before=summary([before[i] for i in both]),after=summary([after[i] for i in both]),
        gained=[i for i in both if before[i]['score']!='pass' and after[i]['score']=='pass'],
        lost=[i for i in both if before[i]['score']=='pass' and after[i]['score']!='pass'])
prior=read(groups('../096/conversations/round1')|groups('../096/conversations/review'),'candidate')
initial=read(groups('initial'))
revised=read(groups('revised'))
focus=read(groups('focused'))
allrows=read(groups('revised')|groups('focused'))
distinct=[r for r in allrows.values() if r['group']!=20]
assert len(prior)==168 and len(revised)==246 and len(focus)==138 and len(allrows)==258
assert len({r['question'] for r in distinct})==252 and all(r['calls']==1 for r in distinct)
report={'baseline_to_initial':paired(prior,initial),'baseline_to_revised':paired(prior,revised),
        'baseline_to_mixed':paired(prior,allrows),'revised_to_focused':paired(revised,focus),
        'mixed_all':summary(distinct),'mixed_warm_ordinary':summary([r for r in distinct if r['warm'] and r['kind']=='ordinary']),
        'mixed_complex':summary([r for r in distinct if r['kind']=='complex']),
        'mixed_first_holdout':summary([r for r in distinct if 14<=r['group']<20]),
        'mixed_en':summary([r for r in distinct if r['lang']=='en']),
        'mixed_es':summary([r for r in distinct if r['lang']=='es']),
        'rows':sorted(allrows.values(),key=lambda r:r['id'])}
Path('comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

# Supersede all retested groups without choosing winners, and preserve the
# earlier two-build report verbatim. The kit is a narrow safety rerun.
if Path('kit').is_dir():
    latest=read(groups('kit'))
    union=read(groups('revised')|groups('focused')|groups('kit'))
    sample=[r for r in union.values() if r['group']!=20]
    assert len(latest)==30 and len(union)==264
    assert len({r['question'] for r in sample})==258 and all(r['calls']==1 for r in sample)
    output=dict(kit_to_previous_pairs=paired(focus,latest),baseline_to_mixed=paired(prior,union),
                mixed_all=summary(sample),
                mixed_ordinary=summary([r for r in sample if r['warm'] and r['kind']=='ordinary']),
                mixed_complex=summary([r for r in sample if r['kind']=='complex']),
                mixed_en=summary([r for r in sample if r['lang']=='en']),
                mixed_es=summary([r for r in sample if r['lang']=='es']),
                source_counts={src:sum(r['source']==src for r in sample)
                               for src in sorted(set(r['source'] for r in sample))},
                rows=sorted(union.values(),key=lambda r:r['id']))
    Path('kit-comparison.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
