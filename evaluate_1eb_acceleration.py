"""1E-B matched ordinary-turn experiments; only disposable profiles and private engines."""
import argparse,json,sys,tempfile,time
from pathlib import Path
from statistics import median
from threading import Event
from contextlib import nullcontext
from evaluate_gpu import Experiment,private_server,sensor_paths,sample_sensors,sensor_summary,memory_headroom
from evaluate_model import local_runtime_json
from evaluate_context import restrict_network
from mia_acceleration import placement_observation,installed_digest,ExperimentalRequestPolicy,GPU_TRIALS
from mia_awareness import host_identity,device_status
from mia_runtime import locate_ollama,performance_snapshot
from mia_runtime_probe import PINNED_DIGEST,PINNED_TAG
from mia_mind import LocalModel
from mia_cognition import CognitiveMind
from mia_stream_speech import SpeechPreparation,early_group,complete_audio_segments,overlap_allowed
from tools.acquire_pinned_model import verify_cache,verify_inventory

# Same prompts across every arm; explicit general-only request is a separate
# case so we do not silently omit personal/device context in ordinary requests.
CASES=(
    ("ordinary_en","en","Explain why metal bridges need expansion joints."),
    ("ordinary_es","es","Explica por qué el hielo flota en el agua."),
    ("public_only","en","For general knowledge only, explain why rain falls."),
)
ARMS={
    "cpu-compact":(0,4,False,False,False),
    "cpu-scoped":(0,4,True,False,False),
    "gpu-dominant":(37,4,True,True,False),
    "hybrid":(16,4,True,True,False),
    "gpu-parallel":(37,4,True,True,True),
    "gpu-headroom":(37,2,True,True,True),
}
def resident(port):
    rows=local_runtime_json("/api/ps",port=port).get("models")
    if not isinstance(rows,list) or any(not isinstance(x,dict) for x in rows):
        raise ValueError("Invalid residency response")
    if any(PINNED_TAG not in (x.get("name"),x.get("model")) for x in rows):
        raise RuntimeError("Other resident models: stop private trial")
    return rows

def cold(port):
    if resident(port):
        local_runtime_json("/api/generate",port=port,data={"model":PINNED_TAG,"keep_alive":0})
        deadline=time.monotonic()+15
        while resident(port) and time.monotonic()<deadline:time.sleep(.2)
    if resident(port):raise RuntimeError("Could not confirm cold nonresident state")

def headroom():
    s=device_status()
    ram=s.get("available_ram_bytes")
    group=memory_headroom()
    return min(ram,group) if type(ram) is int and type(group) is int else ram

def run_case(model,port,evidence,name,lang,prompt,phase,config,speech,parallel,emit):
    before=performance_snapshot(PINNED_TAG,port=port,evidence=evidence,requested_vulkan=config.vulkan,requested_layers=config.layers)
    row={"event":"turn","case":name,"phase_requested":phase,"prompt":prompt,"language":lang,"before":before,
         "phase_observed":"cold_nonresident" if before["allocation"].get("placement")=="not_loaded" else
         "resident" if before["allocation"].get("digest")==PINNED_DIGEST else "unknown"}
    row["runner_generation_before"]=evidence.active_generation() if evidence else None
    ram=headroom()
    if type(ram) is not int or ram<3*1024**3:
        row.update(status="blocked",error="Unknown or insufficient available RAM")
        emit(row);return False
    if config.vulkan and (not overlap_allowed(device_status()) or ram<6*1024**3):
        row.update(status="blocked",error="GPU trial requires known external power and at least 6 GiB available memory")
        emit(row);return False
    with tempfile.TemporaryDirectory(prefix="mia-1eb-synthetic-") as folder:
        mind=CognitiveMind(Path(folder)/"test.sqlite3",model)
        renderer=None;prefix=None;stop=Event()
        try:
            mind.respond("/remember My name is Synthetic Linden.")
            mind.respond("/es" if lang=="es" else "/en")
            mind.clear_context()
            if speech:
                from mia_neural_voice import WarmVoiceRenderer,prepare_neural,selected_engine
                renderer=WarmVoiceRenderer()
                engine=selected_engine("Dora",lang,regional=True)
                warm=prepare_neural("Hola." if lang=="es" else "Hello.",engine,lang,renderer=renderer,regional=True)
                if warm is None:
                    row.update(status="blocked",error="Approved voice renderer not available")
                    emit(row);return False
                def prepare(text,language,cancelled):
                    return prepare_neural(text,engine,language,renderer=renderer,regional=True,
                            warm_only=True,cancelled=lambda:cancelled() or (parallel and not overlap_allowed(device_status())))
                def stream(text):
                    nonlocal prefix
                    if parallel and prefix is None and overlap_allowed(device_status()):
                        segment=early_group(text)
                        if segment is not None:prefix=SpeechPreparation(segment,lang,prepare,stop)
                model.on_text=stream
            model.last_metrics={}
            calls=model.answer_calls
            started=time.perf_counter()
            answer=mind.respond(prompt)
            reply=time.perf_counter()-started
            decision=mind.state()["last_decision"]
            row.update(answer=answer,reply_seconds=reply,metrics=dict(model.last_metrics) if model.answer_calls!=calls else {},
                answer_calls=model.answer_calls-calls,decision=decision,context=mind.context_stats,
                status="review",manual_review_required=True)
            if model.answer_calls-calls and not model.last_metrics:
                row["status"]="error";row["error"]="Neural call did not produce metrics"
            if name=="identity":
                row["status"]="pass" if "Synthetic Linden" in answer and row["answer_calls"]==0 and reply<1 else "fail"
            elif row["answer_calls"]!=1 or decision.get("outcome")!="generated_unverified":
                row["status"]="error";row["error"]="No successful ordinary neural reply"
            row["unrelated_identity_mentioned"]=name!="identity" and "Synthetic Linden" in answer
            if row["unrelated_identity_mentioned"]:row["status"]="fail"
            if speech:
                result={"text":answer,"language":lang,"model_status":"responded" if row["status"]=="review" else "unverified"}
                chunks=complete_audio_segments(prefix,result,prepare,stop) if prefix is not None else None
                prefix=None
                row["overlap_segments"]=len(chunks) if chunks else 0
                if chunks is None:
                    full=prepare_neural(answer,engine,lang,renderer=renderer,regional=True)
                    row["audio_ready"]=full is not None
                else:row["audio_ready"]=True
                row["text_audio_ready_seconds"]=time.perf_counter()-started
                if not row["audio_ready"]:row["status"]="error";row["error"]="Audio preparation failed"
            row["audible_onset_seconds"]=None
        except Exception as exc:
            row.update(status="error",error=type(exc).__name__,error_message=str(exc))
        finally:
            model.on_text=None
            stop.set()
            if prefix is not None:prefix.finish(discard=True)
            if renderer is not None:renderer.close()
            mind.close()
        row["after"]=performance_snapshot(PINNED_TAG,port=port,evidence=evidence,requested_vulkan=config.vulkan,requested_layers=config.layers)
        row["allocation_observation"]=placement_observation(before,row["after"])
        row["runner_generation_after"]=evidence.active_generation() if evidence else None
        # Existing bounded runner logs are evidence of an isolated runner, but
        # not a cryptographically bound model/backend or per-process utilization.
        row["model_backend_binding"]="unverified"
        if model.request_policy is not None and row.get("answer_calls",0):
            row["acceleration"]=dict(model.request_policy.last)
            if not model.request_policy.active:
                row["status"]="fallback"
                row["error"]="GPU eligibility lost; preserve actual result and stop GPU comparison arm"
        row["cpu_utilization_percent"]=None
        row["gpu_utilization_percent"]=None
        emit(row)
        return row["status"] not in ("blocked","error","fail","fallback")

def run_continuity(model,port,evidence,config,record):
    """A separate, fixed same-session battery; no replay of the earlier CPU study."""
    fixtures=(
        ("en","My fictional travel plan is to bring a copper thermos. Briefly acknowledge my plan.",
         "What did I say I would bring on my fictional trip?","copper thermos"),
        ("es","En mi viaje ficticio voy a llevar una manta verde. Confirma brevemente mi plan.",
         "¿Qué dije que iba a llevar en mi viaje ficticio?","manta verde"),
    )
    ok=True
    for lang,opening,followup,expected in fixtures:
        cold(port)
        with tempfile.TemporaryDirectory(prefix="mia-1eb-continuity-") as folder:
            mind=CognitiveMind(Path(folder)/"synthetic.sqlite3",model)
            try:
                mind.respond("/remember My name is Synthetic Linden.")
                mind.respond("/es" if lang=="es" else "/en")
                mind.clear_context()
                prompts=(("cold_opening",opening,None),("warm_followup",followup,expected),
                         ("warm_repeated_followup",followup,expected))
                for index,(phase,prompt,expect) in enumerate(prompts):
                    if config.vulkan and not overlap_allowed(device_status()):
                        record({"event":"continuity_blocked","language":lang,"phase":phase,"reason":"GPU eligibility lost"})
                        return False
                    before=performance_snapshot(PINNED_TAG,port=port,evidence=evidence,requested_vulkan=config.vulkan,requested_layers=config.layers)
                    calls=model.answer_calls
                    model.last_metrics={}
                    started=time.perf_counter()
                    status="review"
                    answer=None
                    error=None
                    try:
                        answer=mind.respond("/chat "+prompt)
                        if model.answer_calls-calls!=1 or not model.last_metrics or mind.state()["last_decision"].get("outcome")!="generated_unverified":
                            status="error"
                            error="No successful neural generation"
                    except Exception as exc:
                        status="error";error=type(exc).__name__
                    elapsed=time.perf_counter()-started
                    after=performance_snapshot(PINNED_TAG,port=port,evidence=evidence,requested_vulkan=config.vulkan,requested_layers=config.layers)
                    acceleration=dict(model.request_policy.last) if model.request_policy is not None else None
                    if model.request_policy is not None and not model.request_policy.active:
                        status="fallback";error="GPU eligibility lost"
                    record({"event":"continuity_turn","language":lang,"turn_index":index,"phase":phase,
                            "same_session":True,"repeated_prompt":index==2,"prompt":prompt,"answer":answer,
                            "expected_testimony":expect,"expected_phrase_present":expect.casefold() in (answer or "").casefold() if expect else None,
                            "manual_semantic_review_required":True,"status":status,"error":error,"reply_seconds":elapsed,
                            "answer_calls":model.answer_calls-calls,"metrics":dict(model.last_metrics),"context":dict(mind.context_stats),
                            "before":before,"after":after,"allocation_observation":placement_observation(before,after),
                            "acceleration":acceleration,"model_backend_binding":"unverified"})
                    if status in ("error","fallback"):
                        return False
            finally:
                mind.close()
    return ok

def run(args,emit):
    if args.hosted_port:
        if args.hosted_port==11434:raise ValueError("Use dedicated hosted test port, not application port")
        selected=args.arm or ["cpu-compact","cpu-scoped"]
        if any(ARMS[n][3] for n in selected) or args.speech:raise ValueError("Hosted CPU cannot validate GPU or physical voice")
        host={"device":"hosted CPU proxy"}
        executable=None
    else:
        host=host_identity()
        if host.get("device")!="ASUS ROG Xbox Ally (2025, Z2 A)":
            raise ValueError("Physical trial requires verified base Xbox Ally Z2 A")
        selected=args.arm or (["cpu-compact","cpu-scoped","gpu-dominant","hybrid","gpu-parallel"] if args.speech else ["cpu-compact","cpu-scoped","gpu-dominant","hybrid"])
        executable=args.ollama or locate_ollama()
        if not executable:raise ValueError("Pinned Ollama executable missing")
        verify_cache(args.models)
    if any(ARMS[n][4] for n in selected) and not args.speech:
        raise ValueError("Parallel speech arm requires --speech and approved installed voices")
    emit({"event":"run","host":host,"scope":"hosted CPU proxy" if args.hosted_port else "physical declared/OS-identified Ally; manual review required",
          "digest":PINNED_DIGEST,"runtime":"0.12.11","trials":args.trials,"warm_repeats":args.warm,"speech":args.speech,
          "power_label":args.power,"hosted_port":args.hosted_port,"continuity":args.continuity,"continuity_only":args.continuity_only})
    all_ok=True
    for trial in range(args.trials):
        for arm in (selected if trial%2==0 else list(reversed(selected))):
            layers,threads,scoped,vulkan,parallel=ARMS[arm]
            config=Experiment(arm,layers,threads=threads,vulkan=vulkan)
            if vulkan and not overlap_allowed(device_status()):
                emit({"event":"blocked","arm":arm,"trial":trial,"reason":"GPU candidate requires docked headroom"});all_ok=False;continue
            scope=nullcontext((args.hosted_port,None)) if args.hosted_port else private_server(Path(executable),args.models,config)
            started=time.perf_counter()
            try:
                with scope as (port,evidence):
                    verified=verify_inventory(port)
                    emit({"event":"runtime_ready","arm":arm,"trial":trial,"startup_seconds":time.perf_counter()-started,
                          "settings":vars(config),"inventory":verified,"scoped":scoped,"parallel":parallel})
                    model=LocalModel(PINNED_TAG,api_port=port,context_size=8192,cpu_threads=threads,gpu_layers=layers,
                                     scoped_prompt=scoped,native_chat=True,stream=True)
                    if vulkan:
                        trial_name="hybrid-16" if layers==16 else "gpu-first-parallel" if threads==2 else "gpu-first"
                        def observe():
                            report=performance_snapshot(PINNED_TAG,port=port,evidence=evidence,requested_vulkan=True,requested_layers=model.runner_options.get("num_gpu"))
                            inv=local_runtime_json("/api/tags",port=port)
                            report.update(device_status(),runtime_verified_owned=evidence is not None and evidence.listening(port),
                                          owned_launch_vulkan_setting="1")
                            return report,inv
                        model.request_policy=ExperimentalRequestPolicy(trial_name,host,GPU_TRIALS[trial_name],observe)
                    def record(row):emit({"arm":arm,"trial":trial,**row})
                    with sample_sensors(sensor_paths()) as readings:
                        arm_ok=True
                        if not args.continuity_only:
                            arm_ok=run_case(model,port,evidence,"identity","en","What is my name?","direct",config,False,False,record)
                            for name,lang,prompt in CASES[:args.cases]:
                                if not arm_ok:break
                                cold(port)
                                for rep in range(args.warm+1):
                                    arm_ok=run_case(model,port,evidence,name,lang,prompt,"cold" if rep==0 else "warm",
                                            config,args.speech,parallel,record)
                                    if not arm_ok:break
                        if arm_ok and (args.continuity or args.continuity_only):
                            arm_ok=run_continuity(model,port,evidence,config,record)
                        all_ok=all_ok and arm_ok
                    emit({"event":"telemetry","arm":arm,"trial":trial,"observed_device_wide":sensor_summary(readings)})
            except Exception as exc:
                emit({"event":"error","arm":arm,"trial":trial,"error":type(exc).__name__,"message":str(exc)})
                all_ok=False
    return int(not all_ok)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--hosted-port",type=int)
    modes.add_argument("--physical",action="store_true")
    p.add_argument("--ollama",type=Path)
    p.add_argument("--models",type=Path,default=Path.home()/".ollama"/"models")
    p.add_argument("--arm",action="append",choices=tuple(ARMS))
    p.add_argument("--trials",type=int,choices=range(1,11),default=1)
    p.add_argument("--warm",type=int,choices=range(1,11),default=1)
    p.add_argument("--cases",type=int,choices=(2,3),default=3)
    p.add_argument("--speech",action="store_true")
    p.add_argument("--continuity",action="store_true",help="Also test same-session follow-ups and repeated prompts")
    p.add_argument("--continuity-only",action="store_true",help="Only new same-session battery; do not repeat earlier CPU study")
    p.add_argument("--power",default="unrecorded")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.hosted_port and not 1<=a.hosted_port<=65535:p.error("Invalid port")
    sys.addaudithook(restrict_network)
    with a.output.open("x",encoding="utf-8") as out:
        def emit(row):
            line=json.dumps(row,ensure_ascii=False)
            print(line,file=out,flush=True);print(line,flush=True)
        try:return run(a,emit)
        except Exception as exc:
            emit({"event":"error","error":type(exc).__name__,"message":str(exc)});return 2
if __name__=="__main__":raise SystemExit(main())
