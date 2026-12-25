"""The report only accepts fixed events with finite numeric observations."""
import ctypes as c
from ctypes import wintypes
import json
import math
import re
import time

EVENTS = frozenset("panel hardware engine turn frame english spanish heard playback result".split())
FIELDS = frozenset("""
battery_percent external_power ram_bytes available_ram_bytes available_commit_bytes
ally_z2a logical_threads vulkan_devices integrated_amd_devices minimum_gpu_headroom
gpu_admitted gpu_requested gpu_layers_observed gpu_compute_percent gpu_backend_loaded
cpu_backend_loaded runner_cpu_s rss_bytes peak_bytes seconds first_internal_s decode_tokens
input_tokens cached_tokens decode_s decode_tps starts requests owned success stopped
engine_ready memory_denied index frames max_frame_ms p95_frame_ms late_frames
max_poll_ms p95_poll_ms approved_sprites load_s synthetic exact selected_language_match
capture_s recognition_s synthesis_s from_play_request_s from_wave_ready_s
after_resume offline_policy first_launch action stopped_s threads context
""".split())


class Report:
    def __init__(self, commit, hosted):
        if not re.fullmatch("[0-9a-f]{40}", commit) or type(hosted) is not bool:
            raise ValueError("Invalid run metadata")
        self.data = {"source": commit, "version": "0.9.6", "hosted": hosted, "samples": []}

    def add(self, event, **values):
        if not (event in EVENTS and values.keys() <= FIELDS and all(
                v is None or type(v) in (int, bool) or type(v) is float and math.isfinite(v)
                for v in values.values())):
            raise ValueError("Non-diagnostic data refused")
        self.data["samples"].append(dict(event=event, **values))

    def save(self, directory):
        from launch import local
        local(directory).mkdir(exist_ok=True)
        path = directory / ("measurements-" + str(time.time_ns()) + ".json")
        with path.open("x", encoding="utf8") as out:
            json.dump(self.data, out, indent=2, allow_nan=False)
        return path


def memory():
    from mia_awareness import device_status
    raw = device_status(include_commit=True)
    return {key: raw.get(key) for key in ("battery_percent", "external_power", "ram_bytes",
                                         "available_ram_bytes", "available_commit_bytes")}


def gpu_headroom(reading):
    """Only the smallest existing trial's RAM, commit and power prerequisites."""
    from mia_acceleration import BoundedLayerTrial, GIB
    ac = reading["external_power"]
    free, commit = reading["available_ram_bytes"], reading["available_commit_bytes"]
    charge, total = reading["battery_percent"], reading["ram_bytes"]
    if (type(ac) is not bool or any(type(x) is not int for x in (free, commit, total))
            or not 0 < free <= total or commit < 0 or not ac and type(charge) is not int):
        return None
    return ((ac or 35 <= charge <= 100) and commit >= (6 if ac else 7) * GIB
            and free >= BoundedLayerTrial._cap(2) + (10 if ac else 14) * GIB // 4)


def process_sample(child):
    """Read counters and mapped backends only for the authenticated child."""
    class Memory(c.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                    ("peak", c.c_size_t), ("working", c.c_size_t), ("other", c.c_size_t * 6)]
    handle = wintypes.HANDLE(int(child._handle))
    api = c.WinDLL("kernel32", winmode=0x800)
    mem = Memory(size=c.sizeof(Memory))
    measured = api.K32GetProcessMemoryInfo(handle, c.byref(mem), mem.size)
    times = (c.c_uint64 * 4)()
    timed = api.GetProcessTimes(handle, *(c.byref(times, 8*i) for i in range(4)))
    modules = (c.c_void_p * 512)()
    size = wintypes.DWORD()
    cpu = gpu = None
    if (api.K32EnumProcessModules(handle, modules, c.sizeof(modules), c.byref(size))
            and 0 < size.value <= c.sizeof(modules)):
        names = set()
        for item in modules[:size.value // c.sizeof(c.c_void_p)]:
            name = c.create_unicode_buffer(1024)
            if not api.K32GetModuleBaseNameW(handle, c.c_void_p(item), name, len(name)):
                break
            names.add(name.value.lower())
        else:
            cpu = any(n.startswith("ggml-cpu") for n in names)
            gpu = any(n.startswith(("ggml-vulkan", "ggml-cuda", "ggml-hip")) for n in names)
    return dict(cpu_backend_loaded=cpu, gpu_backend_loaded=gpu, gpu_layers_observed=None,
                gpu_compute_percent=None, runner_cpu_s=(times[2]+times[3])/1e7 if timed else None,
                rss_bytes=mem.working if measured else None, peak_bytes=mem.peak if measured else None)
