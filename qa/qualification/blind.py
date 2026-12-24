"""Build redacted reviewer rows and a separate join key from extracted CI artifacts."""
from pathlib import Path
import json,sys,random
m=Path(sys.argv[2])
t=sys.argv[1]
d=Path(sys.argv[3])/t
d.mkdir(parents=True, exist_ok=True)
key={};rng=random.Random(2391);allrows=[]
def include(block,arm,r,**info):
 k=json.dumps(info,sort_keys=True,ensure_ascii=False)
 key.setdefault(k,[]).append([block,arm,r["id"]])
if t=="models":
 for f in sorted((m/t).glob('native-*/models.json')):
  data=json.loads(f.read_bytes());(d/(f.parent.name+'.json')).write_bytes(f.read_bytes())
  for a in data["arms"]:
   for r in a["rows"]:
    include(data['candidate'],a['model'],r,input=r["messages"],criteria=r["criterion"],answer=r["answer"],incomplete=r['finish']!='stop')
else:
 bank=json.loads(Path('qa/qualification/'+('fresh' if t=='fresh' else 'development')+'.json').read_text())
 for f in sorted((m/t).glob('*/**/attempts.jsonl')):
  for r in map(json.loads,f.read_text().splitlines()):
   b=r['block'];arm="Q" if t=="fresh" else r.get("arm",f.parent.name)
   r.update(arm=arm);allrows.append(r)
   if t=='factors':
    criteria=r["question"]["criteria"]
    context=[r["saved"],r['prior'],r['question']["question"]]
   else:
    context=[dict(question=q['question'],save=q.get('save')) for q in bank[b][:r['position']+1]]
    criteria=bank[b][r['position']]['criteria']
   # Preserve the early review forms. They labeled direct answers without
   # a neural stop event as incomplete. Those never earn neural credit.
   early=t in ("first","factors")
   include(b,arm,r,input=context,criteria=criteria,answer=r['output'],raw=r['raw'] if r['output'].strip()!=r['raw'].strip() else '',incomplete=bool((early or r["calls"]) and (r["turn"]=="output_rejected" or r["failure"] or r["metrics"].get("done_reason")!="stop")))
 if allrows:(d/'attempts.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in allrows))
items=list(key.items());rng.shuffle(items);codes={};rows=[]
for i,(k,ids) in enumerate(items):
 code=("m" if t=="first" else t[0])+str(101+i)
 codes[code]=ids
 rows.append(dict(code=code,**json.loads(k)))
(d/"key.json").write_text(json.dumps(codes,indent=1)+'\n')
(d/"blind.jsonl").write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
(d/"sources.json").write_bytes((m/t/"sources.json").read_bytes())
print(len(items),sum(map(len,key.values())))
