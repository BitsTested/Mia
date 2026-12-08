"""Opt-in GPU-first candidate policy; requests are not hardware measurements."""
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG

GIB=1024**3
GPU_TRIALS={
    "gpu-first": {"num_ctx":8192,"num_gpu":37,"num_thread":4},
    "gpu-first-parallel": {"num_ctx":8192,"num_gpu":37,"num_thread":2},
}
CPU_FALLBACK={"num_ctx":8192,"num_gpu":0,"num_thread":4}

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
            or report.get("ollama_version")!="0.12.11"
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
