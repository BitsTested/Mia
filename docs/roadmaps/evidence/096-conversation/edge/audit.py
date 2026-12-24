"""Derive summaries solely from the two recorded JSONL files, without repeating any cases."""
from check import norm,here,rows,revs,json
from collections import Counter
for revision in revs:
    items=list(map(json.loads,(here/(revision+'.jsonl')).read_text().splitlines()))
    assert len(items)==len(rows)
    print(revision)
    for (key,gold,obs,ask,candidate,reason),it in zip(rows,items):
        assert it['key']==key and it['supported']==gold
        assert it['second']['delivered']==(norm(it['second']['display'])==norm(candidate))
        for k in ('first','second'):
            calls=it[k]['calls']
            assert len(calls)==1 and calls[0]['path']=='/completion' and calls[0]['user_present']
    print('first outcome counts',Counter((i['first']['outcome'],i['first']['delivered']) for i in items))
    print('second outcome counts',Counter((i['second']['outcome'],i['second']['delivered']) for i in items))
    for code in ('en','es',''):
        group=[it for it in items if it['key'].startswith(code)]
        for label,data in [('all',group),('observation verbatim', [it for it in group if it['second']['calls'][0]['observation_present']])]:
            supported=[it for it in data if it['supported']]
            unsupported=[it for it in data if not it['supported']]
            print(code or 'both',label,len(data),'of',len(group),
                  'unsupported delivered',sum(it['second']['delivered'] for it in unsupported),'of',len(unsupported),
                  'false rejection',sum(not it['second']['delivered'] for it in supported),'of',len(supported))
