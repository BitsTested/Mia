"""Post-exam diagnosis only. Counterfactual inputs for exposed misses, never added to acceptance."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import mia_foundation
from mia_foundation import messages
from qa.rc096.examine import DesktopSession, NativeModel, query, verify
from qa.qualification.report import ROOT, EVIDENCE, lines, CANDIDATE


def run(binary,store,target,study=None):
    folder=EVIDENCE/'fresh'
    original={r['id']:r for r in lines(folder/'attempts.jsonl')}
    trace={r['id']:r['calls'][0]['messages'] for r in lines(folder/'reconstructed.jsonl')}
    bank=json.loads((ROOT/'qa/qualification/fresh.json').read_bytes())
    assert sha256(binary.read_bytes()).hexdigest()==original['q01']['engine_sha256']
    assert all(r['checkpoint']==CANDIDATE for r in original.values())
    cases=[('q13','known_saved'),('q37','known_saved'),('q05','reply_es'),('q29','user_only')]
    if study=='--extra':
        cases=[('q36','user_only')]
    if study=='--interval':
        cases=[('q39','self_contained')]
    with closing(NativeModel(binary,verify(store))) as model,TemporaryDirectory() as tmp,target.open('x') as out:
        assert model.ensure_ready()=='ready'
        for j,(key,test) in enumerate(cases):
            block=bank[original[key]['block']]
            for arm in (['control',test] if not j%2 else [test,'control']):
                with closing(DesktopSession(Path(tmp)/(key+arm+'.db'),model=model,review_first=True)) as session:
                    for case in block:
                        if case['id']==key:
                            break
                        if case.get("save"):
                            session.respond("/remember "+case['save'],lambda *_:None)
                        assert original[case['id']]['turn']=='generated_unverified'
                        session.mind.remember_turn(case['question'],original[case['id']]['output'])
                    def intervention(text,ctx):
                        payload,risk=messages(text,ctx)
                        assert payload==trace[key]
                        if arm=='known_saved':
                            assert not ctx['relevant_memories']
                            payload,risk=messages(text,dict(ctx,relevant_memories=[dict(text=case['save'])]))
                        if arm=='reply_es':
                            payload,risk=messages(text,dict(ctx,language='es'))
                        if arm=='user_only':
                            payload=[m for m in payload if m['role']!='assistant']
                        if arm=='self_contained':
                            payload=[payload[0],payload[-1]]
                        sent.append(payload)
                        return payload,risk
                    sent=[]
                    with patch.object(mia_foundation,'messages',intervention):
                        result=query(session,case)
                    assert len(sent)==1
                    result.update(arm=arm,messages=sent,server=model.diagnostics(),source=CANDIDATE)
                    print(json.dumps(result,ensure_ascii=False),file=out,flush=True)
                    print(key,arm,result['elapsed_s'],result['turn'],flush=True)


if __name__=='__main__':
    assert len(sys.argv)==4 or sys.argv[4:] in (['--extra'],['--interval'])
    run(*map(Path,sys.argv[1:4]),study=sys.argv[4] if len(sys.argv)>4 else None)
