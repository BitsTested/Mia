"""Hosted C study. Time all cold cost, integrity, retirement and template checks."""
import json
from pathlib import Path
import platform
import os
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from mia_rc_dialogue import fold
from qa.selection.run import (Comparison, FROZEN, sample, write, sha, gemma, resident,
                              DesktopSession, query, HERE, PINS, verify)

# The small control retained both corrected counts in development. Route explicit
# quantities and arithmetic to it, using the lower-latency alternative otherwise.
def choose(question):
    quantity = re.search(r"\d|\b(?:how (?:many|much|long)|count|total|quantity|multiply|subtract|"
                         r"divide|sum|calculate|cuant\w*|caben|suma|resta|total|calcula\w*)\b",
                         fold(question))
    return "q3" if quantity else "gemma"


def end(server, stream):
    if server is None:
        return
    pid=server.proc.pid if server.proc else None
    server.close()
    if pid is not None and Path(f"/proc/{pid}").exists():
        raise RuntimeError("Previous server still running")
    write(stream,phase="shutdown",pid=pid,retired=True)


def run(mode, block, binary, models, dest):
    assert mode in ("C","q3","gemma")
    subprocess.run(["git","diff","--quiet",FROZEN,"--","mia_*.py","mia_desktop.pyw"],check=True)
    bank=HERE/"switch.json"
    cases=json.loads(bank.read_bytes())[block]
    server=session=None
    with TemporaryDirectory() as tmp, dest.open('x') as f:
        write(f, phase="configuration",bank=sha(bank),mode=mode,system=platform.platform(),
              cpu=next(l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines()
                       if l.startswith("model name")),job=os.getenv("GITHUB_RUN_ID"),
              application=FROZEN,revision=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
              binary=sha(binary),weights={t:PINS[t]["sha256"] for t in ("gemma","q3")})
        try:
            for pos,case in enumerate(cases):
                start=monotonic()
                tag=choose(case['question']) if mode=='C' else mode
                changed=server is None or tag!=server.tag
                if changed:
                    end(server,f)
                    before=monotonic()
                    gguf=verify(tag,models/(tag+".gguf"))
                    after=monotonic()
                    server=Comparison(binary,gguf,tag)
                    status=server.ensure_ready()
                    ready=monotonic()
                    if status!="ready":
                        raise RuntimeError(status)
                    template=gemma.verify(server) if tag=="gemma" else resident(server)
                    write(f,phase="startup",tag=tag,status=status,block=block,position=pos,
                          switch=pos>0,close_and_route_s=before-start,verify_s=after-before,
                          cold_s=ready-after,**template)
                    if session is None:
                        session=DesktopSession(Path(tmp)/"mixed.sqlite",model=server,review_first=True)
                    else:
                        # Keep the same synthetic user, history, preferences and database.
                        session.model=session.mind.model=server
                server.trace={}
                pre=monotonic()-start
                result=query(session,case)
                elapsed=monotonic()-start
                first=result["metrics"].get("http_first_text_seconds")
                write(f,phase="turn",mode=mode,block=block,position=pos,tag=tag,loaded=changed,
                      request=server.trace,server=server.diagnostics(),kib=sample(server),
                      ready_s=elapsed,first_with_load_s=pre+first if first else None,**result)
                if result['failure'] or not server.owned():
                    raise RuntimeError("Incomplete response")
        finally:
            if session:
                session.close()
            end(server,f)

if __name__=="__main__":
    run(sys.argv[1],int(sys.argv[2]),*map(Path,sys.argv[3:]))
