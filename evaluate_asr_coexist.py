"""Hosted coexistence diagnostic with MIA's unchanged local LLM, no owner data."""
import json,os,subprocess,sys,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import psutil
from mia_mind import LocalModel,DEFAULT_MODEL
from evaluate_model import model_inventory_entry,local_runtime_json
from mia_cognition import CognitiveMind
import tempfile

def emit(k,v):print(json.dumps({k:v},ensure_ascii=False),flush=True)
def main():
    assert DEFAULT_MODEL=="qwen3:4b-instruct-2507-q4_K_M"
    inventory=model_inventory_entry(DEFAULT_MODEL)
    emit("llm_inventory",inventory)
    with tempfile.TemporaryDirectory() as tmp:
        adapter=LocalModel(DEFAULT_MODEL,cpu_threads=4,context_size=8192)
        mind=CognitiveMind(Path(tmp)/"qa.sqlite3",adapter)
        try:
            started=time.time();warm=mind.respond("/chat Reply with the number 51 only.")
            emit("llm_warm",{"answer":warm,"seconds":time.time()-started,"metrics":adapter.last_metrics,"ps":local_runtime_json("/api/ps")})
            assert warm.strip()=="51"
            proc=subprocess.Popen(["sudo","env","MIA_QA_HOME="+str(Path.home()),"OMP_NUM_THREADS=4","MKL_NUM_THREADS=4","CUDA_VISIBLE_DEVICES=",
                sys.executable,"qa_memory_ceiling.py","run","--label","coexist","--",str(Path(".qa-qwen/bin/python").resolve()),"evaluate_asr_final.py","coexist"])
            try:
                t=time.monotonic()
                while not Path("4c4-asr-ready").exists():
                    if proc.poll() is not None or time.monotonic()-t>180:raise RuntimeError("ASR readiness failed")
                    time.sleep(.1)
                emit("resident_models",{"ps":local_runtime_json("/api/ps"),"available_mib":psutil.virtual_memory().available/1048576})
                def llm():
                    start=time.time()
                    emit("llm_concurrent_start",{"epoch":start})
                    answer=mind.respond("/chat En español, escribe tres frases sobre por qué es útil aprender idiomas.")
                    emit("llm_concurrent_end",{"epoch":time.time(),"seconds":time.time()-start,"answer":answer,
                                               "metrics":adapter.last_metrics,"decision":mind.state()["last_decision"]})
                    return answer
                with ThreadPoolExecutor(max_workers=1) as pool:
                    future=pool.submit(llm)
                    Path("4c4-coexist-start").write_text("start")
                    min_available=psutil.virtual_memory().available
                    while proc.poll() is None:
                        min_available=min(min_available,psutil.virtual_memory().available)
                        if min_available<2048*1048576:raise RuntimeError("Host floor breached")
                        time.sleep(.1)
                    assert proc.returncode==0
                    answer=future.result(timeout=180)
                emit("coexist_result",{"asr_exit":proc.returncode,"llm_answer":answer,"minimum_sampled_available_mib":min_available/1048576,
                    "llm_resident_after":local_runtime_json("/api/ps"),"memory_count":mind.state()["memory_count"]})
            finally:
                # Guard self-terminates its process tree at the hard cap or timeout.
                if proc.poll() is None:
                    Path("4c4-coexist-start").touch()
                    proc.wait(timeout=900)
        finally:mind.close()
if __name__=="__main__":main()
