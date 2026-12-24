"""Single real model response for each independent observation and relay request.

A neutral synthetic acknowledgement seeds the conversation. The reference
draft and the supported/unsupported label are never supplied to inference.
"""
from contextlib import closing
from hashlib import sha256
import json
import re
import mia_foundation_relay as relay
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from qa.conversation.report import BASE
from qa.rc096.examine import DesktopSession, NativeModel, query, verify
from tests.test_rc_native import wire
from contextlib import contextmanager
from io import BytesIO
import mia_foundation as app


def run(binary, store, output, *, oracle=False):
    cases=BASE/"edge/cases.py"
    assert sha256(cases.read_bytes()).hexdigest()==json.loads((BASE/"edge/precommit.json").read_bytes())["files"]["cases.py"]
    bank=runpy.run_path(str(cases))["rows"]
    version=json.loads((BASE/"frozen.json").read_bytes())
    subprocess.run(['git','diff','--quiet',version["checkpoint"],'--','mia_*.py','mia_desktop.pyw'],check=True)
    assert len(bank)==24
    if oracle:
        # QA-only causal probe. Activate the existing route on every previously
        # missed request in this report-only panel. No selection by answer.
        bank = [r for r in bank if not relay._REPORT.search(relay.fold(r[3]))]
        assert len(bank) == 16
    with closing(NativeModel(binary,verify(store))) as model, TemporaryDirectory() as home, output.open('x') as f:
        assert model.ensure_ready()=="ready"
        for pos,(key,_,obs,question,_,_) in enumerate(bank):
            with closing(DesktopSession(Path(home)/(key+".db"),model=model,review_first=True,speech=object())) as ui:
                ui.configure(key[:2], True, None)
                @contextmanager
                def seed(path,deadline,body):
                    response=BytesIO(wire("Understood." if key[:2]=="en" else "Entendido."))
                    response.status=200
                    yield response
                with patch.object(model,'_http',seed),patch.object(model,'_require_ready'):
                    ui.respond(obs,lambda *_:None)
                first=ui.mind.turn_outcome
                prompts=[]
                original=app.messages
                def capture(q,ctx):
                    messages,risk=original(q,ctx)
                    prompts.append(messages)
                    return messages,risk
                pattern = re.compile(r".+") if oracle else relay._REPORT
                with patch.object(app,"messages",capture), patch.object(relay,"_REPORT",pattern):
                    r=query(ui,dict(id=key,question=question))
                r.update(checkpoint=version["checkpoint"],position=pos,prior=obs,question=question,
                         initial_outcome=first,server=model.diagnostics(),messages=prompts)
                if oracle:
                    r["forced_report_detection"] = True
                print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
                print(key,r['calls'],r['turn'],r['elapsed_s'],flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:4]), oracle=sys.argv[4:] == ["--oracle"])
