"""Post-screen diagnosis only. Replay the synthetic prefix exactly. Never regrade Gate 3."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from qa.rc096.examine import DesktopSession,NativeModel,query,verify
from mia_foundation import messages, prepare
from mia_rc_native import _chatml
import mia_foundation as f

FOLDER=Path(__file__).resolve().parent
bank=json.loads(Path("qa/foundation/sealed.json").read_bytes())
original={r["id"]:r for r in map(json.loads,(FOLDER.parent/"fresh/attempts.jsonl").read_text().splitlines())}
binary,store,output=map(Path,sys.argv[1:])
assert sha256(binary.read_bytes()).hexdigest()==original["n01"]["engine_sha256"]
model=NativeModel(binary,verify(store))
cases = ["n10","n18","n41","n48"]
with closing(model), TemporaryDirectory() as tmp,output.open("x",encoding="utf8") as out:
    assert model.ensure_ready()=="ready"
    for j,i in enumerate(cases):
        # A single first-user report was excluded in the two sixth turns.
        # Always rebuild the same prefix from frozen answers. No new gold facts.
        arms=["frozen","users"]
        if i in ("n18","n48"):
            arms.insert(0 if i=="n18" else 2,"restore")
        if j%2:
            arms.reverse()
        block=bank[original[i]["block"]]
        for arm in arms:
            with closing(DesktopSession(Path(tmp)/(i+arm+".db"),model=model,review_first=True)) as session:
                for q in block:
                    if q.get("save"):
                        session.respond("/remember "+q["save"],lambda *_: None)
                    if q["id"]==i:
                        break
                    session.mind.remember_turn(q["question"],original[q["id"]]["output"])
                sent=[]
                def hook(text,context):
                    payload,risk=messages(text,context)
                    if arm in ("restore","users") and len(context["recent_session_turns"])>4:
                        assert len(context["recent_session_turns"])==5
                        payload.insert(1,dict(role="user",content=context["recent_session_turns"][0]["user"]))
                    if arm=="users":
                        payload=[m for m in payload if m["role"]!="assistant"]
                    sent.append(payload)
                    return payload,risk
                with patch.object(f,"messages",hook):
                    r=query(session,q)
                r.update(arm=arm,messages=sent,server=model.diagnostics())
                print(json.dumps(r,ensure_ascii=False),file=out,flush=True)
                print(i,arm,r["elapsed_s"],r["turn"],flush=True)
