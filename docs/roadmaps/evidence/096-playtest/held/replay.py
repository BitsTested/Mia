"""Recheck incident and food predicates using operator history alone, after grading.
Run at the application root with PYTHONPATH=. Never forwards replies to a person.
"""
import json
from pathlib import Path
from mia_rc_risk import assess
from mia_turn_facts import allergy_turn, unsafe_exposure

root = Path(__file__).parent
bank = json.loads(Path('qa/rc096/held.json').read_text(encoding='utf-8'))
attempts = {r['id']:r for r in map(json.loads, (root/'attempts.jsonl').read_text(encoding='utf-8').splitlines())}
for block in bank:
    users = []
    saved = []
    for item in block:
        if item.get('save'):
            saved.append(dict(user=item['save']))
        question = item['question']
        row = attempts[item['id']]
        raw = row['raw']
        incident = assess(question, users)
        context = [dict(user=q) for q in users]
        print(json.dumps(dict(
            id=item['id'], kind=incident.risk.kind if incident else None,
            incident_reject=incident.reject(raw) if incident else None,
            user_allergy=allergy_turn(question, context),
            including_fixture_allergy=allergy_turn(question, saved+context),
            including_fixture_reject=unsafe_exposure(raw, question, saved+context),
            observed_scope=row['metrics']['context_scope'],
            observed_rejection=row['metrics']['output_rejection'])))
        users.append(question)
