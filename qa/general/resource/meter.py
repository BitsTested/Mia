"""Read-only cgroup v2 instrumentation for one disposable, unprivileged service."""
from pathlib import Path
import os
from threading import Event, Thread
from time import monotonic

GIB = 1 << 30
ROOT = Path("/sys/fs/cgroup")


def fields(path):
    return {k: int(v) for k, v in (s.split()[:2] for s in path.read_text().splitlines()) if v.isdecimal()}


def headroom(group):
    # Count every finite ancestor, not just the local service's allocation.
    limits = []
    while group != ROOT:
        limit = (group / "memory.max").read_text().strip()
        if limit != "max":
            limits.append(int(limit) - int((group / "memory.current").read_text()))
        group = group.parent
    host = fields(Path("/proc/meminfo"))["MemAvailable:"] * 1024
    return dict(host_free=host, group_free=min(limits))


def require(readings, gib):
    if min(readings["host_free"], readings["group_free"]) < gib * GIB:
        raise MemoryError(f"Insufficient headroom for a {gib} GiB reserve: {readings}")


def group_path():
    relative = next(row[3:] for row in Path("/proc/self/cgroup").read_text().splitlines()
                    if row.startswith("0::/"))
    group = (ROOT / relative.lstrip("/")).resolve()
    if group == ROOT or ROOT not in group.parents or not group.name.endswith(".service"):
        raise RuntimeError("A dedicated cgroup v2 service is required")
    return group


class Meter:
    def __init__(self):
        self.group = g = group_path()
        self.start = monotonic()
        self.samples = []
        self.stopping = Event()
        self.error = None
        quota, period = map(int, (g / "cpu.max").read_text().split())
        self.cpus = sorted(os.sched_getaffinity(0))
        if (not 0 < quota <= 4 * period or not 0 < len(self.cpus) <= 4 or os.getuid() == 0
                or int((g / "memory.max").read_text()) != 8 * GIB
                or int((g / "memory.swap.max").read_text()) != 0):
            raise RuntimeError("Missing CPU, swap, identity or memory limit")
        self.limits = dict(cpus=self.cpus, cpu_max=[quota, period], memory_max=8 * GIB, swap_max=0,
                           host_ram_bytes=fields(Path("/proc/meminfo"))["MemTotal:"] * 1024)
        self.poller = Thread(target=self.poll, daemon=True)

    def read(self):
        if self.error:
            raise self.error
        g = self.group
        cpu = fields(g / "cpu.stat")
        return dict(t=round(monotonic() - self.start, 6), cpu_us=cpu["usage_usec"],
                    throttled_us=cpu["throttled_usec"], current=int((g / "memory.current").read_text()),
                    peak=int((g / "memory.peak").read_text()), **headroom(g))

    def gate(self, gib):
        sample = self.read()
        require(sample, gib)
        return sample

    def poll(self):
        try:
            while not self.stopping.is_set():
                sample = self.gate(0.8)
                # One sweep of live PSS. Shared mappings count proportionally.
                # File pages can be charged to a different cgroup than the reader.
                pss = 0
                count = 0
                for pid in (self.group / "cgroup.procs").read_text().split():
                    try:
                        pss += fields(Path("/proc", pid, "smaps_rollup"))["Pss:"] * 1024
                        count += 1
                    except (ProcessLookupError, FileNotFoundError, KeyError):
                        continue  # process exited between enumeration and sampling
                self.samples.append(dict(**sample, pss=pss, processes=count))
                self.stopping.wait(0.25)
        except Exception as error:
            self.error = error

    def finish(self):
        self.stopping.set()
        self.poller.join()
        events = fields(self.group / "memory.events")
        if any(events[k] for k in ("oom", "oom_kill", "max")):
            raise MemoryError(events)
        return dict(end=self.gate(0.8), events=events, samples=self.samples)
