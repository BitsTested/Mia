"""Cold-start readiness for the already installed local Ollama model.
Never pulls a model, uses an external endpoint, or terminates a pre-existing server.
"""
import errno
from datetime import datetime
from functools import lru_cache
from http.client import HTTPException
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from threading import Thread, Event, Lock
from urllib.error import URLError
from urllib.request import (HTTPDefaultErrorHandler, HTTPErrorProcessor, HTTPHandler,
                            OpenerDirector, Request, build_opener, ProxyHandler)
from mia_mind import DEFAULT_MODEL, NoRedirect
from mia_gpu import EngineEvidence, acceleration_environment, own_windows_process_tree
from mia_acceleration import (GPU_TRIALS, gpu_trial_options, ExperimentalRequestPolicy, docked_preflight, CPU_FALLBACK,
                              installed_digest, AdaptiveRadeonPolicy, managed_radeon_host, AllyRequestPolicy, ally_managed_host,
                              verified_vulkan_generation, compact_hybrid_admitted, memory_headroom, GIB)
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
from tools.install_managed_ollama import CANDIDATE_VERSION, verify_candidate

def local_models(port=11434):
    opener=build_opener(ProxyHandler({}),NoRedirect())
    req=Request(f"http://127.0.0.1:{port}/api/tags")
    with opener.open(req,timeout=2) as response:
        raw=response.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise ValueError("Local model list too large.")
    payload=json.loads(raw)
    if not isinstance(payload,dict) or not isinstance(payload.get("models"),list):
        raise ValueError("Invalid local model inventory.")
    return {item["name"] for item in payload["models"] if isinstance(item,dict) and isinstance(item.get("name"),str)}


def engine_cpu_slots(process):
    """Logical CPUs available to this child. Affinity is not a utilization reading."""
    try:
        if process is None or process.poll() is not None:
            return None
        if sys.platform == "win32":
            import ctypes
            allowed, system = ctypes.c_size_t(), ctypes.c_size_t()
            handle = ctypes.c_void_p(int(process._handle))
            if ctypes.windll.kernel32.GetProcessAffinityMask(
                    handle, ctypes.byref(allowed), ctypes.byref(system)):
                return allowed.value.bit_count() or None
        elif hasattr(os, "sched_getaffinity") and type(process.pid) is int:
            return len(os.sched_getaffinity(process.pid)) or None
    except (AttributeError, OSError, TypeError, ValueError, OverflowError):
        pass
    return None


def loopback_port_unbound(port=11434):
    """Check whether Windows can bind the address after a probe times out."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            if sys.platform == "win32":
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind(("127.0.0.1", port))
    except OSError:
        return False
    return True

# Experimental presets retain the full context for ordinary conversation.
# The compact candidate is benchmark-only until recall quality is validated.
PERFORMANCE_PRESETS = {
    "automatic": {"num_ctx":8192},
    "cpu-4": {"num_ctx":8192,"num_gpu":0,"num_thread":4},
    "cpu-8": {"num_ctx":8192,"num_gpu":0,"num_thread":8},
    "cpu-4-wide-batch": {"num_ctx":8192,"num_gpu":0,"num_thread":4,"num_batch":1024},
    "hybrid-16": {"num_ctx":8192,"num_gpu":16,"num_thread":4},
}
BENCHMARK_PRESETS = {
    **PERFORMANCE_PRESETS, **GPU_TRIALS,
    "cpu-auto": {"num_ctx":8192, "num_gpu":0},
    "compact-auto": {"num_ctx":4096, "num_gpu":0},
    "cpu-4-2048": {"num_ctx":2048, "num_gpu":0, "num_thread":4},
    "cpu-4-4096": {"num_ctx":4096, "num_gpu":0, "num_thread":4},
    "cpu-4-batch256": {"num_ctx":8192, "num_gpu":0, "num_thread":4, "num_batch":256},
}

def _local_json(endpoint, port=11434, *, timeout=2):
    if endpoint not in ("ps","version","tags"):
        raise ValueError("Unsupported diagnostic endpoint")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Invalid diagnostic port")
    # Six fresh observations per managed turn. build_opener would construct
    # an HTTPS context (including Windows trust stores) for every HTTP GET.
    # Install only HTTP and error handling. No proxy, redirect or shared state.
    opener = OpenerDirector()
    for handler in (HTTPHandler(), HTTPDefaultErrorHandler(), HTTPErrorProcessor()):
        opener.add_handler(handler)
    with opener.open(Request(f"http://127.0.0.1:{port}/api/"+endpoint),timeout=timeout) as response:
        raw=response.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise ValueError("Local diagnostic response too large")
    payload=json.loads(raw)
    if not isinstance(payload,dict):
        raise ValueError("Invalid local diagnostic response")
    return payload

def model_allocation(model, payload):
    """Ollama's reported memory placement, not a measured GPU utilization rate."""
    rows=payload.get("models")
    if not isinstance(rows,list):
        return {"placement":"unknown"}
    for row in rows:
        if not isinstance(row,dict) or model not in (row.get("name"),row.get("model")):
            continue
        size,gpu=row.get("size"),row.get("size_vram")
        result={"placement":"unknown"}
        if type(size) is int and type(gpu) is int and 0<=gpu<=size and size>0:
            result.update(model_bytes=size,gpu_bytes=gpu,
                          cpu_bytes=size-gpu,
                          gpu_memory_percent=round(100*gpu/size,1),
                          placement="cpu" if gpu==0 else "gpu" if gpu==size else "hybrid")
        for key in ("digest","context_length"):
            value=row.get(key)
            if (key=="digest" and isinstance(value,str) and len(value)<=128) or (key=="context_length" and type(value) is int and value>0):
                result[key]=value
        expiry=row.get("expires_at")
        if isinstance(expiry,str) and len(expiry)<=64:
            try:
                if datetime.fromisoformat(expiry.replace("Z","+00:00")).tzinfo is not None:
                    result["expires_at"]=expiry
            except ValueError:
                pass
        return result
    return {"placement":"not_loaded"}

def observed_allocation(model=DEFAULT_MODEL):
    try:
        return model_allocation(model,_local_json("ps"))
    except (OSError,ValueError,TypeError,KeyError):
        return {"placement":"unknown"}

@lru_cache(maxsize=1)
def installed_ram_bytes():
    """Firmware-reported physical capacity, diagnostic only. Read once per process."""
    if sys.platform == "win32":
        import ctypes
        kib = ctypes.c_ulonglong()
        try:
            if (ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kib))
                    and 0 < kib.value <= (2**64 - 1) // 1024):
                return kib.value * 1024
        except (AttributeError, OSError, ctypes.ArgumentError):
            pass
    return None


def performance_snapshot(model=DEFAULT_MODEL, *, port=11434, evidence=None, requested_vulkan=None, requested_layers=None):
    from mia_awareness import device_status
    status=device_status(include_commit=True)
    try:
        version=(_local_json("version") if port == 11434 else _local_json("version", port)).get("version")
        if not isinstance(version,str):
            version=None
    except (OSError,HTTPException,ValueError,TypeError):
        version=None
    try:
        payload=_local_json("ps") if port == 11434 else _local_json("ps", port)
        allocation=model_allocation(model,payload)
        resident_count=len(payload["models"]) if isinstance(payload.get("models"),list) else None
        single_resident=resident_count==1
    except (OSError,HTTPException,ValueError,TypeError,KeyError):
        allocation={"placement":"unknown"}
        single_resident=False
        resident_count=None
    observed=(evidence or EngineEvidence()).diagnostics(
        allocation, requested_vulkan=requested_vulkan, requested_layers=requested_layers, single_resident=single_resident)
    return {"ollama_version":version,"allocation":allocation,
            "available_ram_bytes":status.get("available_ram_bytes"),
            "available_commit_bytes":status.get("available_commit_bytes"),
            "os_visible_ram_bytes":status.get("ram_bytes"),
            "installed_ram_bytes":installed_ram_bytes(),
            "external_power":status.get("external_power"),
            "battery_percent":status.get("battery_percent"),
            "resident_models_count":resident_count,
            "logical_cpus":os.cpu_count(),
            **observed}

def quick_performance_benchmark(progress,model=DEFAULT_MODEL,*,snapshot=None,port=11434,admit_gpu=None,
                                managed_comparison=None):
    """Explicit local synthetic A/B probe. No user memories, no model downloads.
    Requests may reload the existing model; never change its stored settings.
    """
    from mia_mind import LocalModel
    from statistics import median
    probes=(("en","Reply with the exact code ONLY: violet-731.","violet-731"),
            ("es","Responde solo con el código exacto: azul-482.","azul-482"),
            ("en","Reply with the exact code ONLY: orange-629.","orange-629"))
    snapshot=snapshot or (lambda layers:performance_snapshot(model,requested_layers=layers))
    results=[]
    pressure_stop=False
    presets = BENCHMARK_PRESETS if managed_comparison is None else {
        "cpu-4": dict(CPU_FALLBACK, num_ctx=4096, num_batch=512),
        "hybrid-16": dict(GPU_TRIALS["hybrid-16"], num_ctx=4096, num_batch=512),
        "gpu-first": dict(GPU_TRIALS["gpu-first"], num_ctx=4096, num_batch=512),
    }
    small_comparison = False
    for name,options in presets.items():
        if small_comparison and name == "gpu-first":
            break
        if managed_comparison is not None and not managed_comparison.release_for_comparison():
            return {"model":model, "results":results,"pressure_stop":pressure_stop,
                    "note":"Comparison stopped. Could not verify the unloaded managed model."}
        # Choose one context for all arms after releasing the previous model.
        # Each actual request still rechecks fresh memory, power and placement.
        if managed_comparison is not None and not results:
            initial = snapshot(0)
            if compact_hybrid_admitted(initial) and initial["available_ram_bytes"] < 8 * GIB:
                for preset in presets.values():
                    preset["num_ctx"] = 2048
            elif (type(initial.get("available_ram_bytes")) is int
                  and initial["available_ram_bytes"] < (6 if initial.get("external_power") else 7) * GIB):
                # Keep the CPU control small even when no GPU arm is safe.
                # The second arm must pass admission both now and after the
                # CPU run. Never unload a working CPU just to try a blocked GPU.
                small_comparison = True
                for preset in presets.values():
                    preset.update(num_ctx=2048, num_batch=128)
                presets["hybrid-16"]["num_gpu"] = 4
                allow_small = compact_hybrid_admitted(initial, small_comparison=True)
        if small_comparison and options["num_gpu"]:
            name = "hybrid-4"
        adapter=LocalModel(model,api_port=port,context_size=options["num_ctx"],
                           cpu_threads=options.get("num_thread"),
                           gpu_layers=options.get("num_gpu"),num_batch=options.get("num_batch"),stream=True)
        if managed_comparison is not None:
            # Use the same interruptible, wall-clock bounded transport as chat.
            adapter.cancel_event = Event()
        rows=[]
        for index,(language,prompt,expected) in enumerate(probes):
            progress(f"Benchmark: {name} ({index+1}/{len(probes)})")
            before=(initial if managed_comparison is not None and not results and index == 0
                    else snapshot(options.get("num_gpu")))
            ram=memory_headroom(before) if managed_comparison is not None else before.get("available_ram_bytes")
            if type(ram) is not int or ram<3*1024**3:
                reason=("unknown memory headroom" if type(ram) is not int or ram<0
                        else "less than 3 GiB available memory headroom")
                rows.append({"quality_pass":False,"error":"Stopped comparison: "+reason+".","before":before,"after":before})
                pressure_stop=True
                break
            if managed_comparison is not None and not managed_comparison.comparison_admitted(
                    before, options["num_gpu"], rows[0]["after"] if rows else None,
                    context=options["num_ctx"]):
                rows.append({"quality_pass":False,"error":"Managed comparison ineligible for this power, memory or runner state.",
                             "before":before,"after":before})
                break
            if managed_comparison is None and options.get("num_gpu") != 0 and admit_gpu is not None and not admit_gpu(name, before):
                rows.append({"quality_pass":False,"error":"GPU comparison blocked by runtime eligibility.",
                             "before":before,"after":before})
                break
            try:
                answer=adapter.answer(prompt,{"language":language})
                metrics=dict(adapter.last_metrics)
                quality=answer.strip().casefold().rstrip(".")==expected
                row={"quality_pass":quality,"metrics":metrics}
            except (OSError,ValueError,KeyError,TypeError):
                row={"quality_pass":False,"error":"Local inference failed; remaining trials skipped."}
            row.update(before=before,after=snapshot(options.get("num_gpu")))
            if managed_comparison is not None:
                after = row["after"]
                layers = options["num_gpu"]
                allocation = after.get("allocation") or {}
                backend_matches = (verified_vulkan_generation(after) is not None
                                   and after.get("radeon_vulkan_discovered") is True
                                   and after.get("requested_vulkan") is True) if layers else (
                                       after.get("backend") == "cpu" and allocation.get("gpu_bytes") == 0)
                observed = (backend_matches and after.get("runtime_verified_owned") is True
                            and after.get("resident_models_count") == 1
                            and after.get("external_power") is before.get("external_power")
                            and allocation.get("digest") == PINNED_DIGEST
                            and allocation.get("context_length") == options["num_ctx"]
                            and after.get("offloaded_layers") == layers
                            and after.get("total_layers") == 37
                            and (not rows or after.get("runner_generation") == rows[0]["after"].get("runner_generation")))
                if small_comparison:
                    observed = (observed and after.get("runner_threads") == 4
                                and after.get("runner_batch") == 128
                                and type(after.get("runner_generation")) is int
                                and after["runner_generation"] > 0
                                and (not layers or compact_hybrid_admitted(after, reuse=True, small_comparison=True)))
                row["placement_verified"] = observed
                if not observed:
                    row["quality_pass"] = False
                    row.setdefault("error","Requested placement could not be verified.")
            rows.append(row)
            if "error" in row:
                break
        # Separate prompt evaluation, generation, first HTTP text and model loading.
        # A subsequent request may reload; these are not guaranteed warm samples.
        subsequent=[r["metrics"] for r in rows[1:] if r.get("quality_pass")]
        def phase_median(key, scale=1):
            values=[m[key]/scale for m in subsequent if type(m.get(key)) in (int,float)]
            return round(median(values),3) if values else None
        results.append({"preset":name,"requested":dict(options),"trials":rows,
                        "all_quality_pass":len(rows)==len(probes) and all(r["quality_pass"] for r in rows),
                        "subsequent_quality_pass_samples":len(subsequent),
                        "first_trial_seconds":rows[0].get("metrics",{}).get("wall_seconds") if rows else None,
                        "subsequent_median_seconds":phase_median("wall_seconds"),
                        "subsequent_http_first_text_seconds":phase_median("http_first_text_seconds"),
                        "subsequent_prompt_ms":phase_median("prompt_eval_duration",1e6),
                        "subsequent_decode_ms":phase_median("eval_duration",1e6),
                        "subsequent_model_load_ms":phase_median("load_duration",1e6),
                        "subsequent_prompt_tokens_per_second":phase_median("prompt_eval_tokens_per_second"),
                        "subsequent_decode_tokens_per_second":phase_median("eval_tokens_per_second")})
        if pressure_stop:
            break
        if small_comparison and (not allow_small or not results[-1]["all_quality_pass"]):
            break
    return {"model":model,"results":results,"pressure_stop":pressure_stop,"note":"Synthetic short replies only. First HTTP text excludes desktop display and speech. First trial may load model; subsequent trials may reload. Medians use quality-passing subsequent trials; see sample counts and all-quality-pass. Review full recall, language and desktop gates before adopting a preset. GPU allocation is not proof of Vulkan. No default changed."}

def hardware_candidate(host, report):
    """An explicitly selected experimental preset, never an automatic default.
    Require live, owned, single-model evidence; preserve the full context.
    """
    if host.get("device") != "ASUS ROG Xbox Ally (2025, Z2 A)":
        return None
    ram=report.get("available_ram_bytes")
    if (type(ram) is not int or ram<6*1024**3
            or type(report.get("external_power")) is not bool
            or report.get("runtime_verified_owned") is not True
            or report.get("resident_models_count") != 1):
        return None
    allocation=report.get("allocation") or {}
    if report.get("backend")=="cpu" and allocation.get("placement")=="cpu":
        return dict(PERFORMANCE_PRESETS["cpu-4"])
    layers=report.get("offloaded_layers")
    gpu=allocation.get("gpu_bytes")
    if (report.get("backend")=="vulkan" and report.get("radeon_vulkan_discovered") is True
            and allocation.get("placement") in ("gpu","hybrid") and type(gpu) is int and gpu>0
            and type(layers) is int and 1<=layers<=256):
        return {**PERFORMANCE_PRESETS["hybrid-16"],"num_gpu":min(16,layers)}
    return None


def managed_ollama():
    """Stable per-user location reserved for a verified runtime package.
    Source updates must not contain or overwrite these binary assets.
    """
    root=Path.home()/".mia"/"runtime"/"ollama"
    executable=root/("ollama.exe" if sys.platform=="win32" else "ollama")
    if executable.is_file() and (sys.platform=="win32" or os.access(executable,os.X_OK)):
        return str(executable)
    return None

def locate_ollama():
    managed=managed_ollama()
    if managed:
        return managed
    found=shutil.which("ollama")
    if found:
        return found
    if sys.platform=="win32":
        candidates=[]
        local=os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local)/"Programs"/"Ollama"/"ollama.exe")
        for key in ("ProgramFiles","ProgramFiles(x86)"):
            directory=os.environ.get(key)
            if directory:
                candidates.append(Path(directory)/"Ollama"/"ollama.exe")
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate)
    return None

def adaptive_retention(status, *, owned=False):
    """Experimental policy. Never assume power or available RAM is known."""
    ram=memory_headroom(status)
    if type(ram) is not int or ram<0:
        return "5m"
    if ram<3*1024**3:
        return "1m"
    if owned and status.get("external_power") is True and ram>=6*1024**3:
        return "20m"
    return "5m"


def performance_enabled():
    return os.environ.get("MIA_PERFORMANCE","").strip()=="1"


def performance_model_options():
    """Opt-in launch settings, not a promise of GPU availability."""
    options={}
    for key,name,lower,upper in (("MIA_GPU_LAYERS","gpu_layers",0,256),
                                  ("MIA_CPU_THREADS","cpu_threads",1,64),
                                  ("MIA_NUM_BATCH","num_batch",1,8192)):
        value=os.environ.get(key,"").strip()
        if value:
            try:
                number=int(value)
            except ValueError:
                continue
            if lower<=number<=upper:
                options[name]=number
    if os.environ.get("MIA_STREAM_TEXT") == "1" or os.environ.get("MIA_STREAM_SPEECH") == "1":
        options["stream"]=True
    retention=os.environ.get("MIA_KEEP_ALIVE")
    if retention in ("1m","5m","20m","30m"):
        options["keep_alive"]=retention
    return options


def boost_process():
    """Temporarily raise only this Windows application's priority, never realtime."""
    if sys.platform!="win32" or not performance_enabled():
        return None
    try:
        import ctypes
        kernel=ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype=ctypes.c_void_p
        handle=kernel.GetCurrentProcess()
        kernel.GetPriorityClass.argtypes=[ctypes.c_void_p]
        kernel.SetPriorityClass.argtypes=[ctypes.c_void_p,ctypes.c_ulong]
        previous=kernel.GetPriorityClass(handle)
        if previous not in (0x20,0x40,0x4000):
            return None
        if not kernel.SetPriorityClass(handle,0x8000):
            return None
        return kernel,handle,previous
    except (AttributeError,OSError):
        return None


def restore_process(token):
    if token is not None:
        kernel,handle,previous=token
        try:
            kernel.SetPriorityClass(handle,previous)
        except (AttributeError,OSError):
            pass


class LocalRuntime:
    def __init__(self, *, port=11434, managed_cache=None):
        self.port=port
        self.managed_cache=managed_cache
        self.owned=None
        self._close_tree=None
        self.status="unchecked"
        self.detail="Not checked yet."
        self.vulkan_override=False if managed_cache is not None else None
        self.flash_override=None
        self.kv_override=None
        self.launched_vulkan=None
        self.runtime_trial=managed_cache is not None
        self._timed_out_owned=None
        self.evidence=None
        self._preload_attempted=False
        self.preload_status="not_requested"
        # One admission gate for optional work across independent adapters.
        self._resource_gate=Lock()
        # At most one possibly stalled read-only diagnostic per runtime.
        self._battery_probe_gate=Lock()
        # Startup preload is opportunistic; the first foreground job wins
        # during the grace period. Explicit user preload remains available.
        self._foreground_requested=Event()
        self.preload_wall_seconds=None

    def configure_ally(self, host, model, notify):
        """Set discovery before the first owned launch, never restart a running service."""
        if (self.managed_cache is None or not self.runtime_trial or self.owned is not None
                or model.model != PINNED_TAG or not ally_managed_host(host)):
            return False
        self.vulkan_override = True
        self._bind_ally_policy(host, model, notify)
        return True

    def _bind_ally_policy(self, host, model, notify):
        model.stream = True
        model.request_policy = AllyRequestPolicy(host, lambda: self.request_resources(model), notify)
        model.retention_policy = self.retention

    def rearm_ally(self, host, model, notify):
        """Rebind after a session control, only to the verified managed engine.

        Restarting with OLLAMA_VULKAN=1 cannot undo a num_gpu=0 preset by
        itself. Leave the options CPU-safe until the per-request check runs.
        """
        if (not ally_managed_host(host) or model.model != PINNED_TAG
                or self.managed_cache is None or not self.runtime_trial
                or self.status != "ready" or self.vulkan_override is not True
                or self.launched_vulkan not in ("1", "true", "True") or not self.verified_owned()):
            return False
        model.runner_options = dict(CPU_FALLBACK)
        self._bind_ally_policy(host, model, notify)
        return True

    def start_configured(self, model, progress):
        replacing = None
        if isinstance(model.request_policy, AllyRequestPolicy):
            model.request_policy.invalidate_residency()
            if (self._timed_out_owned is not None and self.owned is self._timed_out_owned
                    and self.verified_owned()):
                replacing = self.owned
                last = model.request_policy.last
                if last.get("request_failed") and (last.get("effective_options") or {}).get("num_gpu", 0) > 0:
                    self.vulkan_override = False
                    self.flash_override = self.kv_override = None
        state = self.prepare(progress)
        if (replacing is not None and state == "ready" and self.owned is not replacing
                and self.launched_vulkan in ("1", "true", "True") and self.verified_owned()):
            model.request_policy.recover_cpu_failure()
        if (state == "unavailable" and isinstance(model.request_policy, AllyRequestPolicy)
                and self.vulkan_override and self.port_unbound()
                and (self.owned is None or self.owned.poll() is not None)):
            # No chat was sent. Only retry a failed startup, on a free port.
            self.close()
            self.vulkan_override = False
            progress("GPU discovery failed to start. Checking the local CPU engine...")
            state = self.prepare(progress, allow_unbound_timeout=True)
        return state

    def models(self):
        return local_models() if self.port == 11434 else local_models(self.port)

    def port_unbound(self):
        return loopback_port_unbound() if self.port == 11434 else loopback_port_unbound(self.port)

    def runtime_json(self, endpoint, **options):
        if self.port == 11434:
            return _local_json(endpoint, **options)
        return _local_json(endpoint, self.port, **options)

    def note_foreground_request(self):
        self._foreground_requested.set()

    def verified_owned(self):
        return (self.owned is not None and self.owned.poll() is None
                and self.evidence is not None and self.evidence.listening(self.port))

    def health_after_failure(self, kind):
        """Classify the failure and leave recovery to the next foreground turn."""
        if kind == "engine_crashed" and self.runtime_trial and self.verified_owned():
            # The server may still answer /api/ps with a dead runner's GPU
            # allocation. Recover only this process on the next submission.
            self._timed_out_owned = self.owned
        if kind == "missing_model":
            return "missing_model", kind
        if kind in ("startup_failed", "engine_crashed"):
            return "unavailable", kind
        if kind not in ("timeout", "unavailable", "memory_exhausted"):
            return None, kind
        if self.owned is not None and self.owned.poll() is not None:
            return "unavailable", "engine_crashed" if kind == "unavailable" else kind
        if kind == "timeout" and self.runtime_trial and self.verified_owned():
            # A reachable inventory endpoint doesn't mean the runner has
            # stopped evaluating the timed-out request.
            self._timed_out_owned = self.owned
            return "unavailable", kind
        try:
            tags = self.runtime_json("tags", timeout=.6)
            if not isinstance(tags.get("models"), list):
                return "unavailable", kind
            if self.managed_cache is not None and not self.verified_owned():
                return "unavailable", kind
            missing = (installed_digest(tags) != PINNED_DIGEST if self.managed_cache is not None else
                       not any(isinstance(entry, dict) and entry.get("name") == DEFAULT_MODEL
                               for entry in tags["models"]))
            return ("missing_model" if missing else "ready"), kind
        except (OSError, HTTPException, ValueError):
            return "unavailable", kind

    def retention(self):
        from mia_awareness import device_status
        return adaptive_retention(device_status(include_commit=True),owned=self.verified_owned())

    def battery_speech_evidence(self, model, *, requested_layers=None):
        """Read-only evidence for the preparation worker, with bounded caller wait.
        A timed-out read can finish later, but cannot admit audio or spawn more
        probes while it is still active. Never invoke this on the text callback.
        """
        if not self.verified_owned() or not self._battery_probe_gate.acquire(blocking=False):
            return {}
        process=self.owned
        evidence=self.evidence
        done=Event()
        result={}
        def probe():
            try:
                generation=evidence.active_generation()
                if type(generation) is not int or generation<1:
                    return
                payload=self.runtime_json("ps",timeout=.25)
                allocation=model_allocation(model,payload)
                count=len(payload["models"]) if isinstance(payload.get("models"),list) else None
                observed=evidence.diagnostics(allocation,requested_layers=requested_layers,
                                              single_resident=count==1)
                digest=allocation.get("digest")
                if (self.owned is not process or self.evidence is not evidence
                        or not self.verified_owned() or evidence.active_generation()!=generation
                        or observed.get("runner_generation")!=generation
                        or not isinstance(digest,str) or not digest):
                    return
                result.update(observed,allocation=allocation,runtime_verified_owned=True,
                              resident_models_count=count,
                              admission_identity=(process,evidence,generation,model,digest))
            except (OSError,HTTPException,ValueError,TypeError,KeyError,AttributeError):
                pass
            finally:
                self._battery_probe_gate.release()
                done.set()
        try:
            Thread(target=probe,daemon=True,name="mia-battery-evidence").start()
        except RuntimeError:
            self._battery_probe_gate.release()
            return {}
        if not done.wait(.5):
            return {}
        identity=result.get("admission_identity")
        if (not identity or self.owned is not process or self.evidence is not evidence
                or not self.verified_owned() or evidence.active_generation()!=identity[2]):
            return {}
        return result

    def request_resources(self, model):
        # Read power and verify ownership again after the loopback snapshots.
        from mia_awareness import device_status
        process, evidence = self.owned, self.evidence
        report=self.performance_snapshot(model.model,requested_layers=model.runner_options.get("num_gpu"))
        inventory=self.runtime_json("tags",timeout=.5)
        fresh = device_status(include_commit=True)
        report.update(fresh)
        # A failed second read cannot inherit an earlier high commit limit.
        report["available_commit_bytes"] = fresh.get("available_commit_bytes")
        if report.get("runtime_verified_owned") is True and process is self.owned:
            report["engine_cpu_slots"] = engine_cpu_slots(process)
        report["runtime_verified_owned"] = (report.get("runtime_verified_owned") is True
            and self.owned is process and self.evidence is evidence and self.verified_owned())
        return report,inventory

    def experimental_request_policy(self,name,host,model,options,notify):
        return ExperimentalRequestPolicy(name,host,options,lambda:self.request_resources(model),notify)

    def activate_adaptive_radeon(self, host, model, progress, notify, *, quantized=False):
        if not self._resource_gate.acquire(blocking=False):
            return False, "Local runtime work is busy."
        try:
            if not model.engine_gate.acquire(blocking=False):
                return False, "Inference is busy."
            try:
                try:
                    report, inventory = self.request_resources(model)
                    if model.model != PINNED_TAG or not managed_radeon_host(host, report, inventory):
                        return False, "Adaptive Radeon requires the owned, verified 0.15.6 runtime on the base Z2 A Ally."
                    flash, cache = (True, "q8_0") if quantized else (None, None)
                    if self.launched_vulkan not in ("1", "True", "true") or (flash, cache) != (self.flash_override, self.kv_override):
                        detail = self.request_vulkan(True,progress,flash=flash,cache=cache)
                        if (not self.verified_owned() or self.launched_vulkan not in ("1", "True", "true")
                                or (flash,cache) != (self.flash_override,self.kv_override)):
                            return False, detail
                    model.request_policy = AdaptiveRadeonPolicy(host, lambda:self.request_resources(model),notify)
                    model.runner_options = dict(CPU_FALLBACK)
                    model._previous_prefix = None
                    model.retention_policy = self.retention
                    model.stream = True
                    return True, "Adaptive Radeon armed for this session. Each neural turn checks power, placement and memory."
                except (OSError, HTTPException, ValueError, TypeError):
                    return False, "Could not verify the managed Radeon runtime. Previous request policy retained."
            finally:
                model.engine_gate.release()
        finally:
            self._resource_gate.release()

    def gpu_first_trial(self, name, host, model):
        # Selection is explicit, idle and read-only. Never restart an external engine.
        if not self._resource_gate.acquire(blocking=False):
            return None
        try:
            if not model.engine_gate.acquire(blocking=False):
                return None
            try:
                if not self.verified_owned():
                    return None
                report=self.performance_snapshot(model.model)
                return gpu_trial_options(name,host,report,self.runtime_json("tags"))
            except (OSError,HTTPException,ValueError,TypeError,KeyError,AttributeError):
                return None
            finally:
                model.engine_gate.release()
        finally:
            self._resource_gate.release()

    def activate_docked_acceleration(self, host, model, progress, notify):
        """One explicit session selection: owned Vulkan -> gated GPU-first.
        Do not touch an external engine, unknown hardware, or battery operation.
        Preserve the existing per-request pin/eligibility latch and no-retry rule.
        """
        if not self._resource_gate.acquire(blocking=False):
            return False,"Engine is busy; current configuration retained."
        try:
            if not model.engine_gate.acquire(blocking=False):
                return False,"Inference is busy; current configuration retained."
            try:
                if model.model!=PINNED_TAG:
                    return False,"Approved model identity required; no restart or change."
                if not self.verified_owned():
                    return False,"MIA-owned engine could not be verified; no restart or change."
                report=self.performance_snapshot(model.model)
                inventory=self.runtime_json("tags",timeout=.5)
                if not docked_preflight(host,report,inventory):
                    return False,"Docked Z2 A, pinned runtime/model and memory headroom are required."
                if report.get("owned_launch_vulkan_setting") not in ("1","true","True"):
                    detail=self.request_vulkan(True,progress)
                    if not self.verified_owned() or self.status!="ready":
                        return False,detail
                report=self.performance_snapshot(model.model)
                inventory=self.runtime_json("tags",timeout=.5)
                options=gpu_trial_options("gpu-first-parallel",host,report,inventory)
                if options is None:
                    # No implicit offload after an unsuccessful eligibility check.
                    model.runner_options=dict(CPU_FALLBACK)
                    model.request_policy=self.experimental_request_policy(
                        "gpu-first-parallel",host,model,CPU_FALLBACK,notify)
                    model.request_policy.latch("docked_admission_failed")
                    model._previous_prefix=None
                    return False,"Vulkan/GPU admission not established. Verified CPU fallback requested."
                model.runner_options=dict(options)
                model.request_policy=self.experimental_request_policy(
                    "gpu-first-parallel",host,model,options,notify)
                model.retention_policy=self.retention
                model.stream=True
                model._previous_prefix=None
                return True,"Docked GPU-first request armed with two CPU threads and adaptive retention. Actual backend and speed remain to be measured."
            except (OSError,HTTPException,ValueError,TypeError,KeyError,AttributeError):
                return False,"Unable to verify docked acceleration; no performance claim."
            finally:
                model.engine_gate.release()
        finally:
            self._resource_gate.release()

    def release_for_comparison(self):
        """Only on explicit comparison under both gates. Never estimate free RAM by
        adding resident model size. Unload one verified owned model and resample.
        """
        if not self.runtime_trial or self.managed_cache is None or not self.verified_owned():
            return False
        process = self.owned
        try:
            resident = self.runtime_json("ps", timeout=1)
            if resident.get("models") == []:
                return True
            if (len(resident.get("models", [])) != 1 or installed_digest(resident) != PINNED_DIGEST
                    or self.owned is not process or not self.verified_owned()):
                return False
            request = Request(f"http://127.0.0.1:{self.port}/api/generate",
                              data=json.dumps({"model":PINNED_TAG,"keep_alive":0,"stream":False}).encode(),
                              headers={"Content-Type":"application/json"})
            with build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=5) as response:
                if json.loads(response.read(4096)).get("done") is not True:
                    return False
            deadline=time.monotonic()+5
            while time.monotonic()<deadline and self.owned is process and self.verified_owned():
                if self.runtime_json("ps",timeout=.5).get("models") == []:
                    return True
                time.sleep(.1)
        except (OSError,HTTPException,ValueError,TypeError,AttributeError):
            pass
        return False

    def comparison_admitted(self, report, layers, previous, *, context=4096):
        try:
            if (not self.verified_owned() or report.get("runtime_verified_owned") is not True
                    or not report.get("runtime_trial") or report.get("ollama_version") != CANDIDATE_VERSION
                    or installed_digest(self.runtime_json("tags", timeout=.5)) != PINNED_DIGEST):
                return False
        except (OSError, HTTPException, ValueError, TypeError):
            return False
        if layers not in (0, 4, 16, 37) or context not in (2048, 4096):
            return False
        if layers == 4 and context != 2048:
            return False
        if previous is None:
            if (report.get("resident_models_count") != 0
                    or (report.get("allocation") or {}).get("placement") != "not_loaded"):
                return False
        elif (report.get("resident_models_count") != 1
              or (report.get("allocation") or {}).get("digest") != PINNED_DIGEST
              or (report.get("allocation") or {}).get("context_length") != context
              or report.get("runner_generation") is None
              or report["runner_generation"] != previous.get("runner_generation")
              or report.get("external_power") is not previous.get("external_power")):
            return False
        if layers == 0:
            return True
        if layers in (4, 16) and context == 2048:
            return compact_hybrid_admitted(report, reuse=previous is not None, small_comparison=layers == 4)
        power = report.get("external_power")
        battery = report.get("battery_percent")
        if power is not True and (power is not False or layers != 16
                                   or type(battery) is not int or not 35 <= battery <= 100):
            return False
        if previous is None:
            needed = 8 if layers == 37 else 6 if power else 7
        else:
            if verified_vulkan_generation(report) is None or report.get("offloaded_layers") != layers:
                return False
            needed = 4 if power else 5
        ram = memory_headroom(report)
        return (not report.get("ambiguous_vulkan_devices") and not report.get("software_vulkan")
                and report.get("requested_vulkan") is True
                and report.get("radeon_vulkan_discovered") is True
                and report.get("owned_launch_vulkan_setting") in ("1", "True", "true")
                and type(ram) is int and ram >= needed * GIB)

    def comparison(self, model, progress):
        """Serialize optional comparison against preload and interactive model I/O."""
        from mia_awareness import host_identity
        host = host_identity()

        def admit_gpu(name, report):
            if (not self.verified_owned() or report.get("radeon_vulkan_discovered") is not True
                    or report.get("external_power") is not True):
                return False
            try:
                inventory = self.runtime_json("tags", timeout=.5)
                trial = name if name in GPU_TRIALS else "gpu-first"
                return gpu_trial_options(trial, host, report, inventory) is not None
            except (OSError, HTTPException, ValueError):
                return False

        def busy():
            return {"model":model.model,"results":[],"pressure_stop":False,"skipped_busy":True,
                    "note":"Comparison skipped: local inference or model preload is busy. Retry when idle."}
        if not self._resource_gate.acquire(blocking=False):
            return busy()
        try:
            if not model.engine_gate.acquire(blocking=False):
                return busy()
            try:
                if self.managed_cache is not None and ally_managed_host(host) and self.runtime_trial:
                    if model.model != PINNED_TAG:
                        return busy()
                    return quick_performance_benchmark(progress, model.model, port=self.port, managed_comparison=self,
                        snapshot=lambda layers:self.performance_snapshot(model.model,requested_layers=layers))
                return quick_performance_benchmark(progress,model.model,port=self.port,
                    snapshot=lambda layers:self.performance_snapshot(model.model,requested_layers=layers),admit_gpu=admit_gpu)
            finally:
                model.engine_gate.release()
        finally:
            self._resource_gate.release()

    def _report(self,status,detail):
        self.status=status
        self.detail=detail
        return status

    def _inventory_result(self,models):
        if self.managed_cache is not None and not self.verified_owned():
            return self._report("unavailable", "The managed inference port is occupied by an unowned service.")
        if self.runtime_trial:
            if (not self.verified_owned() or
                    self.runtime_json("version").get("version") != CANDIDATE_VERSION):
                return self._report("unavailable", "The candidate service could not be attributed to MIA.")
            if installed_digest(self.runtime_json("tags")) != PINNED_DIGEST:
                return self._report("missing_model", "The candidate requires the existing verified Qwen model.")
        elif self.managed_cache is not None and installed_digest(self.runtime_json("tags")) != PINNED_DIGEST:
            return self._report("missing_model", "The managed runtime requires the verified Qwen model.")
        if DEFAULT_MODEL in models:
            return self._report("ready","Local service reachable; required model installed. Inference not yet tested.")
        return self._report("missing_model","Local service reachable; required Qwen model missing.")

    def prepare(self,progress, *, allow_unbound_timeout=False):
        if self._timed_out_owned is not None:
            if self._timed_out_owned is self.owned and self.verified_owned():
                if not self._resource_gate.acquire(blocking=False):
                    return self._report("unavailable", "Local runtime work is busy. Retry when it is ready.")
                try:
                    if self._timed_out_owned is self.owned and self.verified_owned():
                        progress("Restarting the MIA-owned engine after the previous failure...")
                        self.close()
                        allow_unbound_timeout = True
                finally:
                    self._resource_gate.release()
            self._timed_out_owned = None
        try:
            models=self.models()
            return self._inventory_result(models)
        except (OSError,HTTPException,ValueError,KeyError,TypeError) as exc:
            if self.owned is not None and self.owned.poll() is None:
                return self.wait_ready(progress)
            self.close()
            cause=exc.reason if isinstance(exc,URLError) else exc
            unbound_timeout=False
            if isinstance(cause,TimeoutError):
                unbound_timeout=(allow_unbound_timeout or self.runtime_trial) and self.port_unbound()
                if not unbound_timeout:
                    return self._report("unavailable","Timed out checking the local AI engine. Retry when it is ready.")
            refused=isinstance(cause,ConnectionRefusedError) or (
                isinstance(cause,OSError) and (cause.errno==errno.ECONNREFUSED or getattr(cause,"winerror",None)==10061)
            )
            # Windows can time out while the verified child releases its port.
            # The new serve must win the bind and prove its own listener before
            # the candidate becomes ready. Pre-existing listeners are untouched.
            if not refused and not unbound_timeout:
                return self._report("unavailable","Could not read an Ollama model list on the local inference port. Check the local AI service, then retry.")
        try:
            executable=str(verify_candidate(Path.home())) if self.runtime_trial else locate_ollama()
        except (OSError, ValueError, TypeError):
            return self._report("unavailable", "The staged Ollama candidate failed integrity verification.")
        if not executable:
            return self._report("unavailable","Ollama executable not found. Check its installation.")
        progress("Starting local AI engine...")
        try:
            env=dict(os.environ,OLLAMA_HOST=f"127.0.0.1:{self.port}",
                     OLLAMA_NUM_PARALLEL="1",OLLAMA_MAX_LOADED_MODELS="1")
            if self.managed_cache is not None:
                env["OLLAMA_MODELS"]=str(self.managed_cache)
            if self.runtime_trial:
                env["OLLAMA_DEBUG"]="1"  # Only parsed runner diagnostics are retained.
            # Retain the existing model cache; no download or copy at startup.
            # The engine executable may be managed by MIA or already installed.
            flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
            if performance_enabled():
                # Limit memory contention. Only affects a server MIA starts.
                env.update(OLLAMA_NUM_PARALLEL="1",OLLAMA_MAX_LOADED_MODELS="1")
                if os.environ.get("MIA_VULKAN","")=="1":
                    env["OLLAMA_VULKAN"]="1"
                if sys.platform=="win32":
                    flags |= getattr(subprocess,"ABOVE_NORMAL_PRIORITY_CLASS",0x8000)
            if self.vulkan_override is not None:
                acceleration_environment(env, vulkan=self.vulkan_override, flash=self.flash_override, cache=self.kv_override)
                env.update(OLLAMA_NUM_PARALLEL="1",OLLAMA_MAX_LOADED_MODELS="1")
            self.launched_vulkan=env.get("OLLAMA_VULKAN")
            self.evidence=EngineEvidence()
            self.owned=subprocess.Popen([executable,"serve"],
                env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                creationflags=flags)
            self.evidence.attach(self.owned.stderr)
            self._close_tree=own_windows_process_tree(self.owned)
        except OSError:
            # A login-started service might have become available meanwhile.
            try:
                return self._inventory_result(self.models())
            except (OSError,HTTPException,ValueError,KeyError,TypeError):
                return self._report("unavailable","Could not start the installed Ollama executable.")
        return self.wait_ready(progress)

    def wait_ready(self,progress):
        progress("Checking local AI engine readiness...")
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            try:
                models=self.models()
                if self.runtime_trial and not self.verified_owned() and self.owned is not None and self.owned.poll() is None:
                    time.sleep(.3)
                    continue
                return self._inventory_result(models)
            except (OSError,HTTPException,ValueError,KeyError,TypeError):
                # Windows login may start its own Ollama concurrently. A child
                # exiting on a port conflict does not prove the service is down.
                time.sleep(.3)
        # Keep a still-starting owned server alive for the next request; never
        # kill an external server or discard a live handle on a slow boot.
        if self.owned is not None and self.owned.poll() is not None:
            self.close()
        return self._report("unavailable","Local service did not respond within the startup window. Retry is available.")

    def select_runtime_trial(self, enabled, model, progress):
        """Explicit session switch. Stage/install and default discovery are independent."""
        if not self._resource_gate.acquire(blocking=False):
            return False, "Local runtime work is busy."
        try:
            if not model.engine_gate.acquire(blocking=False):
                return False, "Inference is busy."
            try:
                if enabled == self.runtime_trial:
                    return True, "The requested runtime is already selected."
                if enabled:
                    if model.model != PINNED_TAG:
                        return False, "Select the approved Qwen model before starting the runtime trial."
                    try:
                        verify_candidate(Path.home())
                        self.runtime_json("tags", timeout=.5)
                        if not self.verified_owned():
                            return False, "An external local engine is using the Ollama port."
                    except URLError as exc:
                        cause = exc.reason
                        if not (isinstance(cause, ConnectionRefusedError) or
                                getattr(cause, "winerror", None) == 10061 or
                                (isinstance(cause, TimeoutError) and self.port_unbound())):
                            return False, "Could not safely verify the local inference port."
                    except TimeoutError:
                        if not self.port_unbound():
                            return False, "Could not safely verify the local inference port."
                    except (OSError, HTTPException, ValueError, TypeError):
                        return False, "Stage and verify the candidate runtime before selecting it."
                previous = self.runtime_trial, self.vulkan_override, self.flash_override, self.kv_override
                owned_handoff = self.verified_owned()
                self.close()
                self.runtime_trial = enabled
                self.vulkan_override = False if enabled or self.managed_cache is not None else None
                self.flash_override = self.kv_override = None
                if self.prepare(progress, allow_unbound_timeout=enabled or owned_handoff) != "ready":
                    failure = self.detail
                    self.close()
                    self.runtime_trial, self.vulkan_override, self.flash_override, self.kv_override = previous
                    state = self.prepare(progress, allow_unbound_timeout=owned_handoff)
                    return False, f"Runtime switch failed. {failure} Previous selection restored ({state})."
                model.runner_options = dict(CPU_FALLBACK)
                model.request_policy = None
                model._previous_prefix = None
                return True, f"Session runtime selected. {self.detail}"
            finally:
                model.engine_gate.release()
        finally:
            self._resource_gate.release()

    def request_vulkan(self,enabled,progress,*,flash=None,cache=None):
        """Restart only an engine launched by this instance; never stop external Ollama."""
        if type(enabled) is not bool:
            raise ValueError("Invalid Vulkan preference")
        if self.owned is None or self.owned.poll() is not None:
            try:
                models=self.models()
                self._inventory_result(models)
                return "Existing Ollama service is external to MIA; no restart or backend change performed. Its Vulkan support depends on its installed version and startup configuration."
            except (OSError,HTTPException,ValueError,KeyError,TypeError) as exc:
                cause=exc.reason if isinstance(exc,URLError) else exc
                if not isinstance(cause,ConnectionRefusedError) and not (
                        isinstance(cause,OSError) and (cause.errno==errno.ECONNREFUSED or getattr(cause,"winerror",None)==10061)):
                    return "Local port did not confirm an unavailable service. Retry after checking the local engine."
        acceleration_environment({},vulkan=enabled,flash=flash,cache=cache)
        previous=self.vulkan_override,self.flash_override,self.kv_override
        self.close()
        self.vulkan_override=enabled
        self.flash_override,self.kv_override=flash,cache
        state=self.prepare(progress)
        if state!="ready":
            self.close()
            self.vulkan_override,self.flash_override,self.kv_override=previous
            state=self.prepare(progress)
            return "Experimental Vulkan request did not become ready. Previous launch configuration restored; runtime: "+state+". No external service was stopped."
        if self.owned is None or self.owned.poll() is not None:
            return "An external Ollama service became available; Vulkan request was not applied to it."
        return "MIA-owned Ollama restarted with Vulkan "+("requested" if enabled else "disabled")+". Actual model allocation and performance must be measured; backend is not yet verified."

    def warm_owned_async(self, model, *, explicit=False):
        """Opportunistic one-shot preload, never queued behind user inference."""
        if getattr(model,"request_policy",None) is not None:
            self.preload_status="skipped_experimental_request_policy"
            return False
        if self._preload_attempted and not (explicit and self.preload_status=="skipped_foreground"):
            return False
        if not (explicit or (performance_enabled() and os.environ.get("MIA_PRELOAD") == "1")):
            return False
        if not (self.status == "ready" and self.owned is not None and self.owned.poll() is None
                and self.evidence is not None and self.evidence.listening(self.port)):
            self.preload_status="skipped_unowned_or_not_ready"
            return False
        from mia_awareness import device_status
        ram=device_status().get("available_ram_bytes")
        if type(ram) is not int or ram<6*1024**3:
            self.preload_status="skipped_low_or_unknown_ram"
            return False
        from mia_mind import LocalModel
        options=dict(model.runner_options)
        loader=LocalModel(model.model, keep_alive=model.effective_keep_alive())
        loader.api_port=self.port
        process=self.owned
        answer_calls=model.answer_calls
        self._preload_attempted=True
        self.preload_status="scheduled"

        def warm():
            if not explicit and self._foreground_requested.wait(1.0):
                self.preload_status="skipped_foreground"
                return
            # Never wait behind an interactive call or use stale configuration.
            # The loader has its own lock; this acquired gate serializes it with
            # the real adapter without deadlocking on its non-reentrant lock.
            if not self._resource_gate.acquire(blocking=False):
                self.preload_status="skipped_busy"
                return
            if not model.engine_gate.acquire(blocking=False):
                self._resource_gate.release()
                self.preload_status="skipped_busy"
                return
            try:
                if not explicit and self._foreground_requested.is_set():
                    self.preload_status="skipped_foreground"
                    return
                if (self.owned is not process or process.poll() is not None or
                        model.answer_calls != answer_calls or model.runner_options != options):
                    self.preload_status="skipped_changed"
                    return
                if not self.verified_owned():
                    self.preload_status="skipped_unowned_or_not_ready"
                    return
                ram=device_status().get("available_ram_bytes")
                if type(ram) is not int or ram<6*1024**3:
                    self.preload_status="skipped_low_or_unknown_ram"
                    return
                if not explicit and self._foreground_requested.is_set():
                    self.preload_status="skipped_foreground"
                    return
                self.preload_status="loading"
                started=time.perf_counter()
                try:
                    loader.preload(options=options)
                finally:
                    self.preload_wall_seconds=round(time.perf_counter()-started,3)
                self.preload_status="completed"
            except (OSError,HTTPException,ValueError,TypeError):
                self.preload_status="failed"
            finally:
                model.engine_gate.release()
                self._resource_gate.release()

        Thread(target=warm, daemon=True, name="mia-model-preload").start()
        return True

    def performance_snapshot(self, model, *, requested_layers=None):
        owned = self.owned is not None and self.owned.poll() is None
        evidence = self.evidence if owned and self.evidence is not None and self.evidence.listening(self.port) else None
        requested = None
        if evidence is not None and self.launched_vulkan is not None:
            requested = self.launched_vulkan.strip().lower() in ("1","true")
        return {**performance_snapshot(model, port=self.port, evidence=evidence, requested_vulkan=requested, requested_layers=requested_layers),
                "runtime_owned": owned, "runtime_verified_owned": evidence is not None,
                "owned_launch_vulkan_setting": self.launched_vulkan if owned else None,
                "runtime_trial": self.runtime_trial and evidence is not None,
                "preload_status": self.preload_status,
                "preload_wall_seconds": self.preload_wall_seconds}

    def close(self):
        try:
            if self.owned is not None and self.owned.poll() is None:
                self.owned.terminate()
                try:
                    self.owned.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.owned.kill()
                    self.owned.wait()
        finally:
            if self._close_tree is not None:
                self._close_tree()
                self._close_tree=None
            self.owned=None
            self._timed_out_owned=None
            self.evidence=None
            self._preload_attempted=False
            self.preload_status="not_requested"
            self.preload_wall_seconds=None
