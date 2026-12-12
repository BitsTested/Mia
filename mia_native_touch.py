"""Windows touch-only local HWND subclass for the K01 keyboard.
Native callback captures plain data only. All Tk operations occur in an
ordinary scheduled Tk callback, never within a native window procedure.
No global hook or network. Mouse/controller fallback retained.
"""
import ctypes as C
import sys
import time
from collections import deque
from types import SimpleNamespace

# Retain callbacks if a still-live HWND refuses subclass removal.
_RETIRED=[]

class NativeTouch:
    def __init__(self,keyboard):
        from ctypes import wintypes as W
        self.keyboard=keyboard
        self.active=None
        self.dispatching=False
        self.closed=False
        self.windows=[]
        self.queue=deque()
        # Opt-in bounded timing telemetry; no text, coordinates or Tk calls in WndProc.
        self.timing=None
        self.timer=None
        self.suppress_until=0.
        self.stats={"down":0,"update":0,"up":0,"cancel":0,"errors":0,
                    "promoted_mouse_suppressed":0,"delivered":0,"overflow":0}
        self.user=C.WinDLL("user32",use_last_error=True)
        self.com=C.WinDLL("comctl32",use_last_error=True)
        self.user.GetAncestor.argtypes=[W.HWND,W.UINT];self.user.GetAncestor.restype=W.HWND
        self.user.GetWindowRect.argtypes=[W.HWND,C.POINTER(W.RECT)];self.user.GetWindowRect.restype=W.BOOL
        self.RECT=W.RECT
        class Info(C.Structure):
            _fields_=[("pointerType",W.UINT),("pointerId",W.UINT),("frameId",W.UINT),("pointerFlags",W.UINT),
                ("sourceDevice",W.HANDLE),("hwndTarget",W.HWND),("ptPixelLocation",W.POINT),("ptHimetricLocation",W.POINT),
                ("ptPixelLocationRaw",W.POINT),("ptHimetricLocationRaw",W.POINT),("dwTime",W.DWORD),("historyCount",W.UINT),
                ("InputData",C.c_int32),("dwKeyStates",W.DWORD),("PerformanceCount",C.c_uint64),("ButtonChangeType",W.UINT)]
        self.Info=Info
        self.user.GetPointerInfo.argtypes=[W.UINT,C.POINTER(Info)];self.user.GetPointerInfo.restype=W.BOOL
        self.user.PhysicalToLogicalPointForPerMonitorDPI.argtypes=[W.HWND,C.POINTER(W.POINT)]
        self.user.PhysicalToLogicalPointForPerMonitorDPI.restype=W.BOOL
        self.user.GetMessageExtraInfo.restype=C.c_ssize_t
        signature=C.WINFUNCTYPE(C.c_ssize_t,W.HWND,W.UINT,C.c_size_t,C.c_ssize_t,C.c_size_t,C.c_size_t)
        self.callback=signature(self.dispatch)
        self.com.SetWindowSubclass.argtypes=[W.HWND,signature,C.c_size_t,C.c_size_t]
        self.com.SetWindowSubclass.restype=W.BOOL
        self.com.RemoveWindowSubclass.argtypes=[W.HWND,signature,C.c_size_t]
        self.com.RemoveWindowSubclass.restype=W.BOOL
        self.com.DefSubclassProc.argtypes=[W.HWND,W.UINT,C.c_size_t,C.c_ssize_t]
        self.com.DefSubclassProc.restype=C.c_ssize_t
        self.subclass_id=id(self)
        win=keyboard.window
        self.keys={int(w.winfo_id()) for w in keyboard.key_chars}
        def descendants(w):
            yield w
            for child in w.winfo_children():yield from descendants(child)
        hwnds={int(w.winfo_id()) for w in descendants(win)}
        hwnds.add(int(self.user.GetAncestor(win.winfo_id(),2) or win.winfo_id()))
        for hwnd in hwnds:
            if self.com.SetWindowSubclass(hwnd,self.callback,self.subclass_id,0):
                self.windows.append(hwnd)
        if not self.windows:raise RuntimeError("No local keyboard HWND subclass installed")
        self.timer=keyboard.root.after(8,self.drain)

    def forward(self,hwnd,msg,wparam,lparam):
        return self.com.DefSubclassProc(hwnd,msg,wparam,lparam)

    def enqueue(self,kind,x=0,y=0):
        if len(self.queue)>=1024:
            self.stats["overflow"]+=1
            self.queue.clear()
            self.queue.append(("cancel",0,0,time.perf_counter_ns() if self.timing is not None else None))
            self.active=None
            return
        self.queue.append((kind,x,y,time.perf_counter_ns() if self.timing is not None else None))

    def cancel_native(self):
        self.active=None
        self.stats["cancel"]+=1
        self.enqueue("cancel")
        self.suppress_until=time.monotonic()+.2

    def in_key(self,x,y):
        # Only Win32 geometry inside WndProc; no Tk calls.
        for hwnd in self.keys:
            r=self.RECT()
            if self.user.GetWindowRect(hwnd,C.byref(r)) and r.left<=x<r.right and r.top<=y<r.bottom:
                return True
        return False

    def dispatch(self,hwnd,msg,wparam,lparam,subclass_id,ref):
        if msg==0x0082:
            self.com.RemoveWindowSubclass(hwnd,self.callback,self.subclass_id)
            if hwnd in self.windows:self.windows.remove(hwnd)
            if not self.windows and self in _RETIRED:_RETIRED.remove(self)
            return self.forward(hwnd,msg,wparam,lparam)
        if self.closed:return self.forward(hwnd,msg,wparam,lparam)
        try:
            # Suppress only touch-promoted mouse input for a native-owned contact.
            if msg in (0x0200,0x0201,0x0202,0x0203):
                extra=self.user.GetMessageExtraInfo()&0xffffffff
                if extra&0xffffff00==0xff515700 and extra&0x80 and (self.active is not None or time.monotonic()<self.suppress_until):
                    self.stats["promoted_mouse_suppressed"]+=1
                    return 0
            pointer=wparam&0xffff
            if msg==0x024C and pointer==self.active:
                self.cancel_native();return 0
            if msg not in (0x0245,0x0246,0x0247):
                return self.forward(hwnd,msg,wparam,lparam)
            info=self.Info()
            if not self.user.GetPointerInfo(pointer,C.byref(info)):
                if pointer==self.active:self.cancel_native();return 0
                return self.forward(hwnd,msg,wparam,lparam)
            if info.pointerType!=2:return self.forward(hwnd,msg,wparam,lparam)
            point=info.ptPixelLocation
            self.user.PhysicalToLogicalPointForPerMonitorDPI(hwnd,C.byref(point))
            x,y=int(point.x),int(point.y)
            if msg==0x0246:
                if self.active is not None:
                    if pointer!=self.active:self.cancel_native()
                    return 0
                if not self.in_key(x,y):
                    self.suppress_until=0.
                    return self.forward(hwnd,msg,wparam,lparam)
                self.active=pointer
                self.stats["down"]+=1
                self.enqueue("down",x,y)
                return 0
            if pointer!=self.active:return self.forward(hwnd,msg,wparam,lparam)
            if info.pointerFlags&0x8000:
                self.cancel_native();return 0
            if msg==0x0245:
                self.stats["update"]+=1
                self.enqueue("update",x,y)
                return 0
            self.stats["up"]+=1
            self.active=None
            self.suppress_until=time.monotonic()+.2
            self.enqueue("up",x,y)
            return 0
        except Exception:
            self.stats["errors"]+=1
            if self.active is not None:
                self.cancel_native()
                return 0
            return self.forward(hwnd,msg,wparam,lparam)

    def drain(self):
        self.timer=None
        if self.closed:return
        from mia_touch_keyboard import key_at_position
        self.dispatching=True
        try:
            # Bound each dispatch batch to avoid starving the regular UI.
            for _ in range(min(128,len(self.queue))):
                kind,x,y,queued=self.queue.popleft()
                begin=time.perf_counter_ns() if queued is not None else None
                self.stats["delivered"]+=1
                if kind=="cancel":
                    self.keyboard.cancel_pointer()
                else:
                    key=key_at_position(self.keyboard.key_chars,x,y)
                    event=SimpleNamespace(widget=key,x_root=x,y_root=y)
                    if kind=="down":
                        if key is not None:self.keyboard.pointer_down(event)
                    elif kind=="update":self.keyboard.pointer_move(event)
                    elif kind=="up":self.keyboard.pointer_up(event)
                if begin is not None and self.timing is not None:
                    self.timing.append(dict(kind=kind,queue_ms=(begin-queued)/1e6,
                                            handler_ms=(time.perf_counter_ns()-begin)/1e6))
        except Exception:
            self.stats["errors"]+=1
            self.queue.clear()
            self.keyboard.cancel_pointer()
        finally:
            self.dispatching=False
            if not self.closed:self.timer=self.keyboard.root.after(8,self.drain)

    def close(self):
        self.closed=True
        self.active=None
        self.queue.clear()
        if self.timer is not None:
            self.keyboard.root.after_cancel(self.timer)
            self.timer=None
        for hwnd in self.windows[:]:
            if self.com.RemoveWindowSubclass(hwnd,self.callback,self.subclass_id):
                self.windows.remove(hwnd)
        if self.windows:_RETIRED.append(self)

def attach_native_touch(keyboard):
    if sys.platform!="win32":return None
    try:return NativeTouch(keyboard)
    except (OSError,AttributeError,RuntimeError):return None
