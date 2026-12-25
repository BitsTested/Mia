"""Bounded device discovery. No logical device, queue, model or GPU allocation."""
import ctypes as c
import json
from pathlib import Path
import subprocess
import sys


def enumerate_hardware():
    class CreateInfo(c.Structure):
        _fields_ = [("type", c.c_uint32), ("next", c.c_void_p), ("flags", c.c_uint32),
                    ("app", c.c_void_p), ("layers", c.c_uint32), ("layer_names", c.c_void_p),
                    ("extensions", c.c_uint32), ("extension_names", c.c_void_p)]
    vk = c.WinDLL("vulkan-1.dll", winmode=0x800)  # System32
    instance = c.c_void_p()
    if vk.vkCreateInstance(c.byref(CreateInfo(type=1)), None, c.byref(instance)):
        return None
    try:
        count = c.c_uint32()
        devices = vk.vkEnumeratePhysicalDevices
        if devices(instance, c.byref(count), None) or count.value > 32:
            return None
        handles = (c.c_void_p * count.value)()
        if devices(instance, c.byref(count), handles):
            return None
        integrated = 0
        vk.vkGetPhysicalDeviceProperties.restype = None
        for handle in handles[:count.value]:
            # VkPhysicalDeviceProperties has a fixed ABI. Read only vendor ID and type.
            props = (c.c_uint32 * 1024)()
            vk.vkGetPhysicalDeviceProperties(c.c_void_p(handle), props)
            integrated += int(props[2] == 0x1002 and props[4] == 1)
        return [count.value, integrated]
    finally:
        vk.vkDestroyInstance.restype = None
        vk.vkDestroyInstance(instance, None)


def observe():
    try:
        data = subprocess.check_output([sys.executable, "-I", "-B", Path(__file__)],
                                       stderr=subprocess.DEVNULL, timeout=8)
        counts = json.loads(data)
        if (isinstance(counts, list) and len(counts) == 2 and all(type(n) is int for n in counts)
                and 0 <= counts[1] <= counts[0] <= 32):
            return counts
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
    return None, None


if __name__ == "__main__":
    print(json.dumps(enumerate_hardware()))
