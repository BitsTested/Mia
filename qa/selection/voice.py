"""Isolate the cost of speaking complete, reviewed benign outputs. Playback is silent."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from qa.rc096 import speech_compare as lab
from qa.selection.study import joined


def cases(root):
    # Same two questions, same character, distinct text. Latin ordering within language.
    records={}
    for folder,ignore in (('screen',set()),('gemma',{'q3'})):
        for r in joined(root/folder,'screen'):
            if r['id'] not in ('ds04','ds07') or r['tag'] in ignore:
                continue
            assert r['turn']=='generated_unverified' and r['calls']==1
            assert not r['failure'] and r['metrics']['done_reason']=='stop'
            records[(r['tag'],r['id'])]=r
    tags=['q3','phi','q35','gemma']
    for case,order in [('ds04',tags),('ds07',list(reversed(tags)))]:
        for tag in order:
            r=records[(tag,case)]
            yield tag,case,r['language'],r['output']


if __name__=='__main__':
    folder=Path(sys.argv[1])
    expected=list(cases(folder))
    if len(sys.argv)==2:
        for case in expected:
            print(case)
    else:
        fingerprint=sha256(json.dumps(expected).encode()).hexdigest()
        if fingerprint!=sys.argv[3]:
            raise ValueError("Output set differs from approved synthetic speech subset")
        print(json.dumps(dict(reviewed=fingerprint,order=[(t,i) for t,i,_,_ in expected])),flush=True)
        lab.CASES=tuple(('Dora',lang,answer) for _,_,lang,answer in expected)
        lab.run(Path(sys.argv[2]))
