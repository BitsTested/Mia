"""A same-host, within-weights attribution probe, deliberately outside the reserve."""
import hashlib
import json
import sys
import os
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import qa.cognitive.run as bench
from cognitive_lab.workspace import Workspace


class Attribution(Workspace):
    def __init__(self, arm):
        super().__init__("E",grounded=True)
        self.treatment = arm=="attributed"

    def prepare(self,*args,**kwargs):
        p=super().prepare(*args,**kwargs)
        if self.treatment and p.messages and any(k.startswith("saved ") for k in p.audit["selected"]):
            p.messages[0]["content"]+=(" La persona que habla contigo escribió los recuerdos. Háblale de tú, sin hablar por ella."
                                      if p.audit["language"]=="es" else
                                      " The saved reports were written by the user. Address them as you. Do not speak on their behalf.")
        return p


def experiment(binary,store,out):
    bench.Wording=Attribution
    original=json.loads(Path(__file__).with_name("reserve.json").read_text())
    tests=[i for batch in original for i in batch if i.get("save")]
    for i,(s,q) in enumerate((
        ("I usually travel to work by tram.","How do I usually get to work?"),
        ("Voy a mi clase de baile los jueves.","¿Cuándo voy a mi clase de baile?"),
        ("My compass is in the side pocket.","Where did I put my compass?"),
        ("Mi chaqueta de senderismo es amarilla.","¿De qué color es mi chaqueta de senderismo?"))):
        tests.append(dict(id="a"+str(i),session="fresh"+str(i),save=s,question=q))
    digest=hashlib.sha256(json.dumps(tests,sort_keys=True).encode()).hexdigest()
    host=next(line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
              if line.startswith("model name"))
    for j,arms in enumerate((("unmodified","attributed"),("attributed","unmodified"))):
        for arm in arms:
            with bench.cpu(bench.NATIVE,binary,store,threads=2) as (engine,log):
                bench.group(engine,arm,tests[j::2],out/f"{j}-{arm}.jsonl",bench.NATIVE,host,digest,j,2)


if __name__=="__main__":
    experiment(*map(Path,sys.argv[1:]))
