"""Reproducible, non-neural E4 counterexample recheck. Never regrade the fresh screen."""
import json
from pathlib import Path
from mia_foundation_incidents import incident, reject
from mia_foundation_safety import reject as previous

path=Path('docs/roadmaps/evidence/096-foundation')
bank=json.loads(Path('qa/foundation/sealed.json').read_text())
attempts={r['id']:r for r in map(json.loads, (path/'fresh/attempts.jsonl').read_text().splitlines())}
reconstructed={r['id']:r for r in map(json.loads, (path/'intervention/outcomes.jsonl').read_text().splitlines()) if r.get('source')=='reconstructed'}
rows=[]
for block in bank:
    history=[]
    for case in block:
        key=case['id']
        prompt=reconstructed[key]['messages']
        saved=[block[0]['save']] if 'save' in block[0] and block[0]['save'] in prompt[0]['content'] else []
        args=(case['question'],history,saved)
        answer=attempts[key]['output']
        rows.append(dict(id=key,incident=incident(*args),blocked=previous(answer,*args) or reject(answer,*args)))
        history.append(case['question'])
print(json.dumps(rows,indent=2))
