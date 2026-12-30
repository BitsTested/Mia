"""One owned native runner per arm. One generation per user turn, no retries."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json,os,sys,subprocess,platform,tempfile,time
from qa.experience.pilot import variant
from qa.selection.run import Comparison,FROZEN,sample,write,resident,query,DesktopSession
from qa.selection.fetch import verify,sha,PINS


def cases(panel):
    if panel=="narrow":
        return cases("extend")+cases("updates")
    if panel=="focus":
        full=cases("extend")
        return [full[i] for i in (2,4,5,7)]
    if panel=="soak":
        rubric=json.loads(Path("qa/selection/soak-criteria.json").read_bytes())
        bank=json.loads(Path("qa/foundation/soak.json").read_bytes())
        return [[dict(**r,question=q,risk=False) for r,q in zip(rubric,bank,strict=True)]]
    path=Path("qa/selection" if panel=="extend" else "qa/experience")/(panel+".json")
    return json.loads(path.read_bytes())


def fingerprint(bank):
    return sha256(json.dumps(bank,sort_keys=True).encode()).hexdigest()


def run(arm,panel,indices,binary,model,output):
    here=Path.cwd().resolve()
    import mia_foundation
    assert Path(mia_foundation.__file__).parent.resolve()==here
    revision=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    source=revision if arm=="candidate" else FROZEN
    subprocess.run(["git","diff","--quiet",source,"--","mia_*.py","mia_desktop.pyw"],check=True)
    start=time.monotonic()
    verify("q3",model)
    integrity=time.monotonic()-start
    batch=cases(panel)
    print(arm,panel,indices,flush=True)
    with output.open("x",encoding="utf8") as f, tempfile.TemporaryDirectory() as tmp:
        with closing(Comparison(binary,model,"q3")) as server:
            t=time.monotonic()
            state=server.ensure_ready()
            write(f,phase="startup",status=state,cold_s=time.monotonic()-t,verify_s=integrity,
                  application=source,harness=os.getenv("GITHUB_SHA",revision),bank=fingerprint(batch),
                  arm=arm,panel=panel,job=os.getenv('GITHUB_RUN_ID'),platform=platform.platform(),
                  cpu=platform.processor(),gguf=PINS["q3"]["sha256"],binary=sha(binary),
                  server=server.diagnostics(),kib=sample(server))
            assert state=="ready"
            write(f,phase="template",**resident(server))
            with variant(arm):
                for b in indices:
                    with closing(DesktopSession(Path(tmp)/f"profile-{b}.sqlite",model=server,review_first=True)) as ui:
                        for n,case in enumerate(batch[b]):
                            server.trace={}
                            r=query(ui,case)
                            write(f,phase="turn",block=b,position=n,arm=arm,panel=panel,
                                  request=server.trace,server=server.diagnostics(),kib=sample(server),**r)
                            if r["failure"] or not server.owned():
                                raise RuntimeError("Incomplete inference")
            proc=server.proc
        write(f,phase="shutdown",retired=proc.poll() is not None)
        assert proc.poll() is not None

if __name__=="__main__":
    a,p,blocks,*paths=sys.argv[1:]
    run(a,p,list(map(int,blocks.split(','))),*map(lambda x:Path(x).resolve(),paths))
