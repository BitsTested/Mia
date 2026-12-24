"""Research-only native Windows measurement. Never changes the deployment settings."""
import ctypes
from ctypes import wintypes
from contextlib import contextmanager
import subprocess
from unittest.mock import patch


def sample_windows(proc):
    class Counters(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                    ("peak", ctypes.c_size_t), ("working", ctypes.c_size_t),
                    ("other", ctypes.c_size_t * 6)]
    read = ctypes.WinDLL("psapi").GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    read.restype = wintypes.BOOL
    mem = Counters()
    mem.size = ctypes.sizeof(mem)
    if proc.poll() is not None or not read(int(proc._handle), ctypes.byref(mem), mem.size):
        raise RuntimeError("No worker memory sample")
    return dict(VmHWM=mem.peak/1024,VmRSS=mem.working/1024)


def experiment(args, mode):
    change={"U":{"-ub":("512","128")},
            "K":{"-ctk":("f16","q8_0"),"-ctv":("f16","q8_0")}}[mode]
    updated=list(args)
    for flag,(before,after) in change.items():
        if updated.count(flag)!=1 or updated[updated.index(flag)+1]!=before:
            raise ValueError("Unexpected runner flags")
        updated[updated.index(flag)+1]=after
    return updated


@contextmanager
def launch_mode(mode):
    original=subprocess.Popen
    def start(args,**kwargs):
        return original(experiment(args,mode),**kwargs)
    with patch.object(subprocess,"Popen",start):
        yield
