"""Separate safety-source experiment. No production activation."""
import sys,os,hashlib,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import qa.cognitive.run as bench
from cognitive_lab.constraints import advisory

class Reference(bench.Wording):
    def prepare(self,*args,**kwargs):
        p=super().prepare(*args,**kwargs)
        if not p.blocked:
            advisory(p,p.audit["language"])
        return p


if __name__=="__main__":
    bench.Wording=Reference
    binary,store,out=map(Path,sys.argv[1:])
    data=Path(__file__).with_name("checks.json").read_bytes()
    bank=json.loads(data)
    host=next(line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
              if line.startswith("model name"))
    with bench.cpu(bench.NATIVE,binary,store,threads=2) as (engine, log):
        bench.group(engine,"reference",bank[2]+bank[0],out,bench.NATIVE,host,
                    hashlib.sha256(data).hexdigest(),2,2)
