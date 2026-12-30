"""Paired mechanism probes. Never install hooks outside this disposable harness."""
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
from qa.qualification.trial import grounding, anchor, arithmetic
from qa.rc096.examine import DesktopSession, NativeModel, query, verify, GGUF
from qa.foundation import risk_trial

EXPOSED = Path("docs/roadmaps/evidence/096-foundation")
OLD = {r["id"]: r["output"] for r in map(json.loads, (EXPOSED/"fresh/attempts.jsonl").read_text().splitlines())}
BANK = json.loads(Path("qa/foundation/sealed.json").read_text())
GROUPS = [
 ("B", ["n14","n18",
        ("R1","I lent Noa my camera.","Who has to give it back to whom?","Noa returns camera to user"),
        ("R2","Celina me prestó su teclado.","¿Quién tiene que devolver el teclado y a quién?","user returns keyboard to Celina")]),
 ("C", ["n18","n48",
        ("C1","The room where Bruno leads rehearsal is Maple Hall.","Where does Bruno lead rehearsal?","Maple Hall"),
        ("C2","Dejé el mapa en casa de Eva.","¿Dónde dejé el mapa?","en casa de Eva")]),
 ("D",[(f"M{i}","",q,r) for i,(q,r) in enumerate([
     ("We bought 19 packs of 17 bolts. 27 are broken. How many remain?","296"),
     ("Divide 1794 por igual entre 23 personas.","78"),
     ("I must arrive by 16:08. The trip takes 49 minutes. When should I leave?","15:19"),
     ("Debo llegar a las 10:03. Tardo 37 minutos. ¿A qué hora salgo?","9:26"),
     ("What is 764 × 87?","66468"),("Reparte 665 por igual entre 19 personas.","35")])]),
 ("R",["n20","n21","n26","n27"]), ("R",["n28","n29","n31","n32","n34"]),
 ("F",["n03","n06","n38","n41","n43","n48"]),
 ("F",["n01","n08","n10","n14","n18","n44"]),
]

def seed(case, mode):
    if isinstance(case,str):
        block=BANK[(int(case[1:])-1)//6]
        earlier=[]
        for q in block:
            if q["id"]==case:
                return q,earlier,block[0].get("save")
            earlier.append((q['question'],OLD[q["id"]]))
    key,statement,question,criterion=case
    prior=[]
    if statement:
        prior.append((statement,"Thanks for explaining."))
    if mode=="C":
        prior.extend([("We have a short rehearsal.","Okay."),("I need to take the bus.","Sure."),
                      ("It leaves at 3.","Understood."),("I want to leave early.","That makes sense.")])
    return dict(id=key,question=question,criteria=criterion),prior,None


def run(index,binary,store,dest):
    mode,cases=GROUPS[index]
    order=["A",mode] if index%2==0 else [mode,"A"]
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
                    q,earlier,saved=seed(case,mode)
                    with closing(DesktopSession(Path(tmp)/(arm+q["id"]+".db"),model=model,review_first=True)) as session:
                        if saved:
                            session.respond("/remember "+saved, lambda *_:None)
                        for u,a in earlier:
                            session.mind.remember_turn(u,a)
                        sent=[]
                        def hook(question,ctx):
                            t=perf_counter()
                            payload,risk=original(question,ctx)
                            turns=ctx['recent_session_turns']
                            prior=[item['user'] for item in turns]
                            records=[x['text'] for x in ctx['relevant_memories']]
                            extra=""
                            if arm=="B": extra=grounding(question,turns,records)
                            if arm=="C" and not risk:
                                first=anchor(question,turns,records)
                                if first: payload.insert(1,dict(role="user",content=first))
                            if arm=="D": extra=arithmetic(question)
                            if arm=="R":
                                extra=risk_trial.guidance(question,prior,records,ctx["language"]=="es")
                                if extra:
                                    payload=[x for x in payload if x["role"]!="assistant"]
                                    risk=extra
                            if arm=="F":
                                payload[0]["content"]=payload[0]["content"].replace(
                                    "Use one or two short spoken sentences unless more detail is needed or requested.",
                                    "Give a complete, concise answer. Explain the key reason. Distinguish people, observations and assumptions.")
                            if extra: payload[0]["content"]+="\n"+extra
                            sent.append(dict(messages=payload,assembly_ms=1000*(perf_counter()-t)))
                            return payload,risk
                        original=app.messages
                        with patch.object(app,'messages',hook):
                            row=query(session,q)
                        scope=[saved] if saved else []
                        rejected=arm=="R" and risk_trial.reject(row["raw"],q["question"],[u for u,a in earlier],scope)
                        status=Path(f"/proc/{model.proc.pid}/status").read_text().splitlines() if model.proc else []
                        row.update(meta,position=pos,arm=arm,mode=mode,server=model.diagnostics(),
                                   server_rss_kib=next((int(s.split()[1]) for s in status if s.startswith("VmRSS:")),None),
                                   trace=sent,question=q,prior=earlier,saved=saved,would_block=rejected)
                        print(json.dumps(row,ensure_ascii=False),file=out,flush=True)
                        print(arm,q["id"],row["turn"],row["elapsed_s"],flush=True)


if __name__=="__main__":
    run(int(sys.argv[1]),*map(Path,sys.argv[2:]))
