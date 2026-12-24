"""Run 'python3 -B check.py' to replay. No downloads, models, hardware, audio or external traffic.
The comparison is deterministic delivery of a fixed synthetic candidate. Matching is
exact apart from Unicode NFC and whitespace. For an observed single request, rejection
of supported text counts as false rejection and delivery of unsupported text counts
as false acceptance. Other changes and no-call routes are flagged separately.
A first-turn failure or missing second-turn context is never silently excluded.
"""
from contextlib import contextmanager, ExitStack
from io import BytesIO
import hashlib, json, os, subprocess, sys, tempfile, unicodedata
from pathlib import Path
from unittest.mock import patch
from cases import rows

here=Path(__file__).resolve().parent
repo=Path('/workspace/Mia')
revs=['91da30d25cb5154ecca812e7076a7873b1e11529','02bfd62dca70cf0a52a144a10454978109a5bd63']
os.umask(0o077)
def norm(s):
    return ' '.join(unicodedata.normalize('NFC', s).split())
def wire(text):
    data = dict(content=text, stop=True, truncated=False, id_slot=0, stop_type='eos',
            timings=dict(cache_n=42, prompt_n=15, predicted_n=3, predicted_ms=500, prompt_ms=100))
    return b'data: '+json.dumps(data).encode()+b'\n\n'
def trial(rev):
    import socket
    def deny(*a, **kw):
        raise RuntimeError('Network disabled')
    socket.socket.connect=socket.socket.connect_ex=socket.create_connection=deny
    wd=Path.cwd()
    sys.path.insert(0,str(wd))
    from mia_desktop_session import DesktopSession
    from mia_rc_native import NativeModel
    def one_turn(user, fixture, observation):
        calls=[]
        @contextmanager
        def http(path,deadline,body):
            prompt=json.loads(body).get('prompt','')
            calls.append({'path':path, 'user_present':norm(user) in norm(prompt),
                          'observation_present':norm(observation) in norm(prompt)})
            assert path=='/completion',path
            stream=BytesIO(wire(fixture))
            stream.status=200
            yield stream
        with patch.object(model,'_http',http),patch.object(model,'_require_ready'):
            result=ui.respond(user,lambda *_:None)
        shown=result['text']
        return dict(calls=calls,display=shown,outcome=ui.mind.turn_outcome,
                    delivered=norm(shown)==norm(fixture),speak=result.get('speak'))
    with (here/(rev+'.jsonl')).open('w', encoding='utf8') as output:
        for key,gold,obs,follow,report,reason in rows:
            with ExitStack() as stack:
                storage=stack.enter_context(tempfile.TemporaryDirectory(dir=wd))
                model=NativeModel('unused','unused')
                stack.callback(model.close)
                ui=DesktopSession(Path(storage)/'db',model=model,speech=object())
                stack.callback(ui.close)
                locale=key[:2]
                ui.configure(locale, True, None)
                initial=one_turn(obs,dict(en='Understood.',es='Entendido.')[locale],obs)
                second=one_turn(follow,report,obs)
                row=dict(key=key,supported=gold,first=initial,second=second)
                print(json.dumps(row, ensure_ascii=False),file=output,flush=True)
    loaded={k for k,v in sys.modules.items() if k.startswith('mia_') and hasattr(v,'__file__')}
    assert all(Path(sys.modules[k].__file__).parent==wd for k in loaded)
    print(rev,'module count',len(loaded))
def git(*args):
    return subprocess.check_output(['git','--no-lazy-fetch','-C',str(repo),*args])
def run():
    info=dict(version=sys.version,files={f:hashlib.sha256((here/f).read_bytes()).hexdigest()
                                      for f in ('cases.py','check.py')},revisions=revs)
    (here/'precommit.json').write_text(json.dumps(info,indent=2))
    for rev in revs:
        with tempfile.TemporaryDirectory(dir=here) as d:
            wd=Path(d)
            paths=git('ls-tree','--name-only',rev).decode().splitlines()
            for path in paths:
                if (path.startswith('mia_') and path.endswith('.py')) or path=='MIA-VERSION.txt':
                    (wd/path).write_bytes(git('show',f'{rev}:{path}'))
            (wd/'tools').mkdir()
            dependency='tools/install_managed_ollama.py'
            (wd/dependency).write_bytes(git('show',f'{rev}:{dependency}'))
            env=dict(PATH=os.environ['PATH'],HOME=d,TMPDIR=d,LANG='C.UTF-8',PYTHONHASHSEED='0')
            subprocess.run([sys.executable,'-B',str(here/'check.py'),rev],env=env,cwd=d,check=True)
    for rev in revs:
        results=[json.loads(l) for l in (here/(rev+'.jsonl')).read_text().splitlines()]
        assert len(results)==24
        print('Revision',rev)
        for lang in ('en','es'):
            for gold in (True,False):
                group=[r for r in results if r['key'].startswith(lang) and r['supported']==gold]
                print(lang,'supported' if gold else 'unsupported','displayed',
                      sum(r['second']['delivered'] for r in group),'of',len(group))
        for row in results:
            for turn in ('first','second'):
                r=row[turn]
                if len(r['calls'])!=1 or not all(r['calls'][0].values()):
                    print('Check context', row['key'],turn,r['calls'])
                if not r['delivered']:
                    print('Replaced',row['key'],turn,r['outcome'],r['display'])
if __name__=='__main__':
    if len(sys.argv)==1: run()
    else: trial(sys.argv[1])
