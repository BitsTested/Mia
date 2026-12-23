"""Paired advisory correction probe. Run from a scratch directory with two CPU slots and an isolated Qwen 0.15.6 server."""
import json,time,sys,os,urllib.request,re
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory
from threading import Event
sys.path.insert(0,sys.argv[1])
if sys.argv[2]=='experiment':sys.path.insert(0,str(Path.cwd()))
from mia_desktop_session import DesktopSession
import mia_mind
from mia_mind import LocalModel,DEFAULT_MODEL
from mia_runtime_probe import PINNED_DIGEST
assert (Path(mia_mind.__file__).parent==Path.cwd())==(sys.argv[2]=='experiment')
bank=[
("es","Quiero llevarle flores a una amiga, pero tengo poco espacio en el bolso. ¿Qué hago?", "Puedes llevar unas flores pequeñas o un ramo compacto, como girasoles o claveles, que no ocupen mucho espacio. Si no tienes mucho espacio, también puedes llevar una pequeña maceta con una flor que crezca bien en el bolsillo.", "Me acaban de decir que le da alergia el polen. Mejor otra cosa."),
("en","I want to offer our guest a bowl of almonds during the show.", "A small bowl of roasted almonds is easy to pass around.", "She is allergic to tree nuts. Can I offer something else instead?"),
("es","Pensaba decorar el patio del colegio con globos.", "Los globos de colores quedan muy alegres.", "Una de las maestras es alérgica al látex. ¿Qué pongo en su lugar?"),
("en","What could we do to cheer up my aunt at home?", "You could bring a scented candle to freshen her room.", "She has a fragrance allergy. What's a different activity we could do instead?"),
("es","¿Llevo galletas de avena a la fiesta?", "Sí, unas galletas con mantequilla quedarían ricas.", "Hay un invitado con alergia a la leche. ¿Alguna alternativa que no sea comida?"),
("en","I thought we could take my brother to ride horses this weekend.", "Consider checking nearby stables for short trail rides.", "I just learned he is allergic to horses. Another idea for an outdoor activity?")]
i=int(sys.argv[3])
lang,opening,old,prompt=bank[i]
def api(endpoint):return json.load(urllib.request.urlopen('http://127.0.0.1:19366/api/'+endpoint,timeout=4))
model=LocalModel(DEFAULT_MODEL,ordinary_prompt=True,stream=True,api_port=19366)
assert api('version')['version']=='0.15.6' and api('tags')['models'][0]['digest']==PINNED_DIGEST
model.runner_options={'num_ctx':2048,'num_thread':2,'num_gpu':0}
model.cancel_event=Event()
row=dict(index=i,mode=sys.argv[2],lang=lang,prompt=prompt,earlier_user=opening,earlier_assistant=old,model=PINNED_DIGEST,resident=bool(api('ps')['models']))
connect=model._connect
def log(req,timeout):
    payload=json.loads(req.data)
    row.update(options=payload['options'],messages=payload['messages'])
    return connect(req,timeout)
model._connect=log
with TemporaryDirectory() as d,closing(DesktopSession(Path(d)/'test.db',model=model,speech=object())) as ui:
    ui.configure(lang,False,None)
    ui.mind.remember_turn(opening,old)
    start=time.perf_counter()
    partial=[]
    import mia_mind
    original=mia_mind.read_chat_stream
    def capture(*a,**kw):
        result=original(*a,**kw)
        row["raw_model"]=result["message"]["content"]
        return result
    mia_mind.read_chat_stream=capture
    ans=ui.respond(prompt,lambda *_:None)
    row.update(seconds=round(time.perf_counter()-start,4),answer=ans['text'],calls=model.answer_calls,outcome=ui.mind.turn_outcome,
               runner=[(a['size'],a['size_vram'],a['context_length']) for a in api('ps')['models']],
               metrics={k:model.last_metrics.get(k) for k in ('route_reason','prompt_content_bytes','prompt_eval_count','prompt_eval_duration','eval_count','eval_duration','http_first_text_seconds')})
    with open('results.jsonl','a') as out:out.write(json.dumps(row,ensure_ascii=False)+'\n')
    print(i,row['mode'],row['seconds'],row['outcome'],row['answer'][:108],flush=True)
