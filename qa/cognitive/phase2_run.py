"""One attempt per question on one continuous resident CPU engine per arm."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cognitive_lab.workspace import Workspace
from qa.cognitive.run import NATIVE, cpu, group

HERE = Path(__file__).parent


def variant(arm):
    if arm == "E-prior":
        return Workspace(grounded=True)
    name, _, ablation = arm.partition("-")
    return Workspace(name, phase2=True, ablate=ablation or None)


def screen(index):
    risk = json.loads((HERE/"risk-bank.json").read_text(encoding="utf8"))
    reserve = json.loads((HERE/"reserve.json").read_text(encoding="utf8"))
    if index < 3:
        return risk[index], ["E-exposure", "E"]
    if index < 7:
        return reserve[index-3], ["E-prior", "E"]
    if index == 7:
        return [reserve[0][1], reserve[0][2], reserve[1][1], reserve[3][1]], ["E-ownership","E"]
    if index == 8:
        return reserve[1][2:4] + json.loads((HERE/"revisions.json").read_text(encoding="utf8")), ["E-revision","E"]
    return json.loads((HERE/"controls2.json").read_text(encoding="utf8")), list("ABCDE")


def experiment(index, root, out, bank):
    if bank:
        batch, arms = json.loads(bank.read_text(encoding="utf8"))[index], ["E"]
    else:
        batch, arms = screen(index)
    digest = hashlib.sha256(json.dumps(batch,sort_keys=True).encode()).hexdigest()
    host = next(line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name"))
    random.Random(25302+index).shuffle(arms)
    for arm in arms:
        with cpu(NATIVE, root/"llama-b13171/llama-server", root/"models") as (engine,log):
            group(engine,arm,batch,out/f"{index}-{arm}.jsonl",NATIVE,host,digest,index,4,
                  factory=variant, residency=True)
            lines = log.read_text(errors="replace").splitlines()
            evidence = dict(checkpoint=os.environ["GITHUB_SHA"], kind=NATIVE, arm=arm,
                requested_layers=0, alive_at_end=engine.owned(),
                launch_count=sum("loading model '" in s for s in lines),
                allocations=[s[:230] for s in lines if any(k in s.lower() for k in
                             ("offloaded ","kv buffer size", "model buffer size","n_ctx_slot ="))][:12])
            (out/f"{index}-{arm}.json").write_text(json.dumps(evidence,indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index",type=int)
    p.add_argument("root",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--bank",type=Path)
    experiment(**vars(p.parse_args()))
