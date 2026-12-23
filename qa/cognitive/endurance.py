"""Synthetic concurrency and persistence soak. Zero neural calls, no audio device."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, active_count
import gc
import json
import time
import sys
import tracemalloc

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from cognitive_lab.engine import Completion
from cognitive_lab.ledger import Ledger
from cognitive_lab.session import Session
from mia_mind import AnswerCancelled


class Sink:
    """Always fail rather than synthesize dialogue. Check contextual input, never store it."""
    def __init__(self, owner):
        self.owner = owner
        self.block = False
        self.entered = Event()
        self.available = True

    def owned(self):
        return self.available

    def generate(self,messages,question,cancel):
        prev = "pairone" if self.owner=="pairtwo" else "pairtwo"
        assert prev not in str(messages)
        if self.block:
            self.entered.set()
            assert cancel.wait(2)
            return Completion("late test marker",{})
        if self.available:
            assert self.owner in str(messages)
        return Completion("",{},"probe_complete" if self.available else "runtime_unverified")


def run(root):
    results=[]
    counts=dict(interrupted=0,shutdowns=0,missing=0,closed=0,reviewed=0,expired=0,
                cpu_selected=0,requests=0,start_threads=active_count())
    tracemalloc.start()
    for index in range(16):
        owner=("pairone","pairtwo")[index%2]
        with Ledger(root,owner) as db:
            db.save("My badge color code is "+owner+".",authorized=True)
            adapter=Sink(owner)
            lab=Session(adapter,db)
            try:
                for key in ("memory","microphone"):
                    lab.grant(key,authorized=True)
                for i in range(64):
                    policy=lab.select("plugged" if i%2 else "battery",{
                        "os_visible_ram_bytes":10416553984,"available_ram_bytes":(1875775488,4047654912)[i%2],
                        "available_commit_bytes":11078361088,"logical_cpus":8,
                        "external_power":bool(i%2),"battery_percent":48})
                    assert policy["gpu_ceiling"]==0
                    counts["cpu_selected"]+=1
                    q="What is my badge color code?"
                    if i%8==0:
                        lab.pause()
                        lab.control.resume()
                    if i%10==0:
                        lab.monitor.observe(model="fixture",low_ram=True)
                    adapter.available=i%11!=1
                    adapter.block=i%13==0
                    adapter.entered.clear()
                    ticket=lab.begin_audio()
                    lab.review(ticket,q,detected="en",confidence=.6)
                    counts["reviewed"]+=1
                    job=lab.confirm(ticket,q,approved=True)
                    counts["requests"]+=1
                    if adapter.block:
                        assert adapter.entered.wait(2)
                        lab.interrupt()
                        try:
                            job.result(timeout=3)
                            raise AssertionError("stale result")
                        except AnswerCancelled:
                            counts["interrupted"]+=1
                    else:
                        r=job.result(timeout=3)
                        assert not r.answer
                        assert r.failure==("probe_complete" if adapter.available else "runtime_unverified"),r.failure
                        counts["missing"]+=not adapter.available
                        counts["closed"]+=1
                    assert not lab.control.inspect()["busy"] and len(lab.trace)<=32 and len(lab.space.history)<=12
                    assert "late test marker" not in str(lab.space.history)
                assert len(db.records())==1
            finally:
                lab.shutdown(wait=True)
                counts["shutdowns"]+=1
        gc.collect()
        results.append(dict(cycle=index+1,python_bytes=tracemalloc.get_traced_memory()[0],
                            threads=active_count(),closed_db_bytes=db.path.stat().st_size))
    counts.pop("expired")
    counts["end_threads"]=active_count()
    counts["peak_traced_bytes"]=tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(counts=counts,observations=results)


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        print(json.dumps(run(folder),indent=2))
