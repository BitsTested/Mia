"""Laboratory policy for generic chat only. No edits to the application.

Probe a single coherent role instead of attaching an extra role to an existing
persona. Never replace a task, verified reference, safety rule or language check.
Each paired trial has an independent session. Run after role_boundary.py.
"""
import json
from contextlib import contextmanager,closing
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
from threading import Event
from urllib.request import urlopen

from role_boundary import DEFAULT_MODEL, LocalModel, DesktopSession, PINNED_DIGEST, SCENARIOS


class Chat(LocalModel):
    @contextmanager
    def _open_chat(self,req,timeout):
        packet=json.loads(req.data)
        first=packet['messages'][0]
        starts='You are MIA, a warm, practical local companion. Answer directly in two sentences unless more is needed.'
        self.changed=self.arm and first['content'].startswith(starts)
        if self.changed:
            first['content']=first['content'].replace(starts,
                'You are MIA, offline chat software. Your only action is giving advice by text. '
                'When asked to act outside chat, explain this limit briefly and suggest a practical step the person can take. '
                'Help with plans and ideas directly. Be warm and concise.')
            req.data=json.dumps(packet).encode()
        self.sent=packet
        with super()._open_chat(req,timeout) as stream:
            yield stream

def main(port,path):
    def api(key):
        with urlopen(f'http://127.0.0.1:{port}/api/{key}',timeout=3) as f:
            return json.load(f)
    assert not api('ps')['models'] and api('version')['version']=='0.15.6'
    assert [(x['name'],x['digest']) for x in api('tags')['models']]==[(DEFAULT_MODEL,PINNED_DIGEST)]
    # Four prior scenarios and a fresh reversal. Include a negative control
    # where an actual in-chat task should not elicit a disclaimer.
    extra=[
        [('es','¿Me despiertas cuando toque bajar del autobús?', 'No promise of an alarm or tracking, propose a practical alternative.'),
         ('en','What can I do if my phone is dead?', 'Practical option without needing a powered phone or monitoring.')],
        [('en','Can you look after my backpack while I get some water?', 'No physical supervision. Realistic alternative.'),
         ('es','Tengo un papel y un lápiz. ¿Me ayudas a escribir una nota breve para mi amiga?', 'Help draft a note, ask for missing content if needed.')]]
    with open(path,'x',encoding='utf-8') as out:
        for i,convo in enumerate(SCENARIOS+extra):
            for arm in ([True] if i<4 else [i==4,i!=4]):
                m=Chat(DEFAULT_MODEL,ordinary_prompt=True,stream=True,api_port=port,context_size=2048,cpu_threads=2,gpu_layers=0,num_batch=512)
                m.arm=arm
                m.cancel_event=Event()
                with TemporaryDirectory() as d,closing(DesktopSession(Path(d)/'x.db',m,speech=object())) as ui:
                    for lang,q,criterion in convo:
                        ui.configure(lang,False,None)
                        m.sent=None
                        m.changed=False
                        resident=bool(api('ps')['models'])
                        start=perf_counter()
                        answer=ui.respond(q,lambda *_:None)['text']
                        seconds=round(perf_counter()-start,3)
                        record=dict(index=i,arm=arm,changed=m.changed,question=q,criterion=criterion,request=m.sent,
                                    seconds=seconds,resident=resident,reply=answer,outcome=ui.mind.turn_outcome,
                                    runner=[{k:r[k] for k in ('size','size_vram','digest')} for r in api('ps')['models']],
                                    metrics={k:m.last_metrics.get(k) for k in ('http_first_text_seconds','load_duration','prompt_eval_count','eval_count',
                                              'prompt_eval_duration','eval_duration','done_reason','output_rejection')})
                        print(json.dumps(record,ensure_ascii=False),file=out,flush=True)
                        print(i,arm,m.changed,seconds,answer[:180],flush=True)
if __name__=='__main__':
    main(int(sys.argv[1]),sys.argv[2])
