"""Diagnostic upper bound. Inject one known relevant synthetic record.
This bypasses retrieval and cannot earn a conversational or memory score.
"""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import lab

question = json.loads(Path('qa/rc096/held.json').read_bytes())[5][0]
assert question['id']=='h31' and question['save']
original = lab.d.select

def supply(question_text, context, previous, incident, *, native):
    assert question_text == question['question']
    return original(question_text,dict(context,relevant_memories=[dict(text=question['save'])]),
                    previous,incident,native=native)

with patch.object(lab.d,'select',supply):
    row = lab.cell(Path(sys.argv[1]),Path(sys.argv[2]),question,False)
row['experiment']['injected_report_at_selection'] = True
with Path(sys.argv[3]).open('x',encoding='utf8') as f:
    print(json.dumps(row,ensure_ascii=False),file=f)
