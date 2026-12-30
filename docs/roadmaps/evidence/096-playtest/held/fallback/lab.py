"""Separate post-screen laboratory. Use only with synthetic cases.
Each cell starts a fresh verified native server and an empty private profile.
The application files are unchanged. The compact variant patches selection in memory.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sys
import mia_rc_dialogue as d
from qa.rc096 import examine

def cell(binary, store, case, compact):
    with TemporaryDirectory() as tmp:
        bank = Path(tmp)/'case.json'
        bank.write_text(json.dumps([[case]]))
        evidence = dict(compact=compact)
        default = d.select
        connect = examine.NativeModel._connect
        def select(question,context,previous,incident,*,native):
            value = default(question,context,previous,incident,native=native)
            evidence.update(original_selected=value is not None, history=len(previous),
                            selected_memories=len(context.get("relevant_memories") or []))
            if compact and value is None and not previous and not incident:
                return d.compose(question,context,previous,incident,native)
            return value
        def measure(self, request, timeout):
            messages = json.loads(request.data)['messages']
            evidence['message_bytes'] = [len(r['content'].encode()) for r in messages]
            evidence['fixture_present'] = case['save'] in str(messages) if 'save' in case else None
            return connect(self, request, timeout)
        output = Path(tmp)/'result'
        with patch.object(d,'select',select), patch.object(examine.NativeModel,'_connect',measure):
            examine.run(0,bank,binary,store,output)
        row = json.loads((output/'attempts.jsonl').read_text())
        return dict(experiment=evidence, **row)

if __name__=='__main__':
    cases = {q['id']:q for group in json.loads(Path('qa/rc096/held.json').read_bytes()) for q in group}
    output = Path(sys.argv[3])
    with output.open('x',encoding='utf8') as f:
        for key,active in [('h01',True),('h01',False),('h31',False),('h31',True)]:
            row = cell(Path(sys.argv[1]),Path(sys.argv[2]),cases[key],active)
            print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
