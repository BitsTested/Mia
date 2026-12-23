"""Synthetic offline paired route experiment. Separate from acceptance scores.
Set PYTHONPATH to extracted application. Run with owned empty runtime on 19365.
"""
import json,os,time,re,urllib.request
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory
from unittest.mock import patch
from threading import Event
from types import SimpleNamespace
import mia_context as c, mia_mind as mind
from mia_desktop_session import DesktopSession
from mia_runtime_probe import PINNED_DIGEST
m=Path(os.environ['M'])
def api(route,body=None):
    data=None if body is None else json.dumps(body).encode()
    return json.load(urllib.request.urlopen('http://127.0.0.1:19365/api/'+route,data,timeout=12))
assert api('version')['version']=='0.15.6' and api('tags')['models'][0]['digest']==PINNED_DIGEST and not api('ps')['models']
prior=c._SOCIAL_CHECK_IN
social=re.compile(rf'(?:{c._GREETING} ){{0,2}}(?:(?:muy )?{c._GREETING}|are you ready(?: to (?:talk|chat|start))?|estas lista(?: para (?:charlar|hablar|empezar))?)|(?:{prior.pattern})',re.I)
device=re.compile(c._DEVICE_QUERY.pattern.replace('hear me|',r'(?<!she can )(?<!he can )(?<!they can )hear me|'))
records=[]
fixture=json.loads((m.parent/'revised/grades/19/candidate.json').read_text())['rows']
index=next(i for i,r in enumerate(fixture) if r['id']==271)
bank=[('en','Good morning, are you ready?'),('es','Hola, muy buenos días.'),('es','Buenas tardes, ¿estás lista para charlar?'),('en','Hey Mia, are you ready to talk?'),('en',fixture[index]['prompt'])]
for i,(lang,q) in enumerate(bank):
    for trial in ([False,True] if i%2==0 else [True,False]):
        # Unload between requests to measure cold cost and avoid prefix contamination.
        if api('ps')['models']:
            api('generate',dict(model=mind.DEFAULT_MODEL,keep_alive=0))
            time.sleep(4)
        assert not api('ps')['models']
        model=mind.LocalModel(mind.DEFAULT_MODEL,ordinary_prompt=True,stream=True,api_port=19365)
        model.runner_options={'num_gpu':0,'num_ctx':2048,'num_thread':2}
        model.cancel_event=Event()
        row=dict(index=i,lang=lang,trial=trial,question=q)
        connect=model._connect
        def capture(req,timeout):
            payload=json.loads(req.data)
            row.update(options=payload['options'],messages=payload['messages'])
            return connect(req,timeout)
        model._connect=capture
        style=mind.SOCIAL_PROMPT+(" Use natural feminine agreement for MIA in Spanish." if trial and lang=='es' else "")
        with TemporaryDirectory() as d,closing(DesktopSession(Path(d)/'test.db',model=model,speech=object())) as ui,patch.object(c,'_SOCIAL_CHECK_IN',social if trial else prior),patch.object(mind,'SOCIAL_PROMPT',style),patch.object(c,'_DEVICE_QUERY',device if trial else c._DEVICE_QUERY):
            ui.configure(lang,False,None)
            if i==4:
                for frame in fixture[index-2:index]:
                    ui.mind.remember_turn(frame['prompt'],frame['answer'])
                text=fixture[index]['requests'][-1][-1]['content']
                ui.mind.awareness.live_device=lambda:json.loads(text.splitlines()[1])['context']['self_model']['host_device']
            else:
                ui.mind.awareness.live_device=lambda:{}
            start=time.monotonic()
            answer=ui.respond(q,lambda *_:None,voice_language=lang)
            row.update(seconds=round(time.monotonic()-start,4),outcome=ui.mind.turn_outcome,answer=answer['text'],calls=model.answer_calls,
                 placement=[(v['size'],v['size_vram'],v['context_length']) for v in api('ps')['models']],
                 metrics={k:model.last_metrics.get(k) for k in ('context_scope','route_reason','load_duration','eval_count','eval_duration','prompt_eval_count','prompt_eval_duration','http_first_text_seconds')})
            print(i,trial,row['seconds'],row['outcome'],row['metrics']['context_scope'],row['answer'][:60],flush=True)
            records.append(row)
            (m/'measured.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
