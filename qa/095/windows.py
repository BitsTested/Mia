"""Windows proxy only. Reuse a disposable, hash-verified unified install."""
from contextlib import closing
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from threading import Event
from time import perf_counter
from types import SimpleNamespace
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from qa.release_acceptance.controlled_update import sha, PUBLISHED_095, PUBLISHED_095_SHA256
sys.path.insert(0, str(ROOT / "qa/1ef6"))
from official_installation import main as install
from compare import FOLLOW, TAG
from refinement_bank import REFINEMENT
from probes import probe_timings
from mia_runtime import LocalRuntime, CPU_FALLBACK
from mia_acceleration import Z2_A
from mia_mind import LocalModel
from mia_desktop_session import DesktopSession
from mia_diagnostics import runtime_measurements, turn_measurements, comparison_measurements

OUT = ROOT / "windows-095"
SOURCE = os.environ["GITHUB_SHA"]


def exercise(home, cache):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    archive = ROOT / "review-kit/MIA-0.9.5.zip"
    assert sha(archive) == PUBLISHED_095_SHA256
    with zipfile.ZipFile(archive) as z:
        z.extractall(home)
    old = home / ("Mia-" + PUBLISHED_095)
    # Real Windows runtime. Only the SKU/CPU count fed to the selection policy
    # are simulated. Never override available RAM, driver, GPU or power data.
    runtime = LocalRuntime(port=port,managed_cache=cache)
    model = LocalModel(TAG, api_port=port, ordinary_prompt=True, stream=True)
    model.runner_options = dict(CPU_FALLBACK)
    model.cancel_event = Event()
    host = {"device":Z2_A, "operating_system":"Windows", "logical_cpus":8}
    def snapshot():
        return runtime_measurements(runtime.performance_snapshot(TAG))
    def save():
        (OUT/"native.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    try:
        assert runtime.configure_ally(host, model, lambda _:None)
        assert runtime.start_configured(model, print)=="ready", runtime.detail
        assert runtime.verified_owned()
        data = {"scope":"Windows CPU runner with synthetic RC73YA identity, real discovery and memory",
                "source":SOURCE,"initial":snapshot(),"turns":[]}
        data["probe_timings"] = probe_timings(port)
        save()
        # Pin the same settings for direct HTTP, released app and candidate
        # in the same job. Raw model output is assessed separately.
        log = home/"empty"  # The managed stderr reader retains only parsed counters.
        log.touch()
        for name, path, mode, checkpoint in (("chat",ROOT,"chat",SOURCE),("095",old,"app",PUBLISHED_095),
                                             ("096",ROOT,"app",SOURCE)):
            assert runtime.verified_owned()
            subprocess.run([sys.executable,str(ROOT/"qa/095/compare.py"),mode,str(OUT/(name+".json")),
                            "--isolated-port",str(port),"--log",str(log),"--threads","4","--source",str(path),
                            "--checkpoint",checkpoint,"--short"],check=True,timeout=410)
        # Same gated comparison as the UI, with an injected SKU. The real
        # driver, power and available memory determine admissibility.
        from unittest.mock import patch
        with patch("mia_awareness.host_identity",return_value=host):
            comparison=runtime.comparison(model,print)
        data["comparison"]=comparison_measurements(comparison)
        save()
        with runtime._resource_gate, model.engine_gate:
            assert runtime.release_for_comparison()
        with closing(DesktopSession(home/"fixture.sqlite3",model=model,speech=object())) as session:
            for stmt in ("my favorite color is green", "my full name is Ivy Z. Vale", "my favorite sport is tennis"):
                session.respond("Remember that " + stmt + ".", print)
            session.respond("/goal visit city parks", print)
            session.respond("/calculate 5+3", print)
            for index,(language,text) in enumerate(FOLLOW + REFINEMENT):
                session.configure(language,False,None)
                before=snapshot()
                cache_before=runtime.evidence.cache_observation()
                start=perf_counter()
                if index % 2:
                    session.pending=(SimpleNamespace(text=text,language=language),None)
                    session._pipeline_origin=start
                    session.pipeline_timings={"input":"confirmed_voice"}
                    response=session.confirm(text,print)
                else:
                    response=session.respond(text,print)
                seconds=round(perf_counter()-start,3)
                sample=runtime.evidence.cache_observation()
                attempts=session.pipeline_timings["neural_answer_attempts"]
                metrics={**model.last_metrics,"transport_failure":model.last_transport_failure} if attempts else {}
                turn=turn_measurements(session.pipeline_timings,session.voice_timings,metrics,model.runner_options,
                                        sample if attempts==1 and sample and sample[0]==(cache_before[0] if cache_before else 0)+1 else None)
                data["turns"].append(dict(prompt=text,answer=response["text"],seconds=seconds,
                                           outcome=session.mind.turn_outcome,before=before,after=snapshot(),turn=turn))
                print(text,seconds,session.mind.turn_outcome,flush=True)
                save()
                if response.get("inference_failure"):
                    raise RuntimeError("Stop proxy after first failure.")
        # Run oversubscription last. A failing eight-thread status probe
        # must still fail the job but leave earlier conversation records intact.
        # One-token probes measure allocation / dispatch only, never answer speed.
        assert runtime.verified_owned()
        subprocess.run([sys.executable,str(ROOT/"qa/094/cpu_profiles.py"),str(ROOT),
                        str(OUT/"allocation.json"),"--port",str(port),"--log",str(log),"--allocation"],
                       check=True,timeout=650)
    finally:
        runtime.close()

if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    install(OUT/"dependencies.json",exercise=exercise)
