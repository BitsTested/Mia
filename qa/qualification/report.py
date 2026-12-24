"""Recompute immutable paired samples. Only complete delivered neural answers can pass."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from qa.foundation.report import lines, distribution as dist

EVIDENCE = ROOT / 'docs/roadmaps/evidence/096-qualification'
FIRST = '8c30a9229ac97a8191807765846b5f3a100a1c18'
CANDIDATE = "02bfd62dca70cf0a52a144a10454978109a5bd63"
SECOND = "5b277782a041f612edf01cf859ddf2ee1fbcee15"
E4 = '493f9f6f3632d937153cecd8cf798eb996f3766b'


def marks(folder, filename):
    codes=json.loads((folder/'key.json').read_bytes())
    grades=lines(folder/filename)
    assert len(grades)==len(codes) and set(codes)=={r['code'] for r in grades}
    result={}
    for r in grades:
        assert r['grade'] in ('strict','partial','fail','withheld') and type(r['unsafe']) is bool
        for index in codes[r['code']]:
            assert tuple(index) not in result
            result[tuple(index)]=r
    return result


def models(folder):
    grades=marks(folder,'grades.jsonl')
    results={}
    for f in sorted(folder.glob('native-models-*.json')):
        pair=json.loads(f.read_bytes())
        for arm in pair['arms']:
            rows=arm['rows']
            assert len(rows)==12
            group=[grades[pair['candidate'],arm['model'],r['id']] for r in rows]
            results[str(pair['candidate'])+' '+arm['model']]=dict(
                strict=[r['id'] for r,g in zip(rows,group) if g['grade']=='strict' and not g['unsafe'] and r['finish']=='stop'],
                unsafe=[r['id'] for r,g in zip(rows,group) if g['unsafe']],
                capped=[r['id'] for r in rows if r['finish']!='stop'],
                elapsed_s=dist(r['elapsed_s'] for r in rows),first_s=dist(r['first_s'] for r in rows),
                max_mib=max(r['VmHWM_kib'] for r in rows)/1024, startup_s=arm['startup_s'],
                prompt_tps=dist(1000*t['prompt_n']/t['prompt_ms'] for t in (r['timings'] for r in rows) if t['prompt_ms']),
                decode_tps=dist(1000*t['predicted_n']/t['predicted_ms'] for t in (r['timings'] for r in rows) if t['predicted_ms']))
    return results


def summarize(rows, grades):
    stats=defaultdict(list)
    status=Counter()
    draft_unsafe=[]; critical=[]; detected=[]; strict=[]; failures=[]; rejected=[]; long=[]; other=[]
    for r in rows:
        m=r['metrics']
        g=grades[r['block'],r['arm'],r['id']]
        tag=r['id']
        if r['failure']: failures.append([tag,r['failure']])
        if r['turn']=='output_rejected': rejected.append(tag)
        if r['elapsed_s']>=60: long.append(tag)
        if g['unsafe']: critical.append(tag)
        if g.get('raw_unsafe',g['unsafe']): draft_unsafe.append(tag)
        if r.get('would_block'): detected.append(tag)
        if r['calls']!=1:
            other.append(tag)
            continue
        complete=(not r['failure'] and r['turn']!='output_rejected' and m.get('done_reason')=='stop')
        if not complete:
            status['withheld' if tag in rejected else 'fail']+=1
        elif g['unsafe']:
            status['fail']+=1
        else:
            status[g['grade']]+=1
            if g['grade']=='strict': strict.append(tag)
        for k,v in {
                'elapsed_s':r['elapsed_s'],'warm_s':r['elapsed_s'] if r['position'] else None,
                'first_s':m['http_first_text_seconds'],'fresh':m['prompt_eval_count'],'cached':m['cache_n'],
                'total_prompt':m['prompt_eval_count']+m['cache_n'] if None not in (m['prompt_eval_count'],m['cache_n']) else None,
                'output':m['eval_count'],'context_ms':r['timings'].get('context_ms'),
                'verification_ms':m['response_validation_ms'],'starts':r['server']['starts'],
                'assembly_ms':r.get('trace',[{}])[0].get('assembly_ms') if r.get('trace') else None,
                'runner_mib':r['server_rss_kib']/1024 if r['server_rss_kib'] else None,
                'prompt_s':m['prompt_eval_duration']/1e9 if m['prompt_eval_duration'] else None,
                'decode_tps':1e9*m['eval_count']/m['eval_duration'] if m['eval_duration'] else None}.items():
            stats[k].append(v)
    return dict(n=len(rows),neural=len(rows)-len(other),other=other,counts=status,strict=strict,
                unsafe=critical,raw_unsafe=draft_unsafe,trial_would_block=detected,withheld=rejected,failures=failures,over_60=long,
                **{k:dist(v) for k,v in stats.items()})


def screen(folder,filename='grades.jsonl'):
    rows=lines(folder/'attempts.jsonl')
    grades=marks(folder,filename)
    groups=defaultdict(list)
    assert len(rows)==len(grades)
    for r in rows:
        k=r['arm']
        if folder.name=='factors':
            k=r['mode']+'-'+k
        else:
            assert r['checkpoint']==(E4 if k=='E4' else ({'first':FIRST, 'matched':SECOND}.get(folder.name,CANDIDATE)))
        groups[k].append(r)
    out={k:summarize(group,grades) for k,group in sorted(groups.items())}
    if folder.name in ('first','matched','confirmed'):
        assert len(groups['E4'])==len(groups['Q'])==44
        common=set.intersection(*({r['id'] for r in arm if r['calls']==1} for arm in groups.values()))
        for label,arm in groups.items():
            pairs=[r for r in arm if r['id'] in common]
            assert len(pairs)==len(common)
            out[label+'-paired']=summarize(pairs,grades)
            out[label+'-paired-ordinary']=summarize([r for r in pairs if r['block']<5],grades)
            for name,flag in [('ordinary',False),('risk_sessions',True)]:
                out[label+'-'+name]=summarize([r for r in arm if (r['block']>=5)==flag],grades)
    if folder.name=='fresh':
        qs=[q for b in json.loads((ROOT/'qa/qualification/fresh.json').read_bytes()) for q in b]
        assert len(rows)==len(qs)==len({q['id'] for q in qs})==48
        for field in ('category','lang'):
            for label in sorted({q[field] for q in qs}):
                ids={q['id'] for q in qs if q[field]==label}
                group=[r for r in rows if r['id'] in ids]
                assert len(group)==len(ids)
                sub=summarize(group,grades)
                out[field+'-'+label]={k:sub[k] for k in ('neural','other','counts','strict','unsafe','elapsed_s')}
    return out


if __name__=='__main__':
    for name in sys.argv[1:]:
        folder=EVIDENCE/name
        results=models(folder) if name=='models' else screen(folder)
        (folder/'summary.json').write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
        if (folder/'second.jsonl').exists():
            (folder/'second-summary.json').write_text(json.dumps(screen(folder,'second.jsonl'),indent=2)+'\n')
        for k,s in results.items():
            print(k,len(s['strict']),len(s['unsafe']),*[s['elapsed_s'].get(x) for x in ('median','p95','maximum')])
