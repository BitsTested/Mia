"""One synthetic batch per host. Never accept an arbitrary profile or user prompts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from qa.cognitive.owned import cpu, NATIVE
from qa.architecture.backend_pair import group_rss_kib, MODEL, GGUF
from cognitive_lab.ledger import Ledger
from cognitive_lab.monitor import Monitor
from cognitive_lab.workspace import Workspace, ARMS
from cognitive_lab.trial import respond


def ticks(pid):
    n = 0
    for f in Path("/proc").glob("[0-9]*/stat"):
        try:
            fields = f.read_text().rsplit(")",1)[1].split()
            if int(fields[2]) == pid:
                n += int(fields[11])+int(fields[12])
        except (OSError,ValueError,IndexError):
            pass
    return n/os.sysconf("SC_CLK_TCK")


class Wording(Workspace):
    """K. Self-description framing only. No target behavior stated."""
    def __init__(self, arm):
        self.label = arm
        super().__init__("E",grounded=True)

    def prepare(self,*args,**kwargs):
        packet = super().prepare(*args,**kwargs)
        if packet.messages and self.label in ("first","third"):
            name = "the first person" if self.label=="first" else "the third person"
            packet.messages[0]["content"] += f" If referring to yourself, use {name}."
        return packet


def group(engine, arm, batch, dest, runtime, host, bank_hash, index, threads, *, factory=None, residency=False):
    pid = engine.adapter.proc.pid
    meta = dict(arm=arm,index=index,host=host,kind=runtime,threads=threads,model=MODEL,gguf=GGUF,
                checkpoint=os.environ.get("GITHUB_SHA"),bank_sha256=bank_hash,server_start_s=engine.startup)
    last = None
    monitor = Monitor()
    monitor.observe(model=MODEL,engine=runtime,gpu_active=False,memory=arm>="C",recognition=False)
    if residency:
        # The owned native engine only signals ready after the verified GGUF loaded.
        if runtime != NATIVE or not engine.owned():
            raise ValueError("No attested local model")
        monitor.observe(loaded_model=MODEL, layers=0, mic_enabled=False, tools="none", available=True)
    with TemporaryDirectory() as directory, dest.open("x",encoding="utf8") as out:
        for j,item in enumerate(batch):
            if last != item["session"]:
                space = factory(arm) if factory else (Workspace(arm) if arm in ARMS else Wording(arm))
                last = item["session"]
            with Ledger(directory, last) as db:
                if item.get("save") and arm>="C":
                    db.save(item["save"], authorized=True)
                engine.adapter.observation = {}
                before = ticks(pid)
                answer = respond(engine,space,db,monitor,item["question"],Event())
                obs = engine.adapter.observation
                row = dict(**meta,id=item["id"],cold=j==0,answer=answer.answer,failure=answer.failure,
                           raw=obs.get("raw",""),prompt_hash=obs.get("request_hash"),**answer.metrics,
                           rss_kib=group_rss_kib(pid),cpu_seconds=round(ticks(pid)-before,4))
                print(json.dumps(row,ensure_ascii=False),file=out,flush=True)
                print(arm, row["id"], row["total_s"],row["failure"],flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("index",type=int)
    parser.add_argument("root",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--intervene", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--reserve", action="store_true")
    args = parser.parse_args()
    data = Path(__file__).with_name("reserve.json" if args.reserve else "checks.json" if args.check else "interventions.json" if args.intervene else "bank.json").read_bytes()
    bank = json.loads(data)
    index = args.index
    batch = bank[index]
    order = [(arm,NATIVE) for arm in ARMS]
    if index in (0,4):
        order.append(("E","ollama"))
    if args.intervene:
        order = [(a,NATIVE) for a in (("first","third") if index==4 else ("E","grounded"))]
    if args.check:
        order = [(a,NATIVE) for a in (("t2","t4","b128") if index==3 else ("checked",))]
    if args.reserve:
        order = [("reserve",NATIVE)]
    random.Random(9623+index).shuffle(order)
    host = next(line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name"))
    for arm,runtime in order:
        path = args.root/("llama-b13171/llama-server" if runtime==NATIVE else "engine/bin/ollama")
        threads=2 if arm=="t2" else 4
        batch_size=128 if arm=="b128" else 512
        with cpu(runtime,path,args.root/"models",threads=threads,batch=batch_size,
                 microbatch=batch_size) as (engine,log):
            group(engine,arm,batch,args.output/f"{index}-{arm}-{runtime}.jsonl",runtime,host,
                  hashlib.sha256(data).hexdigest(),index,threads)
            if runtime == "ollama":
                lines = [line for line in log.read_text(errors="replace").splitlines()
                         if "starting runner" in line and "--model" in line]
                print("Runner launches",len(lines))
                (args.output/f"{index}-runner.txt").write_text(str(len(lines)))


if __name__ == "__main__":
    main()
