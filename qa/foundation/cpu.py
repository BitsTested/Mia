"""Linux-only isolated process experiment. Child arguments only, no device changes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from qa.foundation.compare import control, sha, verify, GGUF, native

CASES = [
    "Hey there. How are you doing?",
    "How many minutes are there in two and a half hours? Answer briefly.",
    "¿Por qué se seca antes una camisa al sol? Una frase.",
    "If I lend my pen to June, who still owns it? One sentence.",
]


def bench(binary, store, output):
    gguf = verify(store)
    real = subprocess.Popen
    cpu = Path("/sys/fs/cgroup/cpu.max").read_text().strip()
    machine = next(x.split(":")[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                   if x.startswith("model name"))
    with output.open('x', encoding='utf8') as f:
        for threads, ctx, batch in [(3,2048,512),(4,2048,512),(2,2048,512),(2,1536,128)]:
            model = native.NativeModel(binary,gguf)

            def launch(args, **kwargs):
                if args[0] == model.binary:
                    for flag, n in (("-t",threads),("-tb",threads),("-c",ctx),("-b",batch),("-ub",batch)):
                        args[args.index(flag)+1] = str(n)
                    kwargs["env"]["OMP_NUM_THREADS"] = str(threads)
                return real(args, **kwargs)

            try:
                with patch.object(subprocess,"Popen",launch):
                    assert model.ensure_ready()=="ready"
                    proc = Path("/proc") / str(model.proc.pid)
                    flags = (proc/"cmdline").read_bytes().decode().split("\0")
                    assert [int(flags[flags.index(k)+1]) for k in ("-t","-tb","-c","-b","-ub","-ngl")] == [
                        threads, threads, ctx, batch, batch, 0]
                    for i,q in enumerate(CASES):
                        row = control(model,"B",dict(id=i,question=q),[],None)
                        mem = {}
                        if (proc/'status').exists():
                            mem = {line.split(':')[0]:int(line.split()[1]) for line in
                                   (proc/'status').read_text().splitlines() if line.startswith(("VmRSS:", "VmHWM:"))}
                        row.update(question=q,threads=threads,context=ctx,batch=batch,microbatch=batch,
                                   machine=machine,cpu_max=cpu,model_sha=GGUF,engine_sha=sha(binary),memory_kib=mem,
                                   startup_s=model.diagnostics()['startup_s'],starts=model.diagnostics()['starts'])
                        print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
                        print(threads,ctx,i,round(row["elapsed_s"],3),row["failure"],flush=True)
            finally:
                model.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ("binary","store","output"):
        parser.add_argument(arg,type=Path)
    bench(**vars(parser.parse_args()))
