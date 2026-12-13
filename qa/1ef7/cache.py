"""Compare f16 and q8_0 residency on an isolated owned pinned CPU runner."""
import argparse
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep, perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from mia_acceleration import installed_digest
from mia_gpu import EngineEvidence, acceleration_environment
from mia_mind import LocalModel
from mia_runtime import _local_json, model_allocation
from mia_runtime_probe import PINNED_TAG, PINNED_DIGEST


def sample(executable, models, cache, folder):
    with socket.socket() as reserve:
        reserve.bind(("127.0.0.1",0))
        port=reserve.getsockname()[1]
    log=folder/(cache+".log")
    options=dict(num_ctx=8192,num_thread=2,num_gpu=0,num_batch=512)
    env=acceleration_environment(dict(os.environ,OLLAMA_HOST=f"127.0.0.1:{port}",OLLAMA_MODELS=str(models),
                                        OLLAMA_NUM_PARALLEL="1",OLLAMA_MAX_LOADED_MODELS="1"),
                                 vulkan=False,flash=True,cache=cache)
    with log.open("wb") as output:
        child=subprocess.Popen([str(executable),"serve"],env=env,stdout=subprocess.DEVNULL,stderr=output)
        try:
            evidence=EngineEvidence()
            deadline=monotonic()+15
            while monotonic()<deadline and child.poll() is None:
                evidence=EngineEvidence()
                for line in log.read_bytes().splitlines():
                    evidence.observe(line)
                if evidence.listening(port):
                    break
                sleep(.1)
            if not evidence.listening(port) or installed_digest(_local_json("tags",port))!=PINNED_DIGEST:
                raise RuntimeError("The isolated child did not present the required model.")
            start=perf_counter()
            model=LocalModel(PINNED_TAG,api_port=port,cpu_threads=2,gpu_layers=0)
            model.preload(options=options)
            preload_ms=round((perf_counter()-start)*1000,3)
            allocation=model_allocation(PINNED_TAG,_local_json("ps",port))
            lines=log.read_bytes().splitlines()
            for line in lines:
                evidence.observe(line)
            sizes=re.findall(rb'msg="kv cache" device=CPU size="([^"]+)"',b"\n".join(lines))
            return {"runtime":_local_json("version",port)["version"],"model":PINNED_DIGEST,"options":options,
                    "cache_requested":cache,"observed_cache_size":sizes[-1].decode("ascii") if sizes else None,
                    "preload_ms":preload_ms,"allocation":allocation,"runner":evidence.diagnostics(allocation,single_resident=True)}
        finally:
            child.terminate()
            try:
                child.wait(timeout=6)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("executable",type=Path)
    p.add_argument("models",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    with TemporaryDirectory() as temp:
        report=[sample(a.executable,a.models,cache,Path(temp)) for cache in ("f16","q8_0")]
    a.output.write_text(json.dumps(report,indent=2)+"\n")
