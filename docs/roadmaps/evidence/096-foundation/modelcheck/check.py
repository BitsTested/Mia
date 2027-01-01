"""From repo root, set PYTHONPATH=. and pass compiled render.go plus path to *.tmpl from the pinned registry."""
from pathlib import Path
import hashlib,json,subprocess,sys
from qa.foundation import models as m

def sha(data):
    return hashlib.sha256(data).hexdigest()
rows=[]
for i in [0,1,2,4]:
    tag=list(m.INVENTORY)[i]
    pin=m.REGISTRY_TEMPLATES[tag]
    src=Path(sys.argv[2])/f'{i}.tmpl'
    assert sha(src.read_bytes())==pin
    assert any(x['mediaType'].endswith('.template') and x['digest']=='sha256:'+pin for x in m.INVENTORY[tag]['layers'])
    suite=[m.messages(tag,q,*ctx) for _,_,q,_,*ctx in m.CASES]
    raw=subprocess.check_output([sys.argv[1],src],input=json.dumps(suite).encode())
    outputs=[json.loads(x) for x in raw.splitlines()]
    for case,turns,go in zip(m.CASES,suite,outputs,strict=True):
        py=m.registry_prompt(tag,turns)
        if py!=go:
            print('Mismatch',tag,case[0],repr(py),repr(go));sys.exit(1)
        rows.append(dict(tag=tag,index=i,id=case[0],template_sha256=pin,go_sha256=sha(go.encode()),python_sha256=sha(py.encode())))
assert len(rows)==40
print(json.dumps(rows,indent=2))
