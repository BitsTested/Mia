"""Offline, read-only inventory and explicit research profiles. No automatic trial."""
import argparse
import ctypes as ct
import json
import os
from pathlib import Path
import re
import struct
import sys
from time import monotonic, perf_counter_ns

from mia_acceleration import (
    BoundedLayerTrial, GIB, ally_managed_host, memory_headroom,
    placement_observation, verified_vulkan_generation,
)
from mia_awareness import device_status, host_identity, storage_status
from mia_runtime import installed_ram_bytes

PROFILES = ("battery", "balanced", "plugged", "reduced", "diagnostic")
_CEILINGS = dict(zip(PROFILES, (4, 16, 37, 0, 0)))


def _natural(value):
    return value if type(value) is int and value >= 0 else None


def _cores(blob):
    """Windows SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX records, RelationProcessorCore."""
    offset = count = 0
    while offset + 8 <= len(blob):
        relation, size = struct.unpack_from("<II", blob, offset)
        if relation != 0 or size < 32 or offset + size > len(blob):
            return None
        count += 1
        offset += size
    return count if count and offset == len(blob) else None


def _windows_cores():
    query = ct.windll.kernel32.GetLogicalProcessorInformationEx
    length = ct.c_uint32()
    query(0, None, ct.byref(length))
    if 0 < length.value <= 1024**2:
        buffer = ct.create_string_buffer(length.value)
        if query(0, buffer, ct.byref(length)):
            return _cores(buffer.raw[:length.value])


def _scheme():
    from uuid import UUID
    # Custom GUIDs and user-assigned names stay private.
    ptr = ct.c_void_p()
    if ct.windll.powrprof.PowerGetActiveScheme(None, ct.byref(ptr)) == 0 and ptr.value:
        try:
            guid = str(UUID(bytes_le=ct.string_at(ptr, 16)))
            return {"381b4222-f694-41f0-9685-ff5bb260df2e": "balanced",
                    "a1841308-3541-4fab-bc81-f71556f20b4a": "power saver",
                    "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "high performance"}.get(guid, "custom")
        finally:
            ct.windll.kernel32.LocalFree(ptr)


def _drivers(device_class):
    """Driver packages are hints. They may persist after the device is disconnected."""
    import winreg
    rows = []
    base = "SYSTEM\\CurrentControlSet\\Control\\Class\\" + device_class
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as key:
        for index in range(min(64, winreg.QueryInfoKey(key)[0])):
            try:
                subkey = winreg.EnumKey(key, index)
                if not re.fullmatch("[0-9]{4}", subkey):
                    continue
                with winreg.OpenKey(key, subkey) as driver:
                    name = winreg.QueryValueEx(driver, "DriverDesc")[0]
                    version = winreg.QueryValueEx(driver, "DriverVersion")[0]
                if (isinstance(name, str) and re.fullmatch(r"[\w .(),+/-]{1,120}", name)
                        and isinstance(version, str) and re.fullmatch(r"[0-9.]{1,40}", version)):
                    rows.append({"name": name, "version": version})
            except OSError:
                continue
    return rows or None


def _dxgi():
    """DXGI 1.0 capacity descriptors only. Never use these for dispatch budgets."""
    from uuid import UUID
    ptr = ct.c_void_p
    byref = ct.byref

    class Desc(ct.Structure):
        _fields_ = [("description", ct.c_wchar * 128), ("pci", ct.c_uint32 * 4),
                    ("video", ct.c_size_t), ("system", ct.c_size_t),
                    ("shared", ct.c_size_t), ("luid", ct.c_uint32 * 2)]

    def method(obj, slot, *args):
        table = ct.cast(obj, ct.POINTER(ct.POINTER(ptr))).contents
        return ct.WINFUNCTYPE(ct.c_long, ptr, *args)(table[slot])

    factory = ptr()
    iid = UUID("7b7166ec-21c7-44ae-b21a-c9ae321ae369").bytes_le  # IDXGIFactory
    create = ct.WinDLL("dxgi.dll", winmode=0x800).CreateDXGIFactory  # System32
    if create(iid, byref(factory)) != 0 or not factory.value:
        return None
    rows = []
    try:
        enum = method(factory, 7, ct.c_uint32, ct.POINTER(ptr))  # EnumAdapters
        for index in range(16):
            adapter = ptr()
            if enum(factory, index, byref(adapter)) != 0 or not adapter.value:
                break
            try:
                desc = Desc()
                if method(adapter, 8, ct.POINTER(Desc))(adapter, byref(desc)) == 0:  # GetDesc
                    name = desc.description.strip()
                    if re.fullmatch(r"[\w .(),+/-]{1,127}", name):
                        rows.append(dict(name=name, dedicated_video_bytes=desc.video,
                                         dedicated_system_bytes=desc.system,
                                         shared_system_limit_bytes=desc.shared))
            finally:
                method(adapter, 2)(adapter)  # Release
    finally:
        method(factory, 2)(factory)
    return rows or None


def _power_limits():
    # PROCESSOR_POWER_INFORMATION reports limits, not *why* they are in force.
    count = os.cpu_count()
    if not count or count > 64:
        return None
    data = ((ct.c_uint32 * 6) * count)()
    if ct.windll.powrprof.CallNtPowerInformation(11, None, 0, ct.byref(data), ct.sizeof(data)) == 0:
        if all(maximum and limit for _, maximum, _, limit, _, _ in data):
            return {"max_mhz": max(row[1] for row in data), "min_limit_mhz": min(row[3] for row in data),
                    "current_max_mhz": max(row[2] for row in data)}


def _windows():
    path = ct.create_unicode_buffer(1024)
    length = ct.windll.kernel32.GetSystemDirectoryW(path, len(path))
    out = dict(windows_build=sys.getwindowsversion().build)
    if 0 < length < len(path):
        out["vulkan_loader_present"] = (Path(path.value) / "vulkan-1.dll").is_file()
    probes = {
        "physical_cores": _windows_cores, "power_scheme": _scheme, "cpu_limits": _power_limits,
        "graphics_capacity": _dxgi,
        "display_drivers": lambda: _drivers("{4d36e968-e325-11ce-bfc1-08002be10318}"),
        "compute_accelerator_drivers": lambda: _drivers("{f01a9d53-3ff6-48d2-9f97-c8a7004be10c}"),
    }
    for key, probe in probes.items():
        try:
            out[key] = probe()
        except (AttributeError, OSError, ValueError, ct.ArgumentError):
            pass
    return out


def _read(path, limit=128):
    try:
        with Path(path).open(encoding="utf8", errors="replace") as f:
            return f.read(limit).strip()
    except OSError:
        return ""


def _linux():
    out = {}
    cores = set()
    for block in _read("/proc/cpuinfo", 2**20).split("\n\n"):
        rows = {k.strip(): v.strip() for k, sep, v in (s.partition(":") for s in block.splitlines()) if sep}
        if "physical id" in rows and "core id" in rows:
            cores.add((rows["physical id"], rows["core id"]))
    if len(cores) and len(cores) <= (os.cpu_count() or 0):
        out["physical_cores"] = len(cores)
    try:
        out["affinity_cpus"] = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        pass
    for key in ("max", "current"):
        value = _read("/sys/fs/cgroup/memory." + key)
        if value.isdecimal():
            out["cgroup_memory_" + key + "_bytes"] = int(value)
    cpu = _read("/sys/fs/cgroup/cpu.max").split()
    if len(cpu) == 2 and all(n.isdecimal() for n in cpu) and int(cpu[1]) > 0:
        out["cgroup_cpu_quota"] = int(cpu[0]) / int(cpu[1])
    return out


def _runtime(runtime):
    """Project only typed counters from caller-supplied owned local engine evidence."""
    out = dict(backend=None, gpu_active=None, gpu_utilization_percent=None,
               gpu_bytes=None, model_bytes=None, offloaded_layers=None, total_layers=None,
               radeon_vulkan_discovered=None, adapter_free_bytes=None)
    if not isinstance(runtime, dict) or runtime.get("runtime_verified_owned") is not True:
        return out
    discovered = runtime.get("radeon_vulkan_discovered")
    if type(discovered) is bool:
        out["radeon_vulkan_discovered"] = discovered
    stamp = runtime.get("adapter_sample_monotonic")
    if (type(stamp) in (int, float) and 0 <= monotonic() - stamp <= 1
            and runtime.get("adapter_budget_verified") is True):
        out["adapter_free_bytes"] = _natural(runtime.get("adapter_free_bytes"))
    allocation = runtime.get("allocation")
    if (not isinstance(allocation, dict) or _natural(runtime.get("resident_models_count")) != 1
            or _natural(runtime.get("runner_generation")) in (0, None)):
        return out
    placement = placement_observation({}, runtime)
    if placement != "unverified":
        out.update(model_bytes=allocation["model_bytes"], gpu_bytes=allocation["gpu_bytes"])
    if (verified_vulkan_generation(runtime) and discovered is True
            and runtime.get("integrated_radeon_vulkan") is True
            and runtime.get("requested_vulkan") is True
            and type(runtime.get("devices_before_filtering")) is int
            and runtime["devices_before_filtering"] == 1 and not runtime.get("ambiguous_vulkan_devices")
            and type(runtime.get("total_layers")) is int and runtime.get("total_layers") == 37
            and allocation.get("placement") in ("gpu", "hybrid")):
        out.update(backend="vulkan", offloaded_layers=runtime["offloaded_layers"], total_layers=37)
    elif (placement == "cpu_allocation" and allocation.get("placement") == "cpu" and runtime.get("backend") == "cpu"
          and _natural(runtime.get("offloaded_layers")) == 0 and runtime.get("total_layers") == 37):
        out.update(backend="cpu", gpu_active=False, offloaded_layers=0, total_layers=37)
    # Neither discovery nor even positive placement proves GPU compute.
    return out


def attributed_compute(report, evidence):
    """Accept only fresh process/adapter/turn-matched compute, never generic GPU load."""
    from qa.architecture.layer_trial import matched_compute
    if not isinstance(evidence,dict) or _runtime(report)["backend"] != "vulkan":
        return False
    for key in ("runner_pid", "engine_epoch", "runner_generation"):
        if type(report.get(key)) is not int or report[key] <= 0:
            return False
    if not all(type(report.get(k)) is str and report[k] for k in ("adapter","turn_id")):
        return False
    import math
    start, end = report.get("started"), report.get("ended")
    if (not all(type(x) in (int,float) and math.isfinite(x) for x in (start,end)) or
            not 0 < start < end or not 0 <= monotonic()-end <= 1):
        return False
    if any(type(evidence.get(k)) is not int for k in ("generation","engine_epoch","runner_pid")):
        return False
    return matched_compute(dict(report, generation=report["runner_generation"], activity=evidence)) is True


def snapshot(*, detailed=False, runtime=None):
    host = host_identity()
    state = device_status(include_commit=True)
    out = {key: host.get(key) for key in ("device", "processor", "source", "operating_system",
                                         "os_release", "architecture", "logical_cpus", "graphics")}
    out.update({key: state.get(key) for key in ("available_ram_bytes", "available_commit_bytes",
                                                "external_power", "battery_percent", "charging")})
    out.update(schema=1, physical_cores=None, installed_ram_bytes=installed_ram_bytes(),
               os_visible_ram_bytes=state.get("ram_bytes"), storage=storage_status(),
               power_scheme=None, tdp_watts=None, thermal_limit_c=None, thermal_throttling=None,
               display_drivers=None, compute_accelerator_drivers=None, npu_capabilities=None,
               graphics_capacity=None, vulkan_loader_present=None, **_runtime(runtime))
    if detailed:
        if sys.platform == "win32":
            out.update(_windows())
        elif sys.platform.startswith("linux"):
            out.update(_linux())
        # Measure opening and reading application code; never test a user-selected file.
        try:
            start = perf_counter_ns()
            with Path(__file__).open("rb") as f:
                size = len(f.read(65536))
            out["app_read_probe"] = dict(bytes=size, elapsed_ns=perf_counter_ns()-start,
                                         cache_state="uncontrolled")
        except OSError:
            out["app_read_probe"] = None
    return out


def plan(profile, report):
    """Changeable between turns. Never pass gpu_ceiling as num_gpu."""
    if profile not in PROFILES:
        raise ValueError("Unsupported research profile")
    power = report.get("external_power")
    level = report.get("battery_percent")
    headroom = memory_headroom(report)
    physical, available = report.get("os_visible_ram_bytes"), report.get("available_ram_bytes")
    if (type(physical) is not int or type(available) is not int or not 0 <= available <= physical
            or _natural(report.get("available_commit_bytes")) is None):
        headroom = None
    effective = profile
    if headroom is None or headroom < 3*GIB or (power is not True and (
            power is not False or type(level) is not int or not 35 <= level <= 100)):
        effective = "reduced"
    elif power is False and profile in ("balanced", "plugged"):
        effective = "battery"
    roomy = headroom is not None and headroom >= 6*GIB and power is True
    lease = "1m" if effective == "reduced" else "20m" if effective == "plugged" and roomy else "5m"
    slots = _natural(report.get("engine_cpu_slots")) or _natural(report.get("logical_cpus")) or 4
    return dict(requested_profile=profile, effective_profile=effective, headroom_bytes=headroom,
                num_thread=4 if slots >= 4 else min(2, slots), context_budget=2048,
                workspace_bytes={"battery": 512, "plugged": 896, "reduced": 384}.get(effective, 768),
                gpu_ceiling=_CEILINGS[effective] if ally_managed_host(report) else 0,
                keep_alive=lease, allow_overlap=False, allow_background=False,
                diagnostic=profile == "diagnostic")


class _ProfileTrial(BoundedLayerTrial):
    """Use with the adapter's serialized before_payload/after path only."""

    def __init__(self, profile, host, observe, notify, clock):
        if profile not in PROFILES or not ally_managed_host(host):
            raise ValueError("A supported profile and verified base Ally host are required")
        self._requested = profile
        # Never overlay live counters with stale snapshot values from construction.
        identity = {key: host[key] for key in ("device", "operating_system", "logical_cpus")}

        def sample():
            report, inventory = observe()
            if isinstance(report, dict):
                self._plan = plan(self._requested, report | identity)
                self.ceiling = self._plan["gpu_ceiling"]
                self._cpu_shape = None
                # Dropping to reduced mode after a successful load should not
                # resize a fitting CPU runner solely to change the batch.
                if _runtime(report)["backend"] == "cpu" and report.get("runner_batch") in (128, 512):
                    self._cpu_shape = (report["allocation"].get("context_length"),
                                       report.get("runner_threads"), report["runner_batch"])
            return report, inventory

        super().__init__(identity, sample, notify, clock=clock, ceiling=_CEILINGS[profile])

    def select(self, profile):
        """Operator action between turns under the engine gate. Never clear quarantine."""
        if profile not in PROFILES:
            raise ValueError("Unsupported research profile")
        if self._pending is not None:
            raise RuntimeError("Trial in progress")
        self._requested = profile

    def _guard(self, report, *, reuse):
        previous = self._pending or self._resident
        if reuse and previous and previous[2] > self.ceiling:
            return "profile_reduced"
        return super()._guard(report, reuse=reuse)

    def before_payload(self, options, payload):
        effective = super().before_payload(options, payload)
        if (effective["num_gpu"] == 0 and self._cpu_shape and
                self._cpu_shape[:2] == (effective["num_ctx"], effective["num_thread"])):
            effective["num_batch"] = self._cpu_shape[2]
        self.last.update(profile=self._plan["effective_profile"], gpu_ceiling=self.ceiling,
                         effective_options=dict(effective))
        return effective


def make_policy(profile, host, observe, notify=lambda report: None, *, clock=monotonic):
    """One controlled trial. Reselect only at a new verified cold trial, never retry."""
    return _ProfileTrial(profile, host, observe, notify, clock)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default="balanced")
    parser.add_argument("--detailed", action="store_true")
    args = parser.parse_args()
    report = snapshot(detailed=args.detailed)
    print(json.dumps(dict(observed=report, advisory=plan(args.profile, report)),
                     sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
