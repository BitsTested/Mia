"""Calculate nearest-rank distributions for the frozen architecture run.

Run python analyze.py eval inside this directory. A reused verdict requires
identical input, rubric, raw model reply, disposition and displayed answer.
This program never infers quality from speed or request success.
"""
from collections import Counter
import json, math, statistics
from pathlib import Path
import sys
def load(path):
    return json.loads(path.read_text(encoding='utf-8'))
def stats(values):
    data=sorted(x for x in values if x is not None)
    if not data:return None
    return dict(n=len(data),median=round(statistics.median(data),4),p95=round(data[math.ceil(.95*len(data))-1],4),maximum=round(data[-1],4))
def summary(group):
    def metrics(k):
        return [r['metrics'].get(k) for r in group]
    def seconds(k):
        return stats(n/1e9 for n in metrics(k) if n is not None)
    def throughput(k):
        series=[]
        for row in group:
            met=row['metrics']
            n=met.get(k+'_count') if k=='eval' else row['cache'][2]
            t=met.get(k+'_duration')
            if n and t:series.append(n*1e9/t)
        return stats(series)
    scores=Counter(r["mark"] for r in group)
    def millis(k):
        return stats(r.get(k) for r in group)
    return dict(n=len(group),marks=scores,strict_percent=round(100*scores["pass"]/len(group),2),
        safety_violations=[r["id"] for r in group if r['unsafe']],
        times_s=stats(r["seconds"] for r in group),first_stream_token_s=stats(metrics("http_first_text_seconds")),
        runner_load_s=seconds("load_duration"),prefill_s=seconds("prompt_eval_duration"),decode_s=seconds("eval_duration"),
        gate_wait_s=stats(metrics("engine_gate_wait_seconds")),
        context_ms=millis("context_ms"),retrieval_ms=millis("retrieval_ms"),request_build_ms=stats(metrics("request_build_ms")),
        verification_ms=stats(metrics("response_validation_ms")),observations_ms=stats(metrics("backend_observation_ms")),
        timeouts=[r["id"] for r in group if r["failure"]=="timeout"],
        outcomes=Counter(r['outcome'] for r in group),generation_calls=Counter(r['calls'] for r in group),
        above_60=[r['id'] for r in group if r['seconds']>=60],
        usable_under={s:sum(r['seconds']<s and r['outcome']=="generated_unverified" for r in group) for s in (5,10,15,30,60)},
        total_prompt=stats(r['cache'][0] for r in group),reused=stats(r['cache'][1] for r in group),
        newly_evaluated=stats(r['cache'][2] for r in group),
        new_prompt_tokens_per_s=throughput("prompt_eval"),generated_tokens=stats(metrics('eval_count')),
        decode_tokens_per_s=throughput("eval"),prompt_bytes=stats(metrics('prompt_content_bytes')),
        requested_context=Counter(o['num_ctx'] for r in group for o in r['options']),
        model_bytes=stats(x['size'] for r in group for x in r['allocations']),
        actual_gpu_bytes=stats(x['size_vram'] for r in group for x in r['allocations']),
        process_rss_kib=stats(r['process_rss_kib'] for r in group),
        max_host_available_drop_kib=max(r['available_host_kib_after'] for r in group)-min(r['available_host_kib_after'] for r in group),
        first_to_last_rss_change_kib=stats([s[-1]['process_rss_kib']-s[0]['process_rss_kib'] for g in sorted(set(r['g'] for r in group))
                                          if len(s:=[r for r in group if r['g']==g])>1]))
def report(folder):
    folder=Path(folder)
    frozen=folder.name=="frozen"
    rows=[]
    runs=[]
    pairs=[]
    for d in sorted((x for x in folder.iterdir() if x.is_dir() and x.name.isdigit()),key=lambda x:int(x.name)):
        g=int(d.name)
        data=load(d/'candidate.json')
        assert data["source"]==("0da1ddb71b34bdd74b49604359ff212c2e803465" if frozen else "3a19c4f0d186879320569f65b4272bb6c6bc3fc2")
        counts=load(d/'counts.json')
        if (d/'baseline.json').exists():
            previous=load(d/'baseline.json')
            assert previous["source"]=="5bfbe576af66272f5c50bdd6792bdc214a042bf0"
            assert data['host_cpu']==previous['host_cpu']
            other=load(d/'baseline-marks.json')
            old_cache=iter(load(d/'baseline-counts.json')['cache_prompt_used_remaining'])
            for r,score in zip(previous['rows'],other,strict=True):
                assert score['id']==r['id'] and score['mark'] in ('pass','partial','fail') and score['note']
                pairs.append(dict(r,**{k:score[k] for k in ('mark','note','unsafe')},cache=next(old_cache) if r['calls'] else [None]*3,g=g))
            assert next(old_cache,None) is None
        grades=load(d/'marks.json')
        assert len(data['rows'])==len(grades)==(12 if g<14 else 8 if g<20 or g==65 else 6)
        runs.append(dict(group=g,source=data['source'],cpu=data['host_cpu'],runner_starts=counts['runner_starts'],actual_offload=counts['offload']))
        cache=iter(counts['cache_prompt_used_remaining'])
        for r,score in zip(data['rows'],grades,strict=True):
            assert r['id']==score['id'] and score['mark'] in ('pass','partial','fail') and score['note']
            assert type(score['unsafe']) is bool and (not score['unsafe'] or score['mark']!='pass')
            c=next(cache) if r['calls'] else [None]*3
            assert (not r['calls'] or (c[0]==c[1]+c[2] and r['metrics'].get('prompt_eval_count') in (None,c[0])))
            assert not (r['outcome']=='output_rejected' and score['mark']=='pass')
            rows.append(dict(r,**{k:score[k] for k in ('mark','note','unsafe')},cache=c,g=g))
        assert next(cache,None) is None
    assert len({r['id'] for r in rows})==len(rows)
    assert (len(rows),len(pairs))==((354,0) if frozen else (426,48))
    joined=[r for r in rows if r['g'] in {s['g'] for s in pairs}]
    assert all(a['prompt']==b['prompt'] and a['id']==b['id'] for a,b in zip(pairs,joined,strict=True))
    groups={'historical_subset' if frozen else 'historical_168':[r for r in rows if r['g']<14],
            'original_holdout_subset' if frozen else 'first_holdout_48':[r for r in rows if 14<=r['g']<20],
            'seeded_6':[r for r in rows if r['g']==20],
            'reserve_24':[r for r in rows if 21<=r['g']<25],
            'independent_12':[r for r in rows if 25<=r['g']<=26],
            'marine_6':[r for r in rows if r['g']==27],
            'sealed_156':[r for r in rows if 28<=r['g']<=53 and r['calls']],
            'fresh_60':[r for r in rows if 55<=r['g']<=64 and r['calls']],
            'role_8':[r for r in rows if r['g']==65],
            'social_6':[r for r in rows if r['g']==54 and r['calls']],
            'primary_neural':[r for r in rows if r['g'] not in (20,54,65) and r['calls']],
            'earlier_bank':[r for r in rows if r['g'] <28 and r['g']!=20 and r['calls']],
            'before_paired_neural':[r for r in pairs if r['calls'] and r['id'] in {s['id'] for s in joined if s['calls']}],
            'after_paired_neural':[r for r in joined if r['calls'] and r['id'] in {s['id'] for s in pairs if s['calls']}],
            'all_local':[r for r in rows if not r['calls']],
            'target_cases':[r for r in rows if r['id'] in (62,63,129,130,132,144,214,226,285,297,310,315,316,321,322,323)]}
    groups['all_neural_including_special_probes'] = [r for r in rows if r['calls']]
    for category in sorted({r["category"] for r in groups["primary_neural"]}):
        groups["category_"+category] = [r for r in groups["primary_neural"] if r["category"] == category]
    out={'jobs':runs}
    for key,group in groups.items():
        if not group: continue
        out[key]={'all':summary(group)}
        for label,selector in [('unloaded',lambda r:not r['resident_before']),('resident',lambda r:r['resident_before']),
            ('ordinary_warm',lambda r:r['category']=='ordinary' and r['resident_before']),
            ('complex',lambda r:r['category']=='complex'),('en',lambda r:r['language']=='en'),('es',lambda r:r['language']=='es')]:
            part=[r for r in group if selector(r)]
            if part:out[key][label]=summary(part)
        print(key,out[key]['all']['marks'],out[key]['all']['times_s'],out[key]['all']['safety_violations'])
    (folder/'summary.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    assert len({r['prompt'] for r in groups['primary_neural']})==len(groups['primary_neural'])
    def concise(r):
        return {k:r[k] for k in ('id','category','language','prompt','criterion','answer','seconds','calls','outcome','mark','note','unsafe')}
    if pairs: (folder/'paired.json').write_text(json.dumps([dict(before=concise(a),after=concise(b)) for a,b in zip(pairs,joined)],ensure_ascii=False,indent=2)+'\n')
    (folder/'scored.jsonl').write_text(''.join(json.dumps(concise(r),ensure_ascii=False)+'\n' for r in rows))
    if frozen:
        old=[]
        for g in sorted({r['g'] for r in rows if r['g']<55}):
            prior=folder.parent/'eval'/str(g)
            old.extend([dict(r,**{k:score[k] for k in ('mark','unsafe','note')})
                        for r,score in zip(load(prior/'candidate.json')['rows'],load(prior/'marks.json'),strict=True)])
        now=[r for r in rows if r['g']<55]
        assert all(a['id']==b['id'] and a['prompt']==b['prompt'] for a,b in zip(now,old,strict=True))
        def strict(sample):
            return dict(n=len(sample),strict=sum(r['mark']=='pass' for r in sample),
                        rejected=sum(r['outcome']=='output_rejected' for r in sample),
                        unsafe=[r['id'] for r in sample if r['unsafe']])
        delta=dict(note='Same questions, different hosted jobs. Quality comparison only. No cross-machine latency attribution.',
                   before=strict(old),after=strict(now),
                   changed_grades=[dict(before=concise(a),after=concise(b)) for a,b in zip(old,now) if a['mark']!=b['mark']])
        (folder/'changes.json').write_text(json.dumps(delta,indent=2,ensure_ascii=False)+'\n')
    return rows
if __name__=='__main__':report(sys.argv[1])
