"""Windows native synthetic touch injection on this process's own Tk popup.
This is OS pointer-promotion evidence, not physical Ally touch hardware.
Never inject outside the owned window; fail closed on desktop/access errors.
"""
import ctypes as C
from ctypes import wintypes as W
import json,sys,time,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT),str(ROOT/"qa/k01")]
from examine import Harness,candidate
class PointerInfo(C.Structure):
    _fields_=[("pointerType",W.UINT),("pointerId",W.UINT),("frameId",W.UINT),("pointerFlags",W.UINT),
        ("sourceDevice",W.HANDLE),("hwndTarget",W.HWND),("ptPixelLocation",W.POINT),("ptHimetricLocation",W.POINT),
        ("ptPixelLocationRaw",W.POINT),("ptHimetricLocationRaw",W.POINT),("dwTime",W.DWORD),("historyCount",W.UINT),
        ("InputData",C.c_int32),("dwKeyStates",W.DWORD),("PerformanceCount",C.c_uint64),("ButtonChangeType",W.UINT)]
class TouchInfo(C.Structure):
    _fields_=[("pointerInfo",PointerInfo),("touchFlags",W.UINT),("touchMask",W.UINT),("rcContact",W.RECT),
             ("rcContactRaw",W.RECT),("orientation",W.UINT),("pressure",W.UINT)]
DOWN=0x10000;UPDATE=0x20000;UP=0x40000;CONTACT=6;CANCEL=0x8000
def main():
    out=Path("evidence-k01-native");out.mkdir(exist_ok=True)
    user=C.WinDLL("user32",use_last_error=True)
    user.InitializeTouchInjection.argtypes=[W.UINT,W.DWORD];user.InitializeTouchInjection.restype=W.BOOL
    user.InjectTouchInput.argtypes=[W.UINT,C.POINTER(TouchInfo)];user.InjectTouchInput.restype=W.BOOL
    user.WindowFromPoint.argtypes=[W.POINT];user.WindowFromPoint.restype=W.HWND
    user.GetAncestor.argtypes=[W.HWND,W.UINT];user.GetAncestor.restype=W.HWND
    user.GetForegroundWindow.restype=W.HWND
    user.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)];user.GetWindowThreadProcessId.restype=W.DWORD
    rows=[];h=None
    def store(row):
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        (out/"rows.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")
    if not user.InitializeTouchInjection(1,3):
        store(dict(status="infrastructure_failure",stage="initialize",winerror=C.get_last_error()))
        return 1
    h=Harness(candidate)
    def pump(seconds=.04):
        end=time.monotonic()+seconds
        while time.monotonic()<end:h.root.update();time.sleep(.004)
    def owned(point):
        hwnd=user.WindowFromPoint(W.POINT(*point))
        target=user.GetAncestor(h.k.window.winfo_id(),2)
        pid=W.DWORD();user.GetWindowThreadProcessId(hwnd,C.byref(pid))
        return pid.value==os.getpid() and user.GetAncestor(hwnd,2)==target
    def inject(point,flags):
        point=tuple(round(x) for x in point)
        if not owned(point):raise RuntimeError("Touch point is not over owned keyboard popup")
        contact=TouchInfo();p=contact.pointerInfo
        p.pointerType=2;p.pointerId=1;p.pointerFlags=flags
        p.ptPixelLocation=W.POINT(*point)
        contact.touchMask=1|2|4;contact.orientation=90;contact.pressure=320
        x,y=point;contact.rcContact=W.RECT(x-2,y-2,x+2,y+2)
        if not user.InjectTouchInput(1,C.byref(contact)):
            raise OSError(C.get_last_error(),"InjectTouchInput")
        pump()
    try:
        h.k.window.focus_force();h.k.window.lift();pump(.2)
        for id,word,lang,kind in (("N01","a","en","tap"),("N02","ñ","es","tap"),("N03","!","en","tap"),
                ("N04","hello","en","swipe"),("N05","gracias","es","swipe"),("N06","window","en","swipe"),("N07","mañana","es","swipe"),
                ("N08","hello","en","cancel")):
            h.reset();h.k.gesture_language=lang;h.k.window.focus_force();h.k.window.lift();pump(.1)
            points=[h.center(word)] if kind=="tap" else h.path(dict(id=id,word=word,language=lang,condition="dense"))
            first=points[0];last=first;active=False;t=time.perf_counter()
            try:
                inject(first,DOWN|CONTACT);active=True
                for p in points[1:]:
                    inject(p,UPDATE|CONTACT);last=p
                inject(last,UPDATE|CONTACT)
                inject(last,UP|(CANCEL if kind=="cancel" else 0));active=False;pump(.2)
                expected="" if kind=="cancel" else word if kind=="tap" else word+" "
                store(dict(id=id,word=word,kind=kind,status="completed",expected=expected,actual=h.entry.get(),
                    passed=h.entry.get()==expected and not h.k.dragging,dragging=h.k.dragging,
                    suggestions=list(h.k.options),elapsed_ms=(time.perf_counter()-t)*1000))
            except Exception as e:
                if active:
                    try:inject(last,UP|CANCEL)
                    except Exception:pass
                h.k.cancel_pointer()
                store(dict(id=id,kind=kind,status="infrastructure_or_injection_failure",error=type(e).__name__,detail=str(e)))
    finally:
        if h:h.close()
    return int(len(rows)!=8 or not all(r.get("passed",False) for r in rows))
if __name__=="__main__":raise SystemExit(main())
