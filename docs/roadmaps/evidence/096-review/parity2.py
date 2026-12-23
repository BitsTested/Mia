"""Offline request and output parity for the groups omitted by the last focused CI.
Run at the application source root with that tree first on PYTHONPATH.
Pass the revised evidence directory and output file. No runtime is started.
"""
from contextlib import closing
from io import BytesIO
import json,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, DEFAULT_MODEL
out=[]
for g in (0,1,3,4,6,7,8,9,16,17,19):
    d=Path(sys.argv[1])/str(g)
    if not (d/'candidate.json').exists():
        continue
    data=json.loads((d/'candidate.json').read_text(encoding='utf8'))
    model=LocalModel(DEFAULT_MODEL,ordinary_prompt=True,stream=True)
    quiet=lambda *_: None
    with TemporaryDirectory() as folder,closing(DesktopSession(Path(folder)/'trial.db',model=model,speech=object())) as ui:
        for f in ("My full name is Izzy S. Jones.","My favorite music is jazz.","My favorite color is red.","I have a cat named Vega.","I work in a library.","I have a blue bike."):
            ui.respond("/remember "+f,quiet)
        for j,row in enumerate(data['rows']):
            if not j or (g<10 and j%4==0):ui.mind.clear_context()
            ui.configure(row['language'],False,None)
            if row['calls']:model.runner_options=dict(row['options'][0])
            reply=row['raw_model'][0] if row['raw_model'] else ""
            chat=BytesIO(json.dumps(dict(message=dict(content=reply),done=True,done_reason=row['metrics'].get('done_reason') or 'stop')).encode()+b'\n')
            # The hosted QA VM reports its own hardware. Inject only this
            # recorded observation where a request contained one, never
            # the user message, route, session or assembled context. Runner
            # settings and completion text are restored above.
            device=None
            for request in row['requests']:
                text=request[-1]['content']
                if text.startswith("Local reference data (JSON):") and '"host_device":' in text:
                    device=json.loads(text.splitlines()[1])['context']['self_model']['host_device']
            from contextlib import nullcontext
            fixed=patch.object(ui.mind.awareness, 'live_device', return_value=device) if device else nullcontext()
            with fixed, patch.object(model,'_connect',return_value=chat) as wire:
                ans=ui.respond(row['prompt'],quiet)
            requests=[json.loads(c.args[0].data) for c in wire.call_args_list]
            item=dict(id=row['id'],group=g,recorded_host=bool(device),payload=[r['messages'] for r in requests]==row['requests'],
                      outcome=ui.mind.turn_outcome==row['outcome'],answer=ans['text']==row['answer'],
                      prediction_budget=[r['options']['num_predict'] for r in requests]==[r['num_predict'] for r in row['options']])
            out.append(item)
bad=[r for r in out if not all(r[k] for k in ('payload','outcome','answer','prediction_budget'))]
print(len(out),'comparisons,',len(bad),'mismatches',bad[:4])
Path(sys.argv[2]).write_text(json.dumps(dict(comparisons=out,differences=bad),indent=2)+'\n',encoding='utf8')
