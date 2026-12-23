"""Offline Linux recovery exercise and simulated headroom policy replay, no user DB."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from mia_acceleration import compact_hybrid_admitted
from mia_desktop_session import DesktopSession
from mia_rc_native import NativeModel, _Frames
from qa.architecture.native_desktop import DIGEST, NATIVE, sha, verify
from qa.rc096.summarize import dist
from tests.test_physical_095 import sample


def check_pressure(model):
    results=[]
    for resident in (False,True):
        for ac in (False,True):
            for commit in ("recorded","low","unknown"):
                snapshot=sample(resident) | {"external_power":ac}
                if commit!="recorded":
                    snapshot["available_commit_bytes"]=256*1024**2 if commit=="low" else None
                with patch("mia_rc_native.device_status",return_value=snapshot):
                    start=model._memory_ok(False)
                    reuse=model._memory_ok(resident) if resident else None
                    assert start == (not resident and commit=="recorded")
                    if resident:
                        assert reuse == (commit=="recorded")
                    gpu=[compact_hybrid_admitted(snapshot,small_comparison=n==4) for n in (4,16)]
                    assert not any(gpu)
                    results.append(dict(snapshot="after" if resident else "before",simulated_ac=ac,
                        ram=snapshot["available_ram_bytes"],commit=snapshot["available_commit_bytes"],
                        fresh_cpu=start,reuse_cpu=reuse,ollama_4_16=gpu))
    return results


def exercise(binary,store,dest):
    original = _Frames.readline
    assert sha(binary)==DIGEST[NATIVE]
    model=NativeModel(binary,verify(store))
    record={"revision":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
            "synthetic_policy":check_pressure(model),"turns":[]}
    def emit():
        dest.write_text(json.dumps(record,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    def ask(q,cancel=False):
        model.cancel_event.clear()
        t0=perf_counter()
        def capture(reader,size):
            row=original(reader,size)
            if cancel and row and json.loads(row)["message"]["content"]:
                model.cancel_event.set()
            return row
        starts=model.diagnostics()["requests"]
        with patch.object(_Frames,"readline",capture):
            response=client.respond(q,lambda *_:None)
        record["turns"].append(dict(question=q,output=response["text"],failure=response["inference_failure"],
                              elapsed_s=perf_counter()-t0,metrics={k:model.last_metrics.get(k)
                              for k in ("cache_n","prompt_eval_count","eval_count","http_first_text_seconds")},
                              server=model.diagnostics()))
        emit()
        assert model.diagnostics()["requests"]==starts+1
        if cancel:
            assert response["inference_failure"]=="cancelled" and not response["speak"]
        else:
            assert response["text"] and not response["inference_failure"]
    try:
        with TemporaryDirectory() as tmp:
            db=Path(tmp)/"mind.sqlite3"
            low=sample(True)
            with patch("mia_rc_native.device_status",return_value=low):
                for _ in range(16):
                    assert model.ensure_ready()=="startup_failed" and model.proc is None
                    assert model.diagnostics()["failure"]=="memory_exhausted"
            record["simulated_low_memory_denials"]=16
            with closing(DesktopSession(db, model=model, review_first=True)) as client:
                ask("I, how are you doing?")
                pid=model.proc.pid
                ask("How could I keep my workbench organized?",cancel=True)
                ask("What's a simple way to separate tiny screws by size?")
                assert model.proc.pid==pid
                assert all("workbench" not in r["user"] for r in client.mind.session_turns)
                assert model.owned()
                child=model.proc
                child.terminate()
                child.wait(timeout=10)
                ask("¿Por qué flota un corcho?")
                assert model.proc is not child and model.diagnostics()["starts"]==2
                client.respond("/remember My practice ticket is lilac.", lambda *_:None)
                client.create_profile("Test guest")
                guest=client.active_profile
                client.respond("/remember My practice ticket is ochre.",lambda *_:None)
            timings=[]
            with closing(DesktopSession(db,model=model,review_first=True)) as client:
                for i in range(20):
                    client.switch_profile("owner" if i%2==0 else guest)
                    for j in range(10):
                        t0=perf_counter()
                        answer=client.respond("/recall ticket",lambda *_:None)["text"]
                        timings.append(perf_counter()-t0)
                        assert ("lilac" in answer)==(i%2==0) and ("ochre" in answer)==(i%2==1)
            record["deterministic_lookup_s"]=dist(timings)
            record["profile_switches"]=20
            assert model.diagnostics()["requests"]==4
    finally:
        model.close()
        record["shutdown"]=not model.owned()
        emit()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("binary","store","dest"):
        parser.add_argument(key,type=Path)
    exercise(**vars(parser.parse_args()))
