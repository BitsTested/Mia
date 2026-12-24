"""Recover frozen candidate message inputs from synthetic evidence. No runner, new answers or scores."""
from contextlib import closing
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mia_desktop_session import DesktopSession
from mia_rc_native import NativeModel
from qa.qualification.report import EVIDENCE, CANDIDATE, ROOT, lines


def reconstruct(name):
    app = sha256()
    for p in sorted([*ROOT.glob("mia_*.py"), ROOT/"mia_desktop.pyw"]):
        app.update(p.name.encode() + b"\0" + sha256(p.read_bytes()).digest())
    folder = EVIDENCE / name
    filename = 'fresh' if name == 'fresh' else 'development'
    raw_bank = (ROOT/'qa/qualification'/f'{filename}.json').read_bytes()
    attempts = {r['id']:r for r in lines(folder/'attempts.jsonl') if r['arm']=='Q'}
    result = []
    with TemporaryDirectory() as tmp:
        for i, block in enumerate(json.loads(raw_bank)):
            model = NativeModel('no-executable','no-weights')
            with closing(model), closing(DesktopSession(Path(tmp)/f'{i}.db',model=model,review_first=True)) as session:
                for pos, case in enumerate(block):
                    row = attempts[case['id']]
                    assert (row['block'],row['position']) == (i,pos)
                    assert row['checkpoint'] == CANDIDATE and row['application_sha256']==app.hexdigest()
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
    for folder in sys.argv[1:]:
        assert folder in ('confirmed','fresh')
        reconstruct(folder)
