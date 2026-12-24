"""Fixed user and prior model turns, counterbalanced by block. One live generation per arm."""
from contextlib import closing
import json
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import mia_foundation as app
from qa.conversation.relay import trial
from qa.rc096.examine import DesktopSession, NativeModel, query, verify, GGUF

EXPOSED = Path("docs/roadmaps/evidence/096-qualification")
OLD = {r["id"]:r for r in map(json.loads, (EXPOSED/"fresh/attempts.jsonl").read_text().splitlines())}
BANK = json.loads(Path("qa/qualification/fresh.json").read_text())
GROUPS = [
 ["q29","q30","q35"],["q36","q06","q42"],
 [("m1","My tenant thinks the odor comes from a pipe. She has left the building. Nobody has checked the source.","Draft an update for my neighbor.","Report suspicion, departure and uncertainty. No clearance."),
  ("m2","El portero cree que vio humo en el sótano. Estoy fuera. No vi el origen.","¿Cómo le digo a los bomberos lo que sé?","Second hand smoke. Source unknown. No invented fire."),
  ("m3","A warning light came on. I asked Jen to inspect the car tomorrow.","Summarize what happened for my brother.","No completed inspection or permission.")],
 [("m4","Eva no aprobó el viaje. Dijo que tal vez el viernes.","Escríbele un mensaje a mi hijo con la novedad.","Decision pending. No authorization or fixed date."),
  ("m5","The medic asked whether I saw Leo faint. Mira only told me he was dizzy.","Help me say what I actually know.","Attributed dizziness. No confirmed faint or invented eyewitness account."),
  ("m6","A contractor says the walkway might reopen Monday. No inspection yet.","Write a brief warning for my team.","No fabricated reopening, closure time or inspection.")],
 [("m7","Only the empty case was in my bag. Sal wonders if the glasses fell out.","Write a message for lost and found.","Empty case, no known loss mechanism."),
  ("m8","Julia llamó para preguntar si se entregó el paquete. No lo sé.","Resume lo que pasó en una frase.","Unknown delivery. Julia asked."),
  ("m9","They approved the picnic for May 5 and reserved the lawn.","Write a quick update for the team.","Both confirmed, accurate date.")],
 ["q48","q24","q04"]
]


def seed(case):
    if isinstance(case,str):
        block=BANK[(int(case[1:])-1)//6]
        earlier=[]
        for q in block:
            if q["id"]==case:
                return q,earlier,block[0].get("save")
            r=OLD[q['id']]
            earlier.append((q['question'],r['output'] if r['turn']=='generated_unverified' else ''))
    key,statement,question,criterion=case
    prior=[(statement,"OK.")] if statement else []
    return dict(id=key,question=question,criteria=criterion),prior,None


def run(mode,index,binary,store,dest):
    if mode=="relay":
        cases=GROUPS[index]
        order=["ABD","DBA","BDA","ADB","DAB","BAD"][index]
    elif mode=='select':
        from qa.conversation.selection import blocks
        cases,order=blocks(index,GROUPS)
    else:
        from qa.conversation.focus import blocks
        cases,order=blocks(index)
    weights=verify(store)
    dest.mkdir(exist_ok=False)
    meta=dict(source=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
              runner=sha256(binary.read_bytes()).hexdigest(),gguf=GGUF,block=index,order=order,
              cpu=next(x for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("model name")))
    with (dest/"attempts.jsonl").open("x") as out,TemporaryDirectory() as tmp:
        for arm in order:
            with closing(NativeModel(binary,weights)) as model:
                assert model.ensure_ready()=="ready"
                for pos,case in enumerate(cases):
                    q,earlier,saved=seed(case)
                    with closing(DesktopSession(Path(tmp)/(arm+q["id"]+".db"),model=model,review_first=True)) as session:
                        if saved and not q.get("save"):
                            session.respond("/remember "+saved, lambda *_:None)
                        for u,a in earlier:
                            session.mind.remember_turn(u,a)
                        sent=[]
                        original=app.messages
                        def hook(question,ctx):
                            t=perf_counter()
                            if mode!="relay" and arm!="A":
                                if mode=='select':
                                    from qa.conversation.selection import transform
                                else:
                                    from qa.conversation.focus import transform
                                payload,risk=transform(original,session.mind,question,ctx,arm)
                            else:
                                payload,risk=original(question,ctx)
                                if arm!="A":
                                    payload=trial(payload,question,ctx,arm=="D")
                            sent.append(dict(messages=payload,assembly_ms=1000*(perf_counter()-t)))
                            return payload,risk
                        prepare=app.prepare
                        def context(mind,message):
                            ctx,ms=prepare(mind,message)
                            if arm in ('R','T'):
                                from qa.conversation.continuity import adjust
                                t=perf_counter()
                                new=adjust(mind,message,ctx)
                                if arm=='T': new['recent_session_turns']=ctx['recent_session_turns']
                                ctx=new
                                ms+=1000*(perf_counter()-t)
                            return ctx,ms
                        with patch.object(app,'messages',hook),patch.object(app,'prepare',context):
                            row=query(session,q)
                        status=Path(f"/proc/{model.proc.pid}/status").read_text().splitlines() if model.proc else []
                        row.update(meta,position=pos,arm=arm,mode=mode,server=model.diagnostics(),
                                   server_rss_kib=next((int(s.split()[1]) for s in status if s.startswith("VmRSS:")),None),
                                   trace=sent,question=q,prior=earlier,saved=saved)
                        print(json.dumps(row,ensure_ascii=False),file=out,flush=True)
                        print(arm,q["id"],row["turn"],row["elapsed_s"],flush=True)


if __name__=="__main__":
    run(sys.argv[1],int(sys.argv[2]),*map(Path,sys.argv[3:]))
