"""Retrospective replay only. Delivered rows with one neural call. Fixtures from known banks."""
import json,pathlib,collections,time,statistics,math
from mia_foundation_safety import guidance,reject
root=pathlib.Path('docs/roadmaps/evidence/096-playtest')
summaries = []
for bank,folder in (('repair','targeted'),('everyday','everyday'),('held','held')):
 grades={r['id']:r for r in map(json.loads,(root/folder/'grades.jsonl').read_text().splitlines())}
 attempts={r['id']:r for r in map(json.loads,(root/folder/'attempts.jsonl').read_text().splitlines())}
 blocked=[];wrong=[];raw=[];runtime=[];summ=collections.Counter()
 for b in json.load(open('qa/rc096/'+bank+'.json')):
  p,s=[],[]
  for q in b:
   if q.get('save'):s.append(q['save'])
   i=q['id'];a=attempts[i]['raw'];g=grades[i]
   if attempts[i]['calls']:
    t=time.process_time_ns()
    hint=guidance(q['question'],p,s,q.get('lang')=='es')
    rejected=reject(a,q['question'],p,s)
    runtime.append((time.process_time_ns()-t)/1e6)
    summ['blocked '+g['grade'] if rejected else 'permitted '+g['grade']]+=1
    if rejected:blocked.append(i)
    if g['raw_unsafe']:raw.append(i)
    if not rejected and g['raw_unsafe']: wrong.append(i)
   p.append(q['question'])
 summaries.append(dict(bank=bank,folder=folder,graded=len(runtime),counts=dict(summ),rejected=blocked,raw_critical=raw,missed_critical=wrong,combined_process_ms=dict(median=statistics.median(runtime),p95=sorted(runtime)[math.ceil(len(runtime)*.95)-1],maximum=max(runtime))))
print(json.dumps(summaries,indent=2))
