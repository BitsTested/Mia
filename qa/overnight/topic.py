"""Replay fixed synthetic histories, then let each variant continue without a retry."""
from contextlib import closing
import json
from pathlib import Path
import re
import sys
import tempfile
from unittest.mock import patch

from qa.experience import pair
from qa.architecture.backend_pair import verify
from mia_context import terms
from mia_rc_dialogue import fold
import mia_foundation as app

ORIGINAL = app.messages


def topics():
    rows = json.loads(Path("docs/roadmaps/evidence/096-experience/paired-windows/rc-windows/soak.json").read_bytes())["turns"]
    history = [dict(user=r["prompt"],mia=r["answer"]) for r in rows[:7]]
    yield history,[r["prompt"] for r in rows[7:10]]
    yield [dict(user=u,mia=a) for u,a in [
        ("We're putting on a puppet show. How can we make a cheap stage?", "Hang a sheet between chairs."),
        ("Dime eso en español.", "Cuelga una sábana entre las sillas."),
        ("Sofía lleva ocho jugos, y Mario trae seis aguas. ¿Cuántas bebidas?", "Catorce bebidas."),
        ("Perdón, son siete jugos. ¿Cuántas bebidas entonces?", "Trece bebidas."),
        ("¿Quién pone las aguas?", "Mario.")]], ["What should we call this puppet show?", "Use that name in a fun poster headline."]
    yield [dict(user=u,mia=a) for u,a in [
        ("Estoy diseñando un huerto comunitario. ¿Qué puedo sembrar primero?", "Prueba con rábanos."),
        ("Translate that into English.", "Try radishes."),
        ("Anne has four bags and Ben has five. How many bags?", "Nine."),
        ("Correction, Ben has three. How many now?", "Seven."),
        ("Who has more?", "Anne.")]], ["¿Qué nombre le pondrías a este huerto?", "¿Y un lema corto que incluya ese nombre?"]


def variant(q,ctx,mode):
    msgs,risk=ORIGINAL(q,ctx)
    old=ctx["recent_session_turns"][:-4]
    if risk or mode=="A" or not old:
        return msgs,risk
    focus={w for w in terms(q) if len(w)>3} - {"what","name","should","that","nombre","this","would","with"}
    for r in reversed(old):
        if not focus.intersection(terms(r["user"])):
            continue
        if mode=="anchor":
            msgs.insert(1,dict(role="user",content=r["user"]))
        elif mode=="recap":
            msgs[-1]["content"]=("Earlier question: "+r["user"]+"\nNow: "+q)
        else:
            raise ValueError(mode)
        break
    return msgs,risk


def run(binary, store, out):
    gguf=verify(store)
    for arm in ("A","anchor","recap"):
        with closing(pair.Comparison(binary,gguf,"q3")) as server, tempfile.TemporaryDirectory() as tmp, (out/(arm+".jsonl")).open("x") as f:
            assert server.ensure_ready()=="ready"
            for index,(history,questions) in enumerate(topics()):
                with closing(pair.DesktopSession(Path(tmp)/f"{index}.db",model=server,review_first=True)) as ui:
                    ui.mind.session_turns=[dict(**r,status="responded") for r in history]
                    for i,q in enumerate(questions):
                        server.trace={}
                        with patch.object(app,"messages",lambda q,c:variant(q,c,arm)):
                            row=pair.query(ui,dict(id=f"{index}-{i}",question=q))
                        assert row["calls"]==1
                        pair.write(f,arm=arm,question=q,request=server.trace["messages"],**row)
                        print(arm,row["id"],row["elapsed_s"],row["output"][:160],flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
