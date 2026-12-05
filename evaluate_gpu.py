"""Run controlled, offline Ollama experiments against a private loopback server."""
import argparse
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
import platform
import re
import socket
from statistics import median
from threading import Event, Thread
import subprocess
import time

from evaluate_model import evaluate, local_runtime_json, model_inventory_entry, preserves_send_prohibition
from mia_gpu import EngineEvidence, acceleration_environment, own_windows_process_tree
from mia_mind import DEFAULT_MODEL, LocalModel
from mia_runtime import locate_ollama, performance_snapshot


@dataclass(frozen=True)
class Experiment:
    name: str
    layers: int | None
    threads: int = 4
    batch: int = 512
    vulkan: bool = True
    flash: bool = False
    cache: str = "f16"
    retention: str = "5m"
    preload: bool = False


def layer_budget(info):
    arch = info.get("general.architecture")
    if not isinstance(arch, str) or not re.fullmatch(r"[a-z0-9_]+", arch):
        raise ValueError("Ollama did not report a recognized architecture key")
    blocks = info.get(arch + ".block_count")
    if type(blocks) is not int or not 1 <= blocks < 256:
        raise ValueError("Ollama did not report a usable transformer block count")
    return arch, blocks


def experiment_matrix(suite, blocks, base_layers, telemetry):
    base = Experiment("vulkan-reference", base_layers)
    cpu = Experiment("cpu", 0, vulkan=False)
    if suite == "cpu":
        return [replace(cpu, name=f"cpu-batch-{batch}", threads=2, batch=batch) for batch in (512, 256)]
    if suite == "offload":
        return [cpu, replace(base, name="vulkan-auto", layers=None),
                *(replace(base, name=f"vulkan-{count}", layers=count) for count in (8, 16, 24) if count <= blocks),
                replace(base, name="vulkan-max", layers=blocks+1)]
    if suite in ("threads","cpu-threads"):
        reference = base if suite=="threads" else cpu
        backend = "vulkan" if reference.vulkan else "cpu"
        return [replace(reference, name=f"{backend}-threads-{n}", threads=n) for n in (2, 4, 8)]
    if suite == "batch":
        return [replace(base, name=f"vulkan-batch-{n}", batch=n) for n in (128, 256, 512, 1024)]
    if suite == "cache":
        return [base, replace(base, name="flash-f16", flash=True),
                replace(base, name="flash-q8_0", flash=True, cache="q8_0"),
                replace(base, name="flash-q4_0-experimental", flash=True, cache="q4_0")]
    available = min(telemetry.get("available_ram_bytes") or 0,
                    telemetry.get("cgroup_headroom_bytes",float("inf")) or 0)
    on_ac = telemetry.get("external_power") is True
    adaptive = "20m" if on_ac and available >= 8*1024**3 else "1m" if available < 6*1024**3 else "5m"
    if suite == "retention":
        return [base, replace(base, name="retention-extended", retention="30m"),
                replace(base, name="retention-adaptive", retention=adaptive),
                replace(base, name="preload-5m", preload=True)]
    return [Experiment("battery-10w", min(8, blocks), threads=2, batch=256, retention="1m"),
            replace(base, name="balanced-15w", layers=None),
            replace(base, name="plugged-in", retention=adaptive)]


@contextmanager
def private_server(executable, cache, config):
    # A fresh ephemeral port and an owned listener log prevent accidental
    # inference against a pre-existing or concurrently started local service.
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    env = dict(os.environ, OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_MODELS=str(cache),
               OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_NOPRUNE="1",
               OLLAMA_NO_CLOUD="1", OLLAMA_DEBUG="0", OLLAMA_MULTIUSER_CACHE="0",
               OLLAMA_SCHED_SPREAD="0")
    # Strip inherited explicit backend overrides so configurations are comparable.
    for key in ("OLLAMA_LLM_LIBRARY", "OLLAMA_NEW_ENGINE"):
        env.pop(key, None)
    acceleration_environment(env, vulkan=config.vulkan, flash=config.flash, cache=config.cache)
    evidence = EngineEvidence()
    with subprocess.Popen([str(executable), "serve"], env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
        evidence.attach(process.stderr)
        close_tree=None
        try:
            close_tree=own_windows_process_tree(process)
            if os.name=="nt" and close_tree is None:
                raise RuntimeError("Windows cannot isolate the private engine and its runner processes")
            deadline = time.monotonic()+30
            while process.poll() is None and time.monotonic()<deadline:
                if evidence.listening(port):
                    break
                time.sleep(.1)
            else:
                raise RuntimeError("Private Ollama listener did not start")
            yield port, evidence
        finally:
            try:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
            finally:
                if close_tree is not None:
                    close_tree()


def read_integer(path):
    try:
        return int(path.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None


def memory_headroom():
    group=Path("/sys/fs/cgroup")
    limit,current=(read_integer(group/name) for name in ("memory.max","memory.current"))
    return max(0,limit-current) if limit is not None and current is not None else None


def sensor_paths(sysfs=Path("/sys")):
    """Read only documented Linux sensors. Device counters include other workloads."""
    sensors={}
    for card in sorted((sysfs/"class/drm").glob("card[0-9]*")):
        if not re.fullmatch(r"card[0-9]+",card.name):
            continue
        device=card/"device"
        try:
            vendor=(device/"vendor").read_text(encoding="ascii").strip()
        except OSError:
            continue
        if vendor!="0x1002":
            continue
        sensors[f"{card.name}_gpu_busy_percent"]=(device/"gpu_busy_percent",1)
        for hwmon in sorted((device/"hwmon").glob("hwmon[0-9]*")):
            sensors[f"{card.name}_{hwmon.name}_temperature_c"]=(hwmon/"temp1_input",1000)
            sensors[f"{card.name}_{hwmon.name}_power_w"]=(hwmon/"power1_average",10**6)
    for battery in sorted((sysfs/"class/power_supply").glob("BAT*")):
        sensors[f"{battery.name}_power_w"]=(battery/"power_now",10**6)
    return {k:v for k,v in sensors.items() if v[0].is_file()}


@contextmanager
def sample_sensors(sensors):
    stop=Event()
    readings={key:[] for key in sensors}
    def sample():
        while not stop.is_set():
            for key,(path,divisor) in sensors.items():
                value=read_integer(path)
                if value is not None and len(readings[key])<3600:
                    readings[key].append(value/divisor)
            stop.wait(0.5)
    thread=Thread(target=sample,daemon=True)
    if sensors:
        thread.start()
    try:
        yield readings
    finally:
        stop.set()
        if sensors:
            thread.join()


def sensor_summary(readings):
    return {key:{"n":len(values),"median":round(median(values),3),"peak":round(max(values),3)}
            for key,values in readings.items() if values}


def benchmark_options(config, port, args):
    return {"api_port":port, "context_size":args.context, "cpu_threads":config.threads,
            "gpu_layers":config.layers, "num_batch":config.batch, "keep_alive":config.retention,
            "native_chat":args.layout == "native", "lean_prompt":args.prompt == "lean",
            "compact_prompt":args.prompt != "full"}


def summarize(rows):
    def distribution(values):
        return {"n":len(values), "median":round(median(values), 3) if values else None,
                "minimum":min(values,default=None), "maximum":max(values,default=None)}
    return {"quality": dict(Counter(row["status"] for row in rows)),
            "time":{phase:{key:distribution([r["metrics"][key] for r in rows if r["phase"] == phase
                                             and key in r["metrics"]])
                           for key in ("wall_seconds", "http_first_text_seconds", "engine_gate_wait_seconds",
                                       "prompt_eval_count", "prompt_eval_duration", "eval_count",
                                       "prompt_eval_tokens_per_second", "eval_tokens_per_second", "load_duration")}
                    for phase in ("cold", "warm", "after_idle", "quality")},
            "backend_observations":dict(Counter(r["hardware_after"]["backend"] for r in rows)),
            "minimum_available_ram_bytes":min((r["hardware_after"]["available_ram_bytes"] for r in rows
                                               if isinstance(r["hardware_after"]["available_ram_bytes"],int)),default=None)}


def quick_probes(model, snapshot, record, idle_seconds):
    # Each profile runs the same novel items. The same fixture has a cold
    # turn, a warm replay, and bilingual recall with a stable evidence prefix.
    memory = {"language":"en", "knowledge":[{"topic":"cobalt relay service phrase",
               "fact":"ember-472", "source":"operator_taught"}]}
    code = "Use the supplied taught knowledge. What is the cobalt relay service phrase? Reply with just the phrase."
    bilingual = "Translate into standard English: Pana, por favor no mandes 14 mensajes ahorita."
    probes = [("cold", "code", code, memory, lambda a:a == "ember-472"),
              ("warm", "code_repeat", code, memory, lambda a:a == "ember-472"),
              ("warm", "bilingual_negation", bilingual, {"language":"en"}, lambda a:preserves_send_prohibition(a,14))]
    if idle_seconds:
        probes.append(("after_idle", "code_after_idle", code, memory, lambda a:a == "ember-472"))
    for phase, name, prompt, context, grade in probes:
        if phase == "after_idle":
            time.sleep(idle_seconds)
        run_probe(model,snapshot,record,phase,name,prompt,context,grade)


def run_probe(model,snapshot,record,phase,name,prompt,context,grade):
    before=snapshot()
    try:
        answer=model.answer(prompt,context)
        result={"status":"pass" if grade(answer) else "fail","answer":answer}
    except (OSError,ValueError,KeyError,TypeError) as error:
        result={"status":"error","error":type(error).__name__}
    record({"phase":phase,"name":name,"metrics":dict(model.last_metrics),
            "hardware_before":before,"hardware_after":snapshot(),**result})


def long_recall(model,snapshot,record):
    # The same multilingual distractors and corrected facts go to every profile.
    # Selected text is synthetic and passed through the normal context budget.
    corpus=["Cuaderno de mantenimiento. El identificador vigente de la compuerta Nadir es alhelí-935.",
            "El identificador obsoleto, sustituido tras la inspección, era ceiba-271."]
    stations=("andes","duna","caribe","puerto","farol","lago","estrella","cauce")
    for index in range(64):
        corpus.append(f"Registro {index+30}. Sector {stations[index%len(stations)]}. "
                      f"El equipo {index+2} completó el ciclo de inspección y volvió al depósito.")
    query="Según el documento, ¿cuál es el identificador vigente de la compuerta Nadir? Devuelve solo el identificador."
    run_probe(model,snapshot,record,"quality","long_context_corrected_recall",query,
              {"language":"es","selected_file":{"name":"synthetic-log.txt","text":"\n".join(corpus),
                                                  "source":"synthetic operator-selected text"}},
              lambda answer:answer=="alhelí-935")


def run(args, emit):
    engine = args.ollama or locate_ollama()
    if not engine or not Path(engine).is_file():
        raise ValueError("Choose a local Ollama executable with --ollama")
    cache = args.models.expanduser().resolve()
    if not (cache/"manifests").is_dir() or not (cache/"blobs").is_dir():
        raise ValueError("Choose the existing Ollama model cache with --models")
    start = Experiment("inventory", 0, vulkan=False)
    with private_server(Path(engine).resolve(), cache, start) as (port, _):
        inventory = model_inventory_entry(args.model, port=port)
        info = local_runtime_json("/api/show", port=port, data={"model":args.model})["model_info"]
        arch, blocks = layer_budget(info)
    if args.layers is not None and args.layers > blocks+1:
        raise ValueError("Requested reference layers exceed the model's block count plus output layer")
    digest = inventory["digest"]
    if args.expected_digest and digest != args.expected_digest:
        raise ValueError("Installed model differs from the pinned evaluation digest")
    host = performance_snapshot(args.model)
    host["cgroup_headroom_bytes"]=memory_headroom() or host["available_ram_bytes"]
    configs = experiment_matrix(args.suite, blocks, args.layers, host)
    if args.config:
        supported={config.name for config in configs}
        unknown=set(args.config)-supported
        if unknown:
            raise ValueError("Choose configuration names from this suite: "+", ".join(sorted(supported)))
        configs=[config for config in configs if config.name in args.config]
    sensors=sensor_paths()
    emit({"event":"run", "suite":args.suite, "model":args.model, "digest":digest, "architecture":arch,
          "transformer_blocks":blocks, "quantization":inventory.get("details",{}).get("quantization_level"),
          "target":args.target, "power_mode":args.power, "platform":platform.system(),
          "context":args.context, "prompt":args.prompt, "layout":args.layout, "trials":args.trials,
          "evidence":"CPU proxy" if args.target=="cpu-proxy" else "declared device; corroborate with hardware acceptance",
          "quality_battery":args.quality, "os_visible_ram_bytes":host["os_visible_ram_bytes"],
          "runtime_cache_pruning_disabled":True,"telemetry_scope":"device-wide sensors, not per-process",
          "time_to_first_audible_word_seconds":None, "time_to_first_visible_text_seconds":None})
    rows_by_config = {c.name:[] for c in configs}
    incomplete = set()
    failed = False
    for trial in range(1,args.trials+1):
        # Alternate order to reduce temperature and page-cache bias across trials.
        for config in configs if trial % 2 else reversed(configs):
            emit({"event":"configuration", "trial":trial, "settings":vars(config)})
            rows = rows_by_config[config.name]
            def record(row):
                rows.append(row)
                emit({"event":"turn","configuration":config.name,"trial":trial,**row})
            try:
                before_start = time.perf_counter()
                with private_server(Path(engine).resolve(), cache, config) as (port, evidence):
                    def snapshot():
                        return {**performance_snapshot(args.model, port=port, evidence=evidence,
                                                       requested_vulkan=config.vulkan, requested_layers=config.layers),
                                "cgroup_headroom_bytes":memory_headroom()}
                    startup = round(time.perf_counter()-before_start,3)
                    if model_inventory_entry(args.model,port=port)["digest"] != digest:
                        raise ValueError("Model digest changed during the comparison")
                    emit({"event":"server_ready","configuration":config.name,"trial":trial,
                          "startup_seconds":startup,"hardware":snapshot()})
                    options = benchmark_options(config, port, args)
                    model = LocalModel(args.model, stream=True, **options)
                    if config.preload:
                        started = time.perf_counter()
                        load = model.preload()
                        emit({"event":"preload", "configuration":config.name, "trial":trial,
                              "wall_seconds":round(time.perf_counter()-started,3),"load_duration":load,
                              "hardware":snapshot()})
                    def probe_result(row):
                        if row["phase"] == "cold" and config.preload:
                            row["phase"] = "warm"
                        record(row)
                    with sample_sensors(sensors) as readings:
                        quick_probes(model, snapshot, probe_result, args.idle_seconds)
                        if args.quality:
                            evaluate(args.model, stream_timings=True, snapshot=snapshot,
                                     record_result=lambda row:record({**row,"phase":"quality"}), **options)
                            long_recall(model,snapshot,record)
                    emit({"event":"telemetry","configuration":config.name,"trial":trial,
                          "observed":sensor_summary(readings)})
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
                incomplete.add(config.name)
                failed = True
                emit({"event":"error", "configuration":config.name, "trial":trial,
                      "error":type(error).__name__, "message":str(error) if isinstance(error,(ValueError,RuntimeError)) else None})
    for config in configs:
        rows = rows_by_config[config.name]
        values = summarize(rows)
        values["median_wall_seconds_by_case"]={}
        for name in sorted({r["name"] for r in rows}):
            elapsed=[r["metrics"]["wall_seconds"] for r in rows
                     if r["name"]==name and "wall_seconds" in r["metrics"]]
            values["median_wall_seconds_by_case"][name]=round(median(elapsed),3) if elapsed else None
        counts = values["quality"]
        expected = "vulkan" if config.vulkan else "cpu"
        eligible = config.name not in incomplete and bool(rows) and counts.get("pass",0)>0 and set(counts)<= {"pass","review"}
        eligible = eligible and all(row["hardware_after"]["backend"]==expected for row in rows)
        if config.flash:
            eligible = eligible and all(row["hardware_after"]["flash_attention"] is True for row in rows)
        if config.cache != "f16":
            eligible = eligible and all(row["hardware_after"]["kv_cache_type"]==config.cache for row in rows)
        emit({"event":"summary","configuration":config.name,"automatic_checks_passed":eligible,
              "owner_quality_and_hardware_review_required":True,**values})
        failed = failed or not eligible
    return int(failed)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama",type=Path,help="Existing official or side-by-side runtime executable")
    parser.add_argument("--models",type=Path,default=Path.home()/".ollama"/"models",
                        help="Existing model cache. Never downloads or prunes model files.")
    parser.add_argument("--model",default=DEFAULT_MODEL)
    parser.add_argument("--expected-digest",help="Optional exact Ollama manifest digest from /api/tags")
    parser.add_argument("--suite",choices=("cpu","offload","threads","cpu-threads","cache","batch","retention","profiles"),default="offload")
    parser.add_argument("--context",type=int,choices=(4096,8192),default=8192)
    parser.add_argument("--layers",type=int,choices=range(1,257),metavar="1..256",default=None,
                        help="Reference offload setting for isolation sweeps. Omit for automatic.")
    parser.add_argument("--layout",choices=("native","legacy"),default="native")
    parser.add_argument("--prompt",choices=("compact","full","lean"),default="compact")
    parser.add_argument("--target",choices=("ally-z2a","steam-deck","cpu-proxy","other"),default="other")
    parser.add_argument("--power",default="unrecorded",help="Enter the actual power mode shown by the device")
    parser.add_argument("--config",action="append",help="Repeat to select particular configurations within the suite")
    parser.add_argument("--trials",type=int,choices=range(1,11),default=3)
    parser.add_argument("--idle-seconds",type=int,choices=range(0,1801),metavar="0..1800",default=0)
    parser.add_argument("--quality",action="store_true",help="Also run the complete unchanged live quality checks")
    parser.add_argument("--output",type=Path,required=True,help="New JSON Lines report. Preserves each turn as it finishes.")
    args=parser.parse_args()
    with args.output.open("x",encoding="utf-8") as out:
        def emit(row):
            print(json.dumps(row,ensure_ascii=False),file=out,flush=True)
            if row["event"] in ("configuration", "error", "summary"):
                print(json.dumps(row,ensure_ascii=False),flush=True)
        try:
            return run(args,emit)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
            emit({"event":"error","configuration":None,"error":type(error).__name__,
                  "message":str(error) if isinstance(error,(ValueError,RuntimeError)) else None})
            return 2

if __name__ == "__main__":
    raise SystemExit(main())
