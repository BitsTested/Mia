"""Opt-in GPU-first candidate policy; requests are not hardware measurements."""
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
from tools.install_managed_ollama import CANDIDATE_VERSION, VERSION

GIB=1024**3
GPU_TRIALS={
    "gpu-first": {"num_ctx":8192,"num_gpu":37,"num_thread":4},
    "gpu-first-parallel": {"num_ctx":8192,"num_gpu":37,"num_thread":2},
    "hybrid-16": {"num_ctx":8192,"num_gpu":16,"num_thread":4},
}
CPU_FALLBACK={"num_ctx":8192,"num_gpu":0,"num_thread":4}

def eligible_version(report):
    version = report.get("ollama_version")
    return version == VERSION or (version == CANDIDATE_VERSION and report.get("runtime_trial") is True)

def installed_digest(payload, model=PINNED_TAG):
    if not isinstance(payload,dict) or not isinstance(payload.get("models"),list):
        return None
    rows=payload["models"]
    if any(not isinstance(r,dict) for r in rows):
        return None
    matches=[r for r in rows if model in (r.get("name"),r.get("model"))]
    if len(matches)!=1:
        return None
    row=matches[0]
    if any(k in row and row[k]!=model for k in ("name","model")):
        return None
    value=row.get("digest")
    return value.removeprefix("sha256:").lower() if isinstance(value,str) else None

def gpu_trial_options(name,host,report,inventory):
    """Allow a request only on known docked Z2 A with owned Vulkan discovery.
    Discovery does NOT bind the backend to the model or prove acceleration.
    """
    if name not in GPU_TRIALS:
        raise ValueError("Unknown GPU trial")
    ram=report.get("available_ram_bytes")
    if (host.get("device")!="ASUS ROG Xbox Ally (2025, Z2 A)"
            or report.get("runtime_verified_owned") is not True
            or report.get("owned_launch_vulkan_setting") not in ("1","true","True")
            or report.get("radeon_vulkan_discovered") is not True
            or report.get("external_power") is not True
            or type(ram) is not int or ram<6*GIB
            or not eligible_version(report)
            or installed_digest(inventory)!=PINNED_DIGEST):
        return None
    count=report.get("resident_models_count")
    allocation=report.get("allocation") or {}
    if type(count) is not int or count not in (0,1):
        return None
    if count==1 and allocation.get("digest")!=PINNED_DIGEST:
        return None
    if count==0 and allocation.get("placement")!="not_loaded":
        return None
    return dict(GPU_TRIALS[name])

def placement_observation(before,after):
    """Never infer runner backend or utilization from memory placement."""
    a=after.get("allocation") or {}
    if a.get("digest")!=PINNED_DIGEST:
        return "unverified"
    size,gpu=a.get("model_bytes"),a.get("gpu_bytes")
    if type(size) is not int or type(gpu) is not int or not 0<=gpu<=size or size==0:
        return "unverified"
    if gpu==0:return "cpu_allocation"
    return "gpu_dominant_allocation" if gpu/size>=.9 else "partial_gpu_allocation"


class ExperimentalRequestPolicy:
    """One session's explicit experiment; recheck before each actual request.

    Called under the adapter's existing engine gate. No retries, no restarts,
    no profile reads. Once disqualified, latch CPU until explicit reselection.
    Post-request allocation is a sample, never proof of model-bound execution.
    """
    def __init__(self,name,host,options,observe,notify=lambda _report:None):
        self.name=name
        self.host=dict(host)
        self.desired=dict(options)
        self.observe=observe
        self.notify=notify
        self.active=True
        self.reason=None
        self.last={}
    def latch(self,reason):
        self.active=False
        if self.reason is None:self.reason=reason
    def before(self,options):
        self.last={"trial":self.name,"requested_options":dict(options),
                   "effective_options":None,"model_backend_binding":"unverified",
                   "actual_execution_backend":"unknown","allocation_after":None,
                   "gpu_utilization_percent":None}
        try:
            report,inventory=self.observe()
        except Exception:
            self.latch("runtime_evidence_unavailable")
            self.last["fallback_reason"]=self.reason
            self.notify(dict(self.last))
            raise ConnectionError("Experimental runtime evidence unavailable; request not sent.")
        if installed_digest(inventory)!=PINNED_DIGEST:
            self.latch("pinned_inventory_unverified")
            self.last["fallback_reason"]=self.reason
            self.notify(dict(self.last))
            raise ConnectionError("Approved neural model identity could not be verified; request not sent.")
        if self.active and gpu_trial_options(self.name,self.host,report,inventory) is None:
            reason=("undocked_or_power_unknown" if report.get("external_power") is not True else
                    "insufficient_or_unknown_memory" if type(report.get("available_ram_bytes")) is not int or report["available_ram_bytes"]<6*GIB else
                    "runtime_eligibility_lost")
            self.latch(reason)
        effective=dict(self.desired if self.active else CPU_FALLBACK)
        self.last.update(effective_options=effective,eligible_for_gpu_request=self.active,
                         fallback_reason=self.reason,
                         before_allocation=(report.get("allocation") or {}).copy(),
                         runner_generation_before=report.get("runner_generation"))
        return effective
    def after(self,completed):
        if self.last.get("effective_options") is None:
            return
        sent=dict(self.last["effective_options"])
        if not completed:self.latch("request_failed")
        try:
            report,inventory=self.observe()
            pinned=installed_digest(inventory)==PINNED_DIGEST
            placement=placement_observation({},report) if pinned else "unverified"
            alloc=(report.get("allocation") or {}).copy()
            self.last.update(allocation_after=alloc,allocation_observation=placement,
                             runner_generation_after=report.get("runner_generation"),
                             sampled_runner_backend=report.get("backend"),
                             runtime_reported_layers=report.get("offloaded_layers"),
                             observation_scope="post-request sample; not proof of actual turn backend")
            if sent.get("num_gpu",0)>0 and self.active:
                if placement=="cpu_allocation":self.latch("cpu_allocation_observed")
                elif placement=="unverified":self.latch("accelerator_allocation_unverified")
                elif gpu_trial_options(self.name,self.host,report,inventory) is None:self.latch("post_request_eligibility_lost")
        except Exception:
            self.last["allocation_observation"]="unverified"
            self.latch("post_request_evidence_unavailable")
        self.last.update(request_transport_completed=bool(completed),fallback_reason=self.reason,
                         next_request_options=dict(self.desired if self.active else CPU_FALLBACK))
        self.notify(dict(self.last))
    def failed(self):
        self.latch("request_failed")
        self.last.update(request_failed=True,fallback_reason=self.reason,next_request_options=dict(CPU_FALLBACK))
        self.notify(dict(self.last))

def docked_preflight(host,report,inventory):
    """Pre-restart admission; not proof of GPU execution or model residency."""
    ram=report.get("available_ram_bytes")
    return (host.get("device")=="ASUS ROG Xbox Ally (2025, Z2 A)"
            and report.get("runtime_verified_owned") is True
            and report.get("external_power") is True
            and type(ram) is int and ram>=6*GIB
            and eligible_version(report)
            and installed_digest(inventory)==PINNED_DIGEST)
