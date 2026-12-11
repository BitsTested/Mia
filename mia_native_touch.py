"""Windows touch-only local HWND subclass for the K01 keyboard.
No global hooks, injection, logging of user text, or new dependencies.
Tk mouse/controller path stays available. Native pointer capture is implicit.
"""
import ctypes as C
import sys
from types import SimpleNamespace

class NativeTouch:
    def __init__(self,keyboard):
        from ctypes import wintypes as W
        self.keyboard=keyboard
        self.active=None
        self.closed=False
        self.windows=[]
        self.stats={"down":0,"update":0,"up":0,"cancel":0,"errors":0,"promoted_mouse_suppressed":0}
        self.user=C.WinDLL("user32",use_last_error=True)
        self.com=C.WinDLL("comctl32",use_last_error=True)
        self.user.GetAncestor.argtypes=[W.HWND,W.UINT];self.user.GetAncestor.restype=W.HWND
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
        def descendants(w):
            yield w
            for child in w.winfo_children():yield from descendants(child)
        hwnds={int(w.winfo_id()) for w in descendants(win)}
        hwnds.add(int(self.user.GetAncestor(win.winfo_id(),2) or win.winfo_id()))
        for hwnd in hwnds:
            if self.com.SetWindowSubclass(hwnd,self.callback,self.subclass_id,0):
                self.windows.append(hwnd)
        if not self.windows:raise RuntimeError("No local keyboard HWND subclass installed")

    def forward(self,hwnd,msg,wparam,lparam):
        return self.com.DefSubclassProc(hwnd,msg,wparam,lparam)

    def cancel(self):
        self.active=None
        self.stats["cancel"]+=1
        self.keyboard.cancel_pointer()

    def dispatch(self,hwnd,msg,wparam,lparam,subclass_id,ref):
        # NCDESTROY must remove the subclass even during forced shutdown.
        if msg==0x0082:
            self.com.RemoveWindowSubclass(hwnd,self.callback,self.subclass_id)
            if hwnd in self.windows:self.windows.remove(hwnd)
            return self.forward(hwnd,msg,wparam,lparam)
        if self.closed:return self.forward(hwnd,msg,wparam,lparam)
        try:
            pointer=wparam&0xffff
            if msg==0x024C and pointer==self.active:
                self.cancel();return 0
            if msg not in (0x0245,0x0246,0x0247):
                return self.forward(hwnd,msg,wparam,lparam)
            info=self.Info()
            if not self.user.GetPointerInfo(pointer,C.byref(info)):
                if pointer==self.active:self.cancel();return 0
                return self.forward(hwnd,msg,wparam,lparam)
            if info.pointerType!=2:return self.forward(hwnd,msg,wparam,lparam)
            # Logical coordinates of the receiving window agree with Tk's screen
            # geometry when the process uses Windows DPI virtualization.
            point=info.ptPixelLocation
            self.user.PhysicalToLogicalPointForPerMonitorDPI(hwnd,C.byref(point))
            x,y=int(point.x),int(point.y)
            from mia_touch_keyboard import key_at_position
            key=key_at_position(self.keyboard.key_chars,x,y)
            if msg==0x0246:
                if self.active is not None:
                    if pointer!=self.active:self.cancel()
                    return 0
                if key is None or not self.keyboard.can_edit():
                    return self.forward(hwnd,msg,wparam,lparam)
                self.active=pointer
                self.stats["down"]+=1
                self.keyboard.pointer_down(SimpleNamespace(widget=key,x_root=x,y_root=y))
                return 0
            if pointer!=self.active:return self.forward(hwnd,msg,wparam,lparam)
            if info.pointerFlags&0x8000:
                self.cancel();return 0
            if msg==0x0245:
                self.stats["update"]+=1
                self.keyboard.pointer_move(SimpleNamespace(widget=key,x_root=x,y_root=y))
                return 0
            self.stats["up"]+=1
            self.active=None
            self.keyboard.pointer_up(SimpleNamespace(widget=key,x_root=x,y_root=y))
            return 0
        except Exception:
            self.stats["errors"]+=1
            if self.active is not None:
                try:self.cancel()
                except Exception:pass
                return 0
            return self.forward(hwnd,msg,wparam,lparam)

    def close(self):
        self.closed=True
        self.active=None
        for hwnd in self.windows[:]:
            self.com.RemoveWindowSubclass(hwnd,self.callback,self.subclass_id)
        self.windows.clear()

def attach_native_touch(keyboard):
    if sys.platform!="win32":return None
    try:return NativeTouch(keyboard)
    except (OSError,AttributeError,RuntimeError):return None
