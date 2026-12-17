"""Bounded observations from an Ollama process launched by MIA."""
import io
import re
from threading import Lock, Thread


_LISTENER = re.compile(rb'source=routes\.go:\d+ msg="Listening on 127\.0\.0\.1:(\d{1,5}) \(version [^" ]+\)"')
_COMPUTE = re.compile(rb'msg="inference compute" [^\r\n]*?\blibrary=(Vulkan|ROCm|CUDA|Metal|CPU)\b', re.I)
_COMMIT = re.compile(rb'source=runner\.go:\d+ msg=load request="\{Operation:commit[ \}]')
_WEIGHTS = re.compile(rb'level=INFO source=device\.go:\d+ msg="model weights" device=(Vulkan|ROCm|CUDA|Metal|CPU)\d*\b', re.I)
_LLAMA_SERVER_START = re.compile(rb'source=llama_server\.go:\d+ msg="starting llama-server"')
_LLAMA_SERVER_READY = re.compile(rb'source=llama_server\.go:\d+ msg="llama-server started in [0-9.]+ seconds"')
_USING_VULKAN = re.compile(rb"^llama_model_load[^ :]*:\s+using device Vulkan\d+ \(.*?\b(?:AMD|Radeon)\b", re.I)
_LEGACY_WEIGHTS = re.compile(rb"^[A-Za-z_][A-Za-z0-9_]*:\s+(Vulkan|ROCm|CUDA|Metal|CPU)\d*(?:_Mapped)?\s+model buffer size\s*=", re.I)
_LAYERS = re.compile(rb'\boffloaded (\d{1,3})/(\d{1,3}) layers to GPU\b')
_CACHE_SLOT = re.compile(rb'source=cache\.go:\d+ msg="loading cache slot" .*?\bused=(\d{1,7}) remaining=(\d{1,7})\b')
_LLAMA_FA = re.compile(rb'^llama_context:\s+flash_attn\s*=\s*(enabled|disabled)\s*$')
_LLAMA_KV = re.compile(rb'^llama_kv_cache(?:_unified)?:\s+size\s*[:=].*?\bK\s*\((f16|q8_0|q4_0)\).*?\bV\s*\(\1\)')
_FEATURE_REASONS = {
    b'flash attention enabled but not supported by gpu': 'flash_backend_unsupported',
    b'flash attention enabled but not supported by model': 'flash_model_unsupported',
    b'kv cache type not supported by model': 'cache_model_unsupported',
    b'quantized kv cache requested but flash attention disabled': 'cache_requires_flash',
}
_CACHE_TYPES = ("f16", "q8_0", "q4_0")

def acceleration_environment(env, *, vulkan, flash=None, cache=None):
    if cache is not None and cache not in _CACHE_TYPES:
        raise ValueError("Unsupported KV cache type")
    if cache in ("q8_0", "q4_0") and flash is not True:
        raise ValueError("Quantized KV cache requires requested Flash Attention")
    for key, flag in (("OLLAMA_VULKAN", vulkan), ("OLLAMA_FLASH_ATTENTION", flash)):
        if flag is not None:
            if type(flag) is not bool:
                raise ValueError("Invalid acceleration flag")
            env[key] = "1" if flag else "0"
    if cache is not None:
        env["OLLAMA_KV_CACHE_TYPE"] = cache
    return env


class EngineEvidence:
    """Drain stderr, retaining only fixed labels, booleans and bounded integers."""
    def __init__(self):
        self._lock = Lock()
        self._port = None
        self._discovered = set()
        self._vulkan_index = None
        self._discovery = {}
        self._warnings = set()
        self._runner = {}
        self._devices = set()
        self._active = None
        self._loading = False
        self._generation = 0
        self._requests = {}
        self._pending_warnings = set()
        self._cache_count = 0
        self._cache = None

    def attach(self, pipe):
        if isinstance(pipe, io.BufferedIOBase):
            Thread(target=self._drain, args=(pipe,), daemon=True, name="mia-ollama-diagnostics").start()

    def _drain(self, pipe):
        with pipe:
            remainder = False
            while line := pipe.readline(4096):
                complete = line.endswith(b"\n")
                if complete and not remainder:
                    self.observe(line)
                remainder = not complete

    def observe(self, line):
        if len(line) > 4096:
            return
        with self._lock:
            if m := _LISTENER.search(line):
                self._port = int(m[1])
            # Discovery belongs to this owned process, before any runner
            # allocation. Preserve only fixed facts from the v0.15.6 log.
            if b'source=runner.go:' in line:
                if m := re.search(rb'msg="evaluating which, if any, devices to filter out" initial_count=(\d{1,3})\b', line):
                    self._discovery["devices_before_filtering"] = int(m[1])
                if b'msg="experimental Vulkan support disabled.' in line:
                    self._discovery["vulkan_disabled_by_runtime"] = True
                if b'msg="failed to start runner to discovery GPUs"' in line:
                    self._discovery["discovery_runner_error"] = True
                if b'msg="dropping duplicate device"' in line and re.search(rb'\blibrary=Vulkan\b', line, re.I):
                    self._discovery["duplicate_vulkan_filtered"] = True
            if m := _COMPUTE.search(line):
                backend = m[1].decode("ascii").lower()
                # Vendor details are never stored or exported.
                radeon = backend == "vulkan" and bool(re.search(rb'\b(?:Radeon|AMD)\b', line, re.I))
                if backend == "vulkan":
                    if device := re.search(rb'\bname=Vulkan(\d{1,3})\b', line):
                        index = int(device[1])
                        if self._vulkan_index is not None and index != self._vulkan_index:
                            # An external Radeon and the APU share a vendor.
                            self._discovery["ambiguous_vulkan_devices"] = True
                        self._vulkan_index = index
                    if re.search(rb'\b(?:llvmpipe|lavapipe|swiftshader|softpipe)\b', line, re.I):
                        self._discovery["software_vulkan"] = True
                        radeon = False
                self._discovered.add((backend, radeon))
                # A Vulkan allocation on a host with a second vendor's
                # Vulkan adapter cannot be attributed to the built-in Radeon.
                if ("vulkan", True) in self._discovered and ("vulkan", False) in self._discovered:
                    self._discovery["ambiguous_vulkan_devices"] = True
                if radeon and b"type=iGPU" in line:
                    self._discovery["integrated_radeon_vulkan"] = True
            if line.startswith(b"ggml_vulkan: Warning: Device type is CPU."):
                self._discovery["software_vulkan"] = True
            if _USING_VULKAN.search(line):
                self._discovered.add(("vulkan", True))
                if ("vulkan", False) in self._discovered:
                    self._discovery["ambiguous_vulkan_devices"] = True
            if m := _CACHE_SLOT.search(line):
                self._cache_count += 1
                self._cache = (self._cache_count, int(m[1]), int(m[2]))
            for marker, label in _FEATURE_REASONS.items():
                if b'msg="' + marker + b'"' in line:
                    self._pending_warnings.add(label)
            if _COMMIT.search(line) or _LLAMA_SERVER_START.search(line):
                self._loading = True
                self._generation += 1
                self._devices = set()
                self._runner = {}
                self._active = None
                self._warnings=self._pending_warnings
                self._pending_warnings=set()
                self._requests = {}
                if m := re.search(rb'\bFlashAttention:(true|false|Enabled|Disabled)\b', line):
                    self._requests["runner_flash_attention"] = m[1] in (b"true", b"Enabled")
                if m := re.search(rb'\bKvCacheType:(f16|q8_0|q4_0)\b', line):
                    self._requests["runner_kv_cache_type"] = m[1].decode("ascii")
                for field, key in ((b'BatchSize', "runner_batch"), (b'NumThreads', "runner_threads")):
                    if m := re.search(rb'\b' + field + rb':(\d{1,6})\b', line):
                        self._requests[key] = int(m[1])
            if self._loading:
                if m := _WEIGHTS.search(line) or _LEGACY_WEIGHTS.match(line):
                    self._devices.add(m[1].decode("ascii").lower())
                if m := _LAYERS.search(line):
                    self._runner.update(offloaded_layers=int(m[1]), total_layers=int(m[2]))
                if m := _LLAMA_FA.match(line):
                    self._runner["flash_attention"] = m[1] == b"enabled"
                if m := _LLAMA_KV.match(line):
                    self._runner["kv_cache_type"] = m[1].decode("ascii")
                if (_LLAMA_SERVER_READY.search(line)
                        or re.search(rb'source=server\.go:\d+ msg="llama runner started in [0-9.]+ seconds"', line)):
                    self._loading = False
                    self._active = (dict(self._requests), dict(self._runner), set(self._devices))

    def listening(self, port):
        with self._lock:
            return self._port == port

    def cache_observation(self):
        with self._lock:
            return self._cache

    def server_discovery(self):
        """Server-lifetime discovery only; no claim about the current model."""
        with self._lock:
            return {"backends": sorted({name for name, _ in self._discovered}),
                    "radeon_vulkan_discovered": any(radeon for _, radeon in self._discovered)}

    def active_generation(self):
        """In-memory runner epoch; unavailable while loading or without a completed runner."""
        with self._lock:
            return self._generation if self._active is not None and not self._loading else None

    def diagnostics(self, allocation, *, requested_vulkan=None, requested_layers=None, single_resident=False):
        with self._lock:
            backend, evidence = "unknown", None
            runtime = {}
            placement = allocation.get("placement")
            if placement == "cpu":
                backend, evidence = "cpu", "resident model reports zero GPU bytes"
            if self._active and single_resident and placement in ("cpu", "gpu", "hybrid"):
                accepted, runtime, devices = self._active
                runtime = {**accepted, **runtime}
                accelerated = devices - {"cpu"}
                if (placement in ("gpu", "hybrid") and len(accelerated) == 1
                        and next(iter(accelerated)) in {name for name,_ in self._discovered}):
                    backend = next(iter(accelerated))
                    evidence = "loaded runner weights and resident GPU allocation"
            return {"backend": backend, "backend_evidence": evidence, **self._discovery,
                    "requested_vulkan": requested_vulkan,
                    "cpu_fallback_observed": requested_vulkan is True and requested_layers != 0 and backend == "cpu",
                    "discovered_backends": sorted({name for name, _ in self._discovered}),
                    "radeon_vulkan_discovered": any(is_radeon for _, is_radeon in self._discovered),
                    "engine_warnings": sorted(self._warnings | self._pending_warnings),
                    "flash_attention": runtime.get("flash_attention"),
                    "kv_cache_type": runtime.get("kv_cache_type"),
                    "gpu_utilization_percent": None,
                    "runner_generation": self._generation if self._active is not None and not self._loading else None,
                    **runtime}


def own_windows_process_tree(process):
    """Use a kill-on-close Job Object for this new child and its future runners."""
    import os
    if os.name != "nt" or type(getattr(process,"pid",None)) is not int:
        return None
    import ctypes
    from ctypes import wintypes

    class BasicLimit(ctypes.Structure):
        _fields_ = [("per_process_time",ctypes.c_int64),("per_job_time",ctypes.c_int64),
                    ("flags",wintypes.DWORD),("minimum_working_set",ctypes.c_size_t),
                    ("maximum_working_set",ctypes.c_size_t),("active_processes",wintypes.DWORD),
                    ("affinity",ctypes.c_size_t),("priority_class",wintypes.DWORD),
                    ("scheduling_class",wintypes.DWORD)]

    class ExtendedLimit(ctypes.Structure):
        _fields_ = [("basic",BasicLimit),("io_counters",ctypes.c_uint64*6),
                    ("process_memory",ctypes.c_size_t),("job_memory",ctypes.c_size_t),
                    ("peak_process_memory",ctypes.c_size_t),("peak_job_memory",ctypes.c_size_t)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p,wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD]
    kernel.OpenProcess.argtypes = [wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE,wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE,wintypes.DWORD]
    kernel.QueryInformationJobObject.argtypes = [
        wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
    class ProcessList(ctypes.Structure):
        # JOBOBJECT_BASIC_PROCESS_ID_LIST. A single Ollama job has only a
        # server and its workers. Bound even a malformed or oversized list.
        _fields_ = [("assigned",wintypes.DWORD),("count",wintypes.DWORD),("ids",ctypes.c_size_t*64)]
    limits=ExtendedLimit()
    limits.basic.flags=0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    job=kernel.CreateJobObjectW(None,None)
    if not job:
        return None
    handle=None
    assigned=False
    try:
        if not kernel.SetInformationJobObject(job,9,ctypes.byref(limits),ctypes.sizeof(limits)):
            return None
        handle=kernel.OpenProcess(0x0101,False,process.pid)  # TERMINATE | SET_QUOTA
        if not handle or not kernel.AssignProcessToJobObject(job,handle):
            return None
        assigned=True

        def close_tree():
            # The job's active count can reach zero before a runner has
            # released its DLLs. Take wait-only handles before kill-on-close.
            # Never target a process for termination by PID.
            import time
            nonlocal job
            if not job:
                return
            pending=[]
            try:
                try:
                    members=ProcessList()
                    if kernel.QueryInformationJobObject(job,3,ctypes.byref(members),ctypes.sizeof(members),None):
                        for pid in members.ids[:members.count]:
                            child=kernel.OpenProcess(0x100000,False,pid)  # SYNCHRONIZE
                            if child:
                                pending.append(child)
                finally:
                    kernel.CloseHandle(job)
                    job=None
                deadline=time.monotonic()+2
                for child in pending:
                    remaining=max(0, int(1000*(deadline-time.monotonic())))
                    kernel.WaitForSingleObject(child,remaining)
            finally:
                for child in pending:
                    kernel.CloseHandle(child)
        return close_tree
    finally:
        if handle:
            kernel.CloseHandle(handle)
        if not assigned:
            kernel.CloseHandle(job)
