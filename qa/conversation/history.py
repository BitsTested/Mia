"""Fixed historical reports, one real completion on the corrected version per question."""
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import mia_foundation
from qa.conversation.study import seed
from qa.conversation.report import BASE
from qa.rc096.examine import DesktopSession, NativeModel, query, verify


def run(binary,store,out,*keys):
    digest=json.loads((BASE/"frozen.json").read_bytes())["checkpoint"]
    subprocess.run(['git','diff','--quiet',digest,'--','mia_*.py','mia_desktop.pyw'],check=True)
    with closing(NativeModel(binary,verify(store))) as model,TemporaryDirectory() as tmp,out.open("x") as f:
        assert model.ensure_ready()=="ready"
        for key in keys or ("q29","q36","q05","q13","q39"):
            q,previous,saved=seed(key)
            with closing(DesktopSession(Path(tmp)/(key+'.db'),model=model,review_first=True)) as ui:
                if saved and not q.get('save'):
                    ui.respond("/remember "+saved,lambda *_:None)
                    assert saved in ui.respond("/memory",lambda *_:None)["text"]
                for u,a in previous:
                    ui.mind.remember_turn(u,a)
                assert not q.get('save') or q['save']==saved
                original=mia_foundation.messages
                inputs=[]
                def trace(question,ctx):
                    messages,risk=original(question,ctx)
                    inputs.append(messages)
                    return messages,risk
                with patch.object(mia_foundation,"messages",trace):
                    result=query(ui,q)
                result.update(checkpoint=digest,question=q,server=model.diagnostics(),messages=inputs)
                print(json.dumps(result,ensure_ascii=False),file=f,flush=True)
                print(key,result["calls"],result["turn"],result["elapsed_s"],flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:4]), *sys.argv[4:])
