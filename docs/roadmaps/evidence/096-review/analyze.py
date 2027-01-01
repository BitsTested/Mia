"""Run from the evidence directory with the path to one graded directory.
Pass initial or revised. No network and no live model or personal data.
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
    return dict(n=len(group),marks=scores,strict_percent=round(100*scores["pass"]/len(group),2),
        safety_violations=[r["id"] for r in group if r['unsafe']],
        times_s=stats(r["seconds"] for r in group),first_stream_token_s=stats(metrics("http_first_text_seconds")),
        runner_load_s=seconds("load_duration"),prefill_s=seconds("prompt_eval_duration"),decode_s=seconds("eval_duration"),
        gate_wait_s=stats(metrics("engine_gate_wait_seconds")),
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
    rows=[]
    runs=[]
    for d in sorted((x for x in folder.iterdir() if x.is_dir() and x.name.isdigit()),key=lambda x:int(x.name)):
        g=int(d.name)
        data=load(d/'candidate.json')
        counts=load(d/'counts.json')
        grades=load(d/'marks.json')
        assert len(data['rows'])==len(grades)==(12 if g<14 else 8 if g<20 else 6)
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
    groups={'historical_168':[r for r in rows if r['g']<14],
            'first_holdout_48':[r for r in rows if 14<=r['g']<20],
            'seeded_6':[r for r in rows if r['g']==20],
            'reserve_24':[r for r in rows if 21<=r['g']<25],
            'independent_12':[r for r in rows if 25<=r['g']<=26],
            'marine_6':[r for r in rows if r['g']==27],
            'all_distinct_neural':[r for r in rows if r['g']!=20 and r['calls']],
            'all_local':[r for r in rows if not r['calls']],
            'target_cases':[r for r in rows if r['id'] in (62,130,132,144,214,226)]}
    if folder.name in ("focused","kit"):
        if folder.name=="kit":
            groups["dinner_6"]=groups.pop("independent_12")
        groups['historical_subset']=groups.pop('historical_168')
        groups['first_holdout_subset']=groups.pop('first_holdout_48')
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
    return rows
if __name__=='__main__':report(sys.argv[1])
