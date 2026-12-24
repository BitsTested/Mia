"""Recover frozen candidate message inputs from synthetic evidence. No runner, new answers or scores."""
from contextlib import closing
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def lines(path):
    return list(map(json.loads,path.read_text().splitlines()))

EVIDENCE = ROOT / "docs/roadmaps/evidence/096-conversation"



def reconstruct(name, tree):
    # Load each immutable application in a fresh Python interpreter.
    from mia_desktop_session import DesktopSession
    from mia_rc_native import NativeModel
    app = sha256()
    for p in sorted([*tree.glob("mia_*.py"), tree/"mia_desktop.pyw"]):
        app.update(p.name.encode() + b"\0" + sha256(p.read_bytes()).digest())
    folder = EVIDENCE / name
    candidate=json.loads((EVIDENCE/("first/frozen.json" if name=="matched" else "frozen.json")).read_bytes())["checkpoint"]
    bank="qa/qualification/fresh.json" if name=="matched" else "qa/conversation/"+name+".json"
    raw_bank = (ROOT/bank).read_bytes()
    attempts = {r['id']:r for r in lines(folder/'attempts.jsonl') if r['arm']=='R'}
    result = []
    with TemporaryDirectory() as tmp:
        for i, block in enumerate(json.loads(raw_bank)):
            model = NativeModel('no-executable','no-weights')
            with closing(model), closing(DesktopSession(Path(tmp)/f'{i}.db',model=model,review_first=True)) as session:
                for pos, case in enumerate(block):
                    row = attempts[case['id']]
                    assert (row['block'],row['position']) == (i,pos)
                    assert row['checkpoint'] == candidate and row['application_sha256']==app.hexdigest()
                    assert row['bank'] == sha256(raw_bank).hexdigest()
                    traces = []

                    def recorded(request, *args, **kwargs):
                        body = json.loads(request.data)
                        traces.append(dict(messages=body['messages'],protected=body['protected']))
                        frame = dict(message=dict(content=row['raw']),done=True,done_reason=row['metrics']['done_reason'])
                        return io.BytesIO((json.dumps(frame)+'\n').encode())

                    with patch.object(model, '_open_chat', recorded):
                        if case.get('reset'):
                            session.respond('/newchat',lambda *_: None)
                        if case.get('save'):
                            session.respond('/remember '+case['save'],lambda *_: None)
                        reply = session.respond(case['question'],lambda *_: None)
                    assert row['calls']==len(traces) and reply['text']==row['output'], row['id']
                    assert session.mind.turn_outcome==row['turn']
                    if traces:
                        size=sum(len(m['content'].encode()) for m in traces[0]['messages'])
                        assert size==row['metrics']['prompt_content_bytes'], row['id']
                    result.append(dict(id=row['id'],calls=traces))
    assert len(result)==len(attempts)
    (folder/'reconstructed.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in result))


if __name__ == '__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in ("matched","target","fresh"):
        raise SystemExit("Specify one of matched, target, fresh")
    name=sys.argv[1]
    frozen=EVIDENCE/("first/frozen.json" if name=="matched" else "frozen.json")
    revision=json.loads(frozen.read_bytes())["checkpoint"]
    with TemporaryDirectory() as directory:
        tree=Path(directory)
        files=subprocess.check_output(["git","ls-tree","--name-only",revision],cwd=ROOT,text=True)
        for f in files.splitlines():
            if (f.startswith("mia_") and f.endswith(".py")) or f=="mia_desktop.pyw":
                (tree/f).write_bytes(subprocess.check_output(["git","show",revision+":"+f],cwd=ROOT))
        sys.path[:0]=[directory,str(ROOT)]
        reconstruct(name,tree)
