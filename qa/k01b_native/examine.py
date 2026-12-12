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
    rows=[];h=None;frames=[]
    # Set before creating Tk windows; native injection expects physical screen pixels.
    user.SetProcessDpiAwarenessContext.argtypes=[C.c_void_p];user.SetProcessDpiAwarenessContext.restype=W.BOOL
    dpi_ok=bool(user.SetProcessDpiAwarenessContext(C.c_void_p(-4)))
    user.GetSystemMetrics.argtypes=[C.c_int];user.GetSystemMetrics.restype=C.c_int
    bounds=[user.GetSystemMetrics(i) for i in (76,77,78,79)]
    meta=dict(dpi_per_monitor_v2_requested=dpi_ok,virtual_desktop=bounds,pointer_size=C.sizeof(PointerInfo),touch_size=C.sizeof(TouchInfo),pointer_id=0,max_count=1)
    (out/"environment.json").write_text(json.dumps(meta,indent=2));print(json.dumps(meta),flush=True)
    def store(row):
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        (out/"rows.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")
    if not user.InitializeTouchInjection(1,3):
        store(dict(status="infrastructure_failure",stage="initialize",winerror=C.get_last_error()))
        return 1
    h=Harness(candidate)
    assert h.k.native_touch is not None, "Native touch handler unavailable"
    from collections import deque
    h.k.native_touch.timing=deque(maxlen=4096)
    stages=[]
    def traced(name,fn):
        def wrapped(*a,**kw):
            start=time.perf_counter_ns()
            try:return fn(*a,**kw)
            finally:stages.append(dict(stage=name,start_ns=start,duration_ms=(time.perf_counter_ns()-start)/1e6))
        return wrapped
    candidate.layout_geometry=traced('geometry',candidate.layout_geometry)
    candidate.GestureDecoder=traced('decoder_build',candidate.GestureDecoder)
    for name in ('clear_options','select_key','highlight','refresh_predictions','put','refresh_clipboard','prepare_gesture_geometry'):
        setattr(h.k,name,traced(name,getattr(h.k,name)))
    # Target the first motion path. Do not prewarm templates: rank() is on release.
    candidate.key_at_position=traced('motion_hit_test',candidate.key_at_position)
    for name in ('pointer_move','add_gesture_point','arm_gesture_timeout'):
        setattr(h.k,name,traced(name,getattr(h.k,name)))
    h.k.gesture_preview.create_line=traced('motion_canvas_line',h.k.gesture_preview.create_line)
    h.k.clipboard_preview.configure=traced('motion_label_configure',h.k.clipboard_preview.configure)
    h.k.native_touch.enqueue=traced('native_enqueue',h.k.native_touch.enqueue)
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
        left,top,width,height=bounds
        if not (left<=point[0]<left+width and top<=point[1]<top+height):raise RuntimeError("Touch point outside virtual desktop")
        if not owned(point):raise RuntimeError("Touch point is not over owned keyboard popup")
        contact=TouchInfo();p=contact.pointerInfo
        p.pointerType=2;p.pointerId=0;p.pointerFlags=flags
        p.ptPixelLocation=W.POINT(*point)
        contact.touchMask=1|2|4;contact.orientation=90;contact.pressure=320
        x,y=point;contact.rcContact=W.RECT(x-2,y-2,x+2,y+2)
        C.set_last_error(0)
        start_ns=time.perf_counter_ns();ok=bool(user.InjectTouchInput(1,C.byref(contact)));end_ns=time.perf_counter_ns();error=0 if ok else C.get_last_error()
        frame=dict(point=point,flags=hex(flags),success=ok,winerror=error,inject_start_ns=start_ns,inject_end_ns=end_ns,stage="down" if flags&DOWN else "up" if flags&UP else "update")
        frames.append(frame)
        (out/"frames.json").write_text(json.dumps(frames,indent=2))
        if not ok:raise OSError(error,"InjectTouchInput "+frame["stage"])
        pump()
    try:
        h.k.window.focus_force();h.k.window.lift();pump(.2)
        for id,word,lang,kind in (("N01","a","en","tap"),("N02","ñ","es","tap"),("N03","!","en","tap"),
                ("N04","hello","en","swipe"),("N05","gracias","es","swipe"),("N06","window","en","swipe"),("N07","mañana","es","swipe"),
                ("N08","hello","en","cancel")):
            h.reset();h.k.gesture_language=lang;h.k.window.focus_force();h.k.window.lift();pump(.1)
            points=[h.center(word)] if kind=="tap" else h.path(dict(id=id,word=word,language=lang,condition="dense"))
            first=points[0];last=first;active=False;t=time.perf_counter();frames.clear();h.k.native_touch.timing.clear();stages.clear()
            try:
                inject(first,DOWN|CONTACT);active=True
                for p in points[1:]:
                    inject(p,UPDATE|CONTACT);last=p
                inject(last,UPDATE|CONTACT)
                inject(last,UP|(CANCEL if kind=="cancel" else 0));active=False;pump(.2)
                expected="" if kind=="cancel" else word if kind=="tap" else word+" "
                store(dict(id=id,word=word,kind=kind,status="completed",expected=expected,actual=h.entry.get(),
                    passed=h.entry.get()==expected and not h.k.dragging,dragging=h.k.dragging,
                    native_stats=dict(h.k.native_touch.stats),native_queue_timing=list(h.k.native_touch.timing),stage_timing=list(stages),frames=list(frames),suggestions=list(h.k.options),elapsed_ms=(time.perf_counter()-t)*1000))
            except Exception as e:
                # A failed update may have invalidated the OS contact. Do not
                # replay it or convert timeout into success. Use only the last
                # accepted frame location for one best-effort cancellation.
                before_cleanup=dict(h.k.native_touch.stats)
                cleanup_error=None
                accepted=[f for f in frames if f["success"]]
                if active and accepted and accepted[-1]["stage"]!="up":
                    try:inject(accepted[-1]["point"],UP|CANCEL)
                    except Exception as cleanup:cleanup_error=str(cleanup)
                h.k.cancel_pointer()
                store(dict(id=id,kind=kind,status="infrastructure_or_injection_failure",frames=list(frames),
                    error=type(e).__name__,detail=str(e),cleanup_error=cleanup_error,
                    native_stats_before_cleanup=before_cleanup,native_stats=dict(h.k.native_touch.stats),
                    native_queue_timing=list(h.k.native_touch.timing),stage_timing=list(stages),
                    dragging=h.k.dragging))
    finally:
        if h:h.close()
    return int(len(rows)!=8 or not all(r.get("passed",False) for r in rows))
if __name__=="__main__":raise SystemExit(main())
