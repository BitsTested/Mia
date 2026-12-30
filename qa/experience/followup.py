"""Post-mortem on a missed status update. This code does not ship in MIA.

Preselect the second user turn at evaluation time. Change only eligibility
for status_draft, keeping both the original text and all output checks.
"""
from pathlib import Path
from contextlib import contextmanager
import json
import subprocess
import sys
from unittest.mock import patch
import mia_foundation
import mia_foundation_relay
from qa.experience import pair


class Allow:
    def search(self, text):
        return True


@contextmanager
def eligible(arm):
    if arm=="candidate":
        yield
        return
    assert arm=="force-report"
    current=mia_foundation.status_draft
    def force(messages,question,spanish):
        if sum(m["role"]=="user" for m in messages)!=2:
            return current(messages,question,spanish)
        # Pretend the request was perfectly classified as an inspection
        # report. Keep uncertainty, length, exclusions and verification.
        with patch.object(mia_foundation_relay,"_BULLETIN", Allow()), \
             patch.object(mia_foundation_relay,"_REPORT", Allow()):
            import re
            search = re.search
            def eligible_noun(pattern, *args, **kwargs):
                if isinstance(pattern,str) and "text|warning|notice|message|email" in pattern:
                    return True
                return search(pattern,*args,**kwargs)
            with patch.object(mia_foundation_relay,"re",type("Search",(),{"search":staticmethod(eligible_noun)})):
                return current(messages,question,spanish)
    with patch.object(mia_foundation,"status_draft",force):
        yield


def main(binary,model,path):
    dest=Path(path)
    revision=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    assert revision=="4d8aaa94226628d249ae29a1da7a623b6a5fb76d"
    bank=[pair.cases("updates")[2][:2], *json.loads(Path(__file__).with_suffix(".json").read_text())]
    with patch.object(pair,"FROZEN",revision),patch.object(pair,"variant",eligible),patch.object(pair,"cases",lambda panel:bank):
        for i,order in enumerate((("candidate","force-report"),("force-report","candidate"))):
            (dest/str(i)).mkdir()
            for arm in order:
                pair.run(arm,"followup",[i,i+2],Path(binary),Path(model),dest/str(i)/(arm+".jsonl"))


if __name__=="__main__":
    main(*sys.argv[1:])
