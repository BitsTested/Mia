"""Passive Windows probe for one independently verified, harness-owned native child.

Poll from the authorized harness during a turn. No launcher, background loop,
PID lookup, global engine enumeration, profile access, or external I/O.
"""
from contextlib import contextmanager
import ctypes as c
from ctypes import wintypes as w
import math
import os
import re
from subprocess import Popen
import sys
from time import monotonic, time

from mia_awareness import device_status


def layers(stderr):
    """Use only one bounded load epoch of the owned b13171 server's stderr."""
    if type(stderr) is not bytes or len(stderr) > 2**20:
        return None
    lines = [line.strip() for line in stderr.splitlines() if b"offloaded" in line and b"layers" in line]
    if len(lines) != 1:
        return None
    match = re.fullmatch(rb"load_tensors: offloaded ([0-9]{1,2})/37 layers to GPU", lines[0])
    if match and int(match[1]) <= 37:
        return dict(offloaded_layers=int(match[1]), total_layers=37)
    return None


def _fn(library, name, result, *args):
    f = getattr(library, name)
    f.argtypes, f.restype = args, result
    return f


def child_identity(child):
    """The controller must also verify its signed-off binary inventory and ownership."""
    if sys.platform != "win32" or not isinstance(child, Popen) or child.poll() is not None:
        raise ValueError("A running Windows Popen child is required")
    kernel = c.WinDLL("kernel32")
    handle = int(child._handle)
    pid = _fn(kernel, "GetProcessId", w.DWORD, w.HANDLE)(handle)
    ticks = [c.c_ulonglong() for _ in range(4)]
    times = _fn(kernel, "GetProcessTimes", w.BOOL, w.HANDLE, *([c.POINTER(c.c_ulonglong)]*4))
    image = _fn(kernel, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD,
                w.LPWSTR, c.POINTER(w.DWORD))
    name = c.create_unicode_buffer(32768)
    size = w.DWORD(len(name))
    if (not pid or pid != child.pid or not times(handle, *(c.byref(t) for t in ticks))
            or not ticks[0].value or not image(handle, 0, name, c.byref(size)) or child.poll() is not None):
        raise OSError("Cannot bind live child identity")
    return pid, ticks[0].value, os.path.normcase(name.value)


def memory():
    if sys.platform != "win32":
        raise OSError("Windows counters unavailable")
    status = device_status(include_commit=True)
    values = {k:status.get(k) for k in ("available_ram_bytes", "available_commit_bytes")}
    if any(type(v) is not int or v < 0 for v in values.values()):
        raise OSError("Missing Windows memory counters")
    return dict(**values, sample_s=monotonic(), external_power=status.get("external_power"),
                battery_percent=status.get("battery_percent"), os_visible_ram_bytes=status.get("ram_bytes"))


def _prefix(pid, luid):
    if (type(pid) is not int or not 0 < pid < 2**32 or not isinstance(luid,str)
            or not re.fullmatch(r"0x[0-9a-f]{8}_0x[0-9a-f]{8}",luid)
            or luid == "0x00000000_0x00000000"):
        raise ValueError("Missing PID or adapter LUID")
    return fr"\GPU Engine(pid_{pid}_luid_{luid}_phys_0_eng_"


_SUFFIX = r")\Utilization Percentage"


def _paths(pid, luid, paths):
    pattern = re.escape(_prefix(pid,luid)) + r"[0-9]{1,4}_engtype_Compute(?:_[0-9]{1,4})?" + re.escape(_SUFFIX)
    if (not 1 <= len(paths) <= 64 or len(set(p.lower() for p in paths))!=len(paths)
            or any(not re.fullmatch(pattern,p,re.I|re.ASCII) for p in paths)):
        raise OSError("Unavailable or ambiguous compute counters")
    return paths


class _Double(c.Structure):
    _fields_ = [("status",w.DWORD), ("value",c.c_double)]


def _checked(status):
    if status:
        raise OSError("PDH counter unavailable")


@contextmanager
def _counters(pid, luid):
    """Private helper. Never widen an unavailable path to all processes."""
    pdh = c.WinDLL("pdh")
    handle, pointer = w.HANDLE, c.POINTER(w.HANDLE)
    expand = _fn(pdh,"PdhExpandWildCardPathW",w.LONG,w.LPCWSTR,w.LPCWSTR,w.LPWSTR,c.POINTER(w.DWORD),w.DWORD)
    query = _fn(pdh,"PdhOpenQueryW",w.LONG,w.LPCWSTR,c.c_size_t,pointer)
    add = _fn(pdh,"PdhAddCounterW",w.LONG,handle,w.LPCWSTR,c.c_size_t,pointer)
    collect = _fn(pdh,"PdhCollectQueryDataWithTime",w.LONG,handle,c.POINTER(c.c_longlong))
    read = _fn(pdh,"PdhGetFormattedCounterValue",w.LONG,handle,w.DWORD,c.POINTER(w.DWORD),c.POINTER(_Double))
    close = _fn(pdh,"PdhCloseQuery",w.LONG,handle)
    buf = c.create_unicode_buffer(16384)
    size = w.DWORD(len(buf))
    pattern = _prefix(pid,luid)+"*_engtype_Compute*"+_SUFFIX
    _checked(expand(None,pattern,buf,c.byref(size),0))
    paths = _paths(pid,luid,buf[:size.value].rstrip("\0").split("\0"))
    q = handle()
    _checked(query(None,0,c.byref(q)))
    try:
        counters = []
        for path in paths:
            h = handle()
            _checked(add(q,path,0,c.byref(h)))
            counters.append(h)

        def sample(warmup):
            wall = c.c_longlong()
            _checked(collect(q,c.byref(wall)))
            if abs(wall.value/1e7-11644473600-time()) > 1:
                raise OSError("Stale PDH sample")
            values=[]
            if not warmup:
                for h in counters:
                    v = _Double()
                    _checked(read(h,0x200 | 0x8000,None,c.byref(v)))  # DOUBLE | NOCAP100
                    if v.status not in (0,1) or not 0<=v.value<=100:
                        raise OSError("Invalid utilization counter")
                    values.append(v.value)
            return wall.value,max(values,default=None)

        yield sample
    finally:
        _checked(close(q))


def _recent(stamp, now):
    return type(stamp) in (float,int) and 0 < stamp <= now and now-stamp <= 1


class Observer:
    """Single-threaded, monotonic turn markers and bounded, caller-driven sampling."""

    def __init__(self, child, expected, *, adapter, engine_epoch, generation):
        pid, created, image = expected
        _prefix(pid,adapter)
        if (any(type(x) is not int or x<=0 for x in (created,engine_epoch,generation))
                or os.path.basename(image)!="llama-server.exe" or expected!=child_identity(child)):
            raise ValueError("Unexpected native process")
        self.child, self.expected = child, expected
        self.binding = dict(runner_pid=pid,adapter=adapter,engine_epoch=engine_epoch,generation=generation)
        self.last_turn, self.last_end, self.busy = 0, 0, False

    def _check(self):
        if child_identity(self.child)!=self.expected:
            raise RuntimeError("Runner changed")

    @contextmanager
    def turn(self, turn_id, started):
        if (self.busy or type(turn_id) is not int or turn_id<=self.last_turn
                or not _recent(started,monotonic()) or started<=self.last_end):
            raise ValueError("Overlapping, stale or repeated turn")
        self.busy = True
        self.last_turn = turn_id
        self._check()
        readings = []
        with _counters(self.expected[0], self.binding["adapter"]) as read:
            active, failed = True, False
            def poll():
                nonlocal failed
                if not active or failed or self.last_turn!=turn_id or len(readings)>=512:
                    raise RuntimeError("Closed turn or observation limit")
                failed = True
                self._check()
                wall,percent = read(not readings)
                snap = memory()
                if readings:
                    prev = readings[-1]
                    if (wall<=prev[0] or not prev[2]["sample_s"] < snap["sample_s"] <= prev[2]["sample_s"]+1
                            or percent is None or not math.isfinite(percent) or not 0<=percent<=100):
                        raise ValueError("Invalid sampling window")
                readings.append((wall,percent,snap))
                self._check()
                failed = False
            out = {}
            poll()
            try:
                yield poll,out
            finally:
                active = False
        self._check()
        end = out.pop("ended",None)
        if (failed or len(readings)<2 or not _recent(end,monotonic()) or not _recent(readings[-1][2]["sample_s"],end)
                or not started<readings[0][2]["sample_s"]<readings[-1][2]["sample_s"]<end
                or len({r[2]["external_power"] for r in readings})!=1):
            raise ValueError("Incomplete or stale sampling window")
        _,pct,point = max(readings[1:],key=lambda r:r[1])
        sample = dict(self.binding, turn_id=turn_id, engine="compute", percent=pct, time=point["sample_s"])
        snapshot = readings[-1][2].copy()
        for key in ("available_ram_bytes","available_commit_bytes"):
            snapshot[key]=min(row[2][key] for row in readings)
        out.update(**snapshot, activity=sample, started=started, ended=end, counter_windows=len(readings)-1)
        self.last_end, self.busy = end, False
