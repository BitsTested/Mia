"""Offline bilingual touch, gesture and XInput keyboard for the MIA composer."""
import ctypes
import sys
import unicodedata
from math import hypot
from mia_gesture_decoder import GestureDecoder, layout_geometry

# Small bundled starter vocabulary; no network, model calls, or personal data.
SWIPE_WORDS = (
    "hello hi hey good morning night please thanks thank you yes no okay alright "
    "what where when why who how can could would should want need know think tell "
    "remember memory memorize today tomorrow yesterday time date clock help work "
    "home family friend friends happy great love like really just going going "
    "going gonna wanna gotta tryna jawn jawns drawlin boul youse water ice shore "
    "with without this that there here about have had has not never now later "
    "the and for from your yours mine my me we they them our one two three "
    "open close save send stop start play game talk speak english spanish "
    "hola buenos buenas dias días noches tarde tardes gracias porfa favor "
    "si sí no claro vale bueno bien mal genial chevere chévere epa pana chamo "
    "chama vaina burda fino arrecho ladilla parce parcero bacano bacán laburo "
    "pibe cachai cachái quiero puedes necesito tengo tienes tenemos vamos "
    "hacer decir dime habla hablar español inglés ingles mañana hoy ayer "
    "hora fecha reloj memoria recuerda recordar memoriza guardar guardado "
    "casa trabajo familia amigo amiga amigos amor mucho poco ahora luego "
    "que qué como cómo donde dónde cuando cuándo quien quién para pero "
    "porque también tambien esto eso ese esa aquí aqui allí alli estoy "
    "eres soy somos contigo conmigo nosotros ustedes ellos ellas nombre "
    "perro gato comida agua café cafe ejercicio pregunta respuesta "
    "mia ollama whisper qwen codex xbox clipboard copy paste cut select cursor "
    "location philadelphia pennsylvania profile create rename confirm cancel "
    "birthday name computer device internet command response question answer "
    "training exercise workout lifting walking running cycling gym weights "
    "store retain permanent persistent long term information future conversation "
    "please remember favorite favorite birthday learn learned forgot forget "
    "ubicacion ubicación filadelfia perfil crear nombre cumpleaños copiar pegar "
    "cortar seleccionar portapapeles confirmar cancelar comando permanente "
    "informacion información futuro conversación entrenamiento caminar correr "
    "pesas gimnasio bicicleta aprender aprendido olvides guardar guarda"
).split()


def _path(value):
    # Accent-insensitive paths can suggest the correctly accented spelling.
    chars = "".join(c for c in unicodedata.normalize("NFD", value.casefold())
                    if not unicodedata.combining(c) and c.isalpha())
    return "".join(c for i, c in enumerate(chars) if i == 0 or chars[i-1] != c)


def swipe_candidates(trace, vocabulary=SWIPE_WORDS, limit=3):
    """Rank a bounded local word list; exact paths first, then small path errors."""
    path = _path("".join(trace))
    if len(path) < 2 or len(path) > 40:
        return []
    def distance(a, b):
        prev = list(range(len(b)+1))
        for i, x in enumerate(a, 1):
            row = [i]
            for j, y in enumerate(b, 1):
                row.append(min(row[-1]+1, prev[j]+1, prev[j-1]+(x != y)))
            prev = row
        return prev[-1]
    ranked = []
    for index, word in enumerate(dict.fromkeys(vocabulary)):
        candidate = _path(word)
        if not candidate:
            continue
        endpoint_errors = int(candidate[0] != path[0]) + int(candidate[-1] != path[-1])
        if endpoint_errors > (1 if len(path)>=4 else 0):
            continue
        # Edit distance already counts endpoint substitutions. Use endpoint
        # agreement only as a ranking tie-breaker, not a second penalty.
        cost = distance(path, candidate)
        if cost <= min(3, max(1, len(path)//3)):
            ranked.append((cost, endpoint_errors, abs(len(candidate)-len(path)), index, word))
    return [item[-1] for item in sorted(ranked)[:limit]]


def prefix_candidates(prefix, vocabulary=SWIPE_WORDS, limit=3):
    normalized = lambda value: "".join(c for c in unicodedata.normalize("NFD",value.casefold()) if not unicodedata.combining(c))
    prefix=normalized(prefix)
    if not prefix or not prefix.isalpha():
        return []
    return [word for word in dict.fromkeys(vocabulary)
            if normalized(word).startswith(prefix) and normalized(word)!=prefix][:limit]


class _Gamepad(ctypes.Structure):
    _fields_ = [("buttons", ctypes.c_ushort), ("left_trigger", ctypes.c_ubyte),
                ("right_trigger", ctypes.c_ubyte), ("lx", ctypes.c_short),
                ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]


class _State(ctypes.Structure):
    _fields_ = [("packet", ctypes.c_uint32), ("gamepad", _Gamepad)]


def xinput_reader():
    """Windows XInput only; never capture global keyboard input."""
    if sys.platform != "win32":
        return None
    for name in ("xinput1_4.dll", "xinput9_1_0.dll", "xinput1_3.dll"):
        try:
            dll = ctypes.WinDLL(name)
            read = dll.XInputGetState
            read.argtypes = [ctypes.c_uint32, ctypes.POINTER(_State)]
            read.restype = ctypes.c_uint32
            def state():
                connected = []
                for index in range(4):
                    value = _State()
                    if read(index, ctypes.byref(value)) == 0:
                        connected.append((index, value.gamepad))
                return tuple(connected)
            return state
        except (OSError, AttributeError):
            continue
    return None


def controller_actions(buttons, previous, lx=0, ly=0):
    """Combine D-pad and stick into a common navigation bitmask."""
    mask = buttons
    if lx > 16000: mask |= 0x0008
    if lx < -16000: mask |= 0x0004
    if ly > 16000: mask |= 0x0001
    if ly < -16000: mask |= 0x0002
    edges = mask & ~previous
    actions = [action for bit, action in (
        (0x0001,"up"), (0x0002,"down"), (0x0004,"left"), (0x0008,"right"),
        (0x1000,"select"), (0x2000,"backspace"), (0x4000,"space"),
        (0x8000,"hide"), (0x0100,"cursor_left"), (0x0200,"cursor_right")) if edges & bit]
    return mask, actions


def controller_edges(states, previous):
    """Track each XInput slot independently; an idle virtual pad must not mask the Ally."""
    masks, actions = {}, []
    for index, state in states:
        mask, edges = controller_actions(state.buttons, previous.get(index, 0), state.lx, state.ly)
        masks[index] = mask
        if index in previous:
            for action in edges:
                if action not in actions:
                    actions.append(action)
    return masks, actions


def keyboard_has_focus(root, window):
    """Accept either foreground MIA window, even when no Tk entry owns focus."""
    if sys.platform == "win32":
        try:
            from ctypes import wintypes
            user = ctypes.windll.user32
            foreground = user.GetForegroundWindow
            foreground.restype = wintypes.HWND
            ancestor = user.GetAncestor
            ancestor.argtypes = [wintypes.HWND, wintypes.UINT]
            ancestor.restype = wintypes.HWND
            active = foreground()
            if active:
                return active in tuple(ancestor(w.winfo_id(), 2) or w.winfo_id() for w in (root, window))
        except (OSError, AttributeError, ValueError, ctypes.ArgumentError):
            pass
    return root.focus_get() is not None


def key_at_position(keys, x, y):
    """Use actual key geometry instead of window hit-testing during pointer capture."""
    for key in keys:
        left, top = key.winfo_rootx(), key.winfo_rooty()
        if left <= x < left + key.winfo_width() and top <= y < top + key.winfo_height():
            return key
    return None


def _letter_gutter(keys, x, y):
    """Bridge only the 2px padding between adjacent letters, never an outside edge."""
    sides = {}
    for key, char in keys.items():
        if not char.isalpha():
            continue
        left, top = key.winfo_rootx(), key.winfo_rooty()
        right, bottom = left + key.winfo_width(), top + key.winfo_height()
        if top <= y < bottom:
            if right <= x < right + 2:
                sides["left"] = char
            elif left - 2 <= x < left:
                sides["right"] = char
        if left <= x < right:
            if bottom <= y < bottom + 2:
                sides["above"] = char
            elif top - 2 <= y < top:
                sides["below"] = char
    for first, second in (("left", "right"), ("above", "below")):
        if first in sides and second in sides:
            return sides[first], sides[second]
    return ()


CONTROLLER_HINT = "A: select • B: backspace • X: space • Y: hide\nLB/RB: cursor • D-pad/stick: keys"


def keyboard_is_external(instance_ids, descriptions=()):
    """Conservative transport classification; exclude known virtual/gamepad HID."""
    ids=tuple(value.casefold() for value in instance_ids)
    labels=" ".join(descriptions).casefold()
    if any(marker in labels for marker in ("gamepad","game controller","xbox controller",
                                           "rog ally","armoury crate","virtual keyboard",
                                           "hotkey","remote desktop","keyboard emulation")):
        return False
    if any(value.startswith(("root\\rdp","root\\virtual","swd\\","root\\vjoy")) for value in ids):
        return False
    return any(value.startswith(("usb\\vid_","bthenum\\","bthledevice\\","bthle\\")) for value in ids)


def _raw_keyboard_paths():
    """Enumerate connected Raw Input keyboard interfaces, not keystrokes."""
    from ctypes import wintypes
    class Device(ctypes.Structure):
        _fields_=[("handle",wintypes.HANDLE),("kind",wintypes.DWORD)]
    user=ctypes.windll.user32
    devices=user.GetRawInputDeviceList
    devices.argtypes=[ctypes.POINTER(Device),ctypes.POINTER(wintypes.UINT),wintypes.UINT]
    devices.restype=wintypes.UINT
    name=user.GetRawInputDeviceInfoW
    name.argtypes=[wintypes.HANDLE,wintypes.UINT,ctypes.c_void_p,ctypes.POINTER(wintypes.UINT)]
    name.restype=wintypes.UINT
    error=0xffffffff
    for _ in range(2):
        count=wintypes.UINT()
        if devices(None,ctypes.byref(count),ctypes.sizeof(Device))==error or count.value>256:
            return ()
        if not count.value:
            return ()
        array=(Device*count.value)()
        result=devices(array,ctypes.byref(count),ctypes.sizeof(Device))
        if result==error:
            continue  # Device hotplug may have changed the required size.
        paths=[]
        for device in array[:result]:
            if device.kind!=1:  # RIM_TYPEKEYBOARD
                continue
            length=wintypes.UINT()
            if name(device.handle,0x20000007,None,ctypes.byref(length))==error or not 0<length.value<=4096:
                continue
            value=ctypes.create_unicode_buffer(length.value+1)
            length.value+=1
            if name(device.handle,0x20000007,value,ctypes.byref(length))!=error:
                paths.append(value.value)
        return tuple(paths)
    return ()


def _keyboard_ancestry(path):
    """Follow live PnP parents to distinguish physical transports from virtual HID."""
    from ctypes import wintypes
    instance=path
    if instance.startswith("\\\\?\\"):
        instance=instance[4:]
    parts=instance.split("#")
    if len(parts)>=3:
        instance="\\".join(parts[:3])
    cfg=ctypes.windll.cfgmgr32
    locate=cfg.CM_Locate_DevNodeW
    locate.argtypes=[ctypes.POINTER(wintypes.DWORD),wintypes.LPWSTR,wintypes.ULONG]
    locate.restype=wintypes.ULONG
    parent=cfg.CM_Get_Parent
    parent.argtypes=[ctypes.POINTER(wintypes.DWORD),wintypes.DWORD,wintypes.ULONG]
    parent.restype=wintypes.ULONG
    identity=cfg.CM_Get_Device_IDW
    identity.argtypes=[wintypes.DWORD,wintypes.LPWSTR,wintypes.ULONG,wintypes.ULONG]
    identity.restype=wintypes.ULONG
    prop=cfg.CM_Get_DevNode_Registry_PropertyW
    prop.argtypes=[wintypes.DWORD,wintypes.ULONG,ctypes.POINTER(wintypes.ULONG),
                   ctypes.c_void_p,ctypes.POINTER(wintypes.ULONG),wintypes.ULONG]
    prop.restype=wintypes.ULONG
    node=wintypes.DWORD()
    if locate(ctypes.byref(node),ctypes.create_unicode_buffer(instance),0)!=0:
        return (),()
    ids,labels=[],[]
    for _ in range(12):
        value=ctypes.create_unicode_buffer(512)
        if identity(node,value,len(value),0)!=0:
            break
        ids.append(value.value)
        for key in (1,13):  # device description / friendly name
            text=ctypes.create_unicode_buffer(512)
            size=wintypes.ULONG(ctypes.sizeof(text))
            kind=wintypes.ULONG()
            if prop(node,key,ctypes.byref(kind),text,ctypes.byref(size),0)==0 and kind.value==1:
                labels.append(text.value)
        # Stop above the actual transport so the Bluetooth radio/USB host does
        # not turn an unrelated internal device into an external keyboard.
        if value.value.casefold().startswith(("usb\\vid_","bthenum\\","bthledevice\\","bthle\\")):
            break
        next_node=wintypes.DWORD()
        if parent(ctypes.byref(next_node),node,0)!=0:
            break
        node=next_node
    return tuple(ids),tuple(labels)


def external_keyboard_present():
    """Fresh local probe on composer tap. Unknown hardware keeps touch available."""
    if sys.platform!="win32":
        return False
    try:
        return any(keyboard_is_external(*_keyboard_ancestry(path))
                   for path in _raw_keyboard_paths())
    except (OSError,AttributeError,ValueError,ctypes.ArgumentError):
        return False


def display_state(root):
    """Read the monitor containing MIA, not the primary display or dock brand."""
    fallback=(0,0,root.winfo_screenwidth(),root.winfo_screenheight())
    if sys.platform!="win32":
        return fallback, round(float(root.tk.call("tk","scaling")),3)
    try:
        from ctypes import wintypes
        class MonitorInfo(ctypes.Structure):
            _fields_=[("cbSize",wintypes.DWORD),("rcMonitor",wintypes.RECT),
                      ("rcWork",wintypes.RECT),("dwFlags",wintypes.DWORD)]
        user=ctypes.windll.user32
        monitor=user.MonitorFromWindow
        monitor.argtypes=[wintypes.HWND,wintypes.DWORD]
        monitor.restype=wintypes.HANDLE
        info=user.GetMonitorInfoW
        info.argtypes=[wintypes.HANDLE,ctypes.POINTER(MonitorInfo)]
        info.restype=wintypes.BOOL
        hwnd=root.winfo_id()
        data=MonitorInfo()
        data.cbSize=ctypes.sizeof(data)
        handle=monitor(hwnd,2)  # nearest monitor
        if handle and info(handle,ctypes.byref(data)):
            work=data.rcWork
            dpi=round(float(root.tk.call("tk","scaling")),3)
            try:
                get_dpi=user.GetDpiForWindow
                get_dpi.argtypes=[wintypes.HWND]
                get_dpi.restype=wintypes.UINT
                dpi=get_dpi(hwnd) or dpi
            except AttributeError:
                pass
            return (work.left,work.top,work.right,work.bottom),dpi
    except (OSError,AttributeError,ValueError):
        pass
    return fallback, round(float(root.tk.call("tk","scaling")),3)


def keyboard_position(anchor, size, screen, avoid=None, entry_bounds=None):
    """Choose a floating position minimizing overlap with the visible avatar.

    All rectangles use screen coordinates. On cramped screens, some overlap
    may be unavoidable; the window stays movable and never resizes the parent.
    """
    ax, ay = anchor
    w, h = size
    # Accept legacy screen dimensions or a signed monitor work rectangle.
    left_edge,top_edge,right_edge,bottom_edge=(0,0,*screen) if len(screen)==2 else screen
    def clamp(x, y):
        return max(left_edge,min(x,right_edge-w)), max(top_edge,min(y,bottom_edge-h))
    preferred = clamp(ax,ay-h-8)
    if avoid is None:
        return preferred
    left, top, right, bottom = avoid
    # Cross horizontal and vertical candidates so a free corner isn't missed.
    xs=[ax,left-w-8,right+8,left_edge,right_edge-w]
    ys=[ay-h-8,top-h-8,bottom+8,top_edge,bottom_edge-h]
    if entry_bounds:
        ex,ey,er,eb=entry_bounds
        xs.extend((ex-w-8,er+8))
        ys.extend((ey-h-8,eb+8))
    positions=[clamp(x,y) for x in xs for y in ys]
    def overlap(point,rect):
        if rect is None:
            return 0
        x,y=point
        l,t,r,b=rect
        return max(0,min(x+w,r)-max(x,l))*max(0,min(y+h,b)-max(y,t))
    def score(point):
        # Preserve the avatar first, then the user's visible input field.
        return overlap(point,avoid), overlap(point,entry_bounds), abs(point[0]-preferred[0])+abs(point[1]-preferred[1])
    return min(positions,key=score)


class TouchKeyboard:
    def __init__(self,root,entry,can_edit,send,*,avoid=None,on_visibility=None,submit_label="Send"):
        self.root=root
        self.entry=entry
        self.can_edit=can_edit
        self.send=send
        self.submit_label=submit_label
        self.avoid=avoid
        self.on_visibility=on_visibility
        self.window=None
        self.shift=False
        self.letters=[]
        self.rows=[]
        self.key_chars={}
        self.selection=(0,0)
        self.trace=[]
        self.dragging=False
        self.press_key=None
        self.owned_pointer_grab=None
        self.options=[]
        self.suggestions=[]
        self.controller=xinput_reader()
        self.controller_timer=None
        self.previous_masks={}
        self.clipboard_preview=None
        self.clipboard_visible=False
        self.clipboard_timer=None
        self.option_mode="swipe"
        self.gesture_points=[]
        self.gesture_decoder=None
        self.gesture_layout=None
        self.gesture_timeout=None
        self.gesture_preview=None
        self.gesture_language="auto"
        self.replacement=None
        self.auto_opened=False
        self.native_touch=None
        self._highlighted_key=None
        self.entry.configure(exportselection=False)
        self.entry.bind("<KeyRelease>",lambda _:self.refresh_predictions(),add="+")

    def show(self,*,automatic=False):
        # Keep pure input algorithms testable without a graphical toolkit.
        import tkinter as tk
        from tkinter import ttk
        if not self.can_edit():
            return
        if self.window is not None:
            if not automatic:self.auto_opened=False
            self.window.lift()
            return
        self.auto_opened=bool(automatic)
        if self.on_visibility:
            self.on_visibility(True)
        win=self.window=tk.Toplevel(self.root)
        win.withdraw()
        win.title("Project Mia keyboard")
        win.transient(self.root)
        win.resizable(False,False)
        win.protocol("WM_DELETE_WINDOW",self.hide)
        style=ttk.Style(win)
        style.configure("TouchKey.TButton",font=("Segoe UI",12),padding=(2,6))
        style.configure("SelectedTouchKey.TButton",font=("Segoe UI",12,"bold"),padding=(2,6))
        style.map("SelectedTouchKey.TButton", foreground=[("!disabled","#1767b0")])
        panel=ttk.Frame(win,padding=6)
        panel.pack(fill="both",expand=True)
        # A touch-friendly drag strip works even when the native title bar is
        # awkward to reach on a handheld display.
        handle=ttk.Label(panel,text="Drag to move keyboard",anchor="center",cursor="fleur")
        handle.pack(fill="x",pady=(0,3))
        # A tiny preview shows the continuous path, not just crossed letters.
        self.gesture_preview=tk.Canvas(panel,height=30,background="#20252b",highlightthickness=0)
        self.gesture_preview.pack(fill="x",pady=(0,2))
        languages=ttk.Frame(panel)
        languages.pack(fill="x")
        self.language_choice=tk.StringVar(value=self.gesture_language)
        self.language_buttons={}
        for label,value in (("Auto","auto"),("EN","en"),("ES","es")):
            radio=ttk.Radiobutton(languages,text=label,value=value,variable=self.language_choice,
                            command=self.change_gesture_language)
            radio.pack(side="left",padx=4)
            self.language_buttons[value]=radio
        handle.bind("<ButtonPress-1>",self.move_start)
        handle.bind("<B1-Motion>",self.move_window)
        self.shift=False
        self.letters=[]
        self.rows=[]
        self.key_chars={}
        self.suggestions=[]
        self.options=[]
        self.selection=(0,0)
        self.previous_masks={}
        self.clipboard_visible=False
        self.option_mode="swipe"
        choices=ttk.Frame(panel)
        choices.pack(fill="x",pady=1)
        for i in range(3):
            button=ttk.Button(choices,text="—",state="disabled",width=10,
                              style="TouchKey.TButton",command=lambda i=i:self.choose_word(i))
            button.pack(side="left",expand=True,fill="x",padx=1)
            self.suggestions.append(button)
        for row,chars in enumerate(("1234567890!","qwertyuiop","asdfghjklñ","zxcvbnm,.?","áéíóúü¿¡'/-")):
            line=ttk.Frame(panel)
            line.pack(fill="x",pady=1)
            keys=[]
            for char in chars:
                key=ttk.Button(line,text=char,width=3,style="TouchKey.TButton",
                               command=lambda c=char:self.put(c))
                key.pack(side="left",expand=True,fill="x",padx=1)
                keys.append(key)
                self.key_chars[key]=char
                if char.isalpha():
                    self.letters.append((key,char))
                # Take over pointer press/release to avoid a tap plus a swipe.
                key.bind("<ButtonPress-1>",self.pointer_down)
                key.bind("<B1-Motion>",self.pointer_move)
                key.bind("<ButtonRelease-1>",self.pointer_up)
            self.rows.append(keys)
        line=ttk.Frame(panel)
        line.pack(fill="x",pady=(3,0))
        keys=[]
        for label,action,wide in (("Shift",self.toggle_shift,False),("Space",lambda:self.put(" "),True),
                                  ("Backspace",self.backspace,False),("Hide",self.hide,False),
                                  (self.submit_label,self.send,False)):
            key=ttk.Button(line,text=label,style="TouchKey.TButton",command=action)
            key.pack(side="left",fill="x",expand=wide,padx=1)
            keys.append(key)
        self.rows.append(keys)
        clipboard_row=ttk.Frame(panel)
        clipboard_row.pack(fill="x",pady=(2,0))
        keys=[]
        for label,action in (("Select all",self.select_all),("Cut",self.cut),("Copy",self.copy),
                             ("Paste",self.paste),("Clipboard",self.toggle_clipboard)):
            key=ttk.Button(clipboard_row,text=label,style="TouchKey.TButton",command=action)
            key.pack(side="left",fill="x",expand=True,padx=1)
            keys.append(key)
        self.rows.append(keys)
        self.clipboard_preview=ttk.Label(panel,text=CONTROLLER_HINT,anchor="center",justify="center")
        self.clipboard_preview.pack(fill="x",pady=(2,0))
        # Touch-promoted events may arrive on the popup rather than the pressed key.
        win.bind("<Motion>", self.pointer_move, add="+")
        win.bind("<ButtonRelease-1>", self.pointer_up, add="+")
        win.bind("<Escape>", self.cancel_event, add="+")
        win.bind("<FocusOut>", self.defer_focus_check, add="+")
        win.bind("<Unmap>", self.cancel_event, add="+")
        self.refresh_predictions()
        self.highlight()
        win.update_idletasks()
        win.deiconify()
        win.update_idletasks()
        self.reposition()
        # Build the spatial index before the first finger press, not during it.
        centers,_=layout_geometry(self.key_chars)
        self.prepare_gesture_geometry(centers)
        win.lift()
        from mia_native_touch import attach_native_touch
        self.native_touch=attach_native_touch(self)
        if self.controller:
            self.poll_controller()
        self.poll_clipboard()

    def place_window(self,x,y):
        win=self.window
        if win is None:
            return
        if sys.platform=="win32":
            try:
                from ctypes import wintypes
                user=ctypes.windll.user32
                ancestor=user.GetAncestor
                ancestor.argtypes=[wintypes.HWND,wintypes.UINT]
                ancestor.restype=wintypes.HWND
                move=user.SetWindowPos
                move.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,
                               ctypes.c_int,ctypes.c_int,wintypes.UINT]
                move.restype=wintypes.BOOL
                hwnd=ancestor(win.winfo_id(),2) or win.winfo_id()
                if move(hwnd,None,x,y,0,0,0x0015): # no size, z-order or activation change
                    return
            except (OSError,AttributeError,ValueError):
                pass
        win.geometry(f"{x:+d}{y:+d}")

    def reposition(self,work=None):
        if self.window is None:
            return
        win=self.window
        work=work or display_state(self.root)[0]
        ex,ey=self.entry.winfo_rootx(),self.entry.winfo_rooty()
        x,y=keyboard_position((ex,ey),
                              (max(win.winfo_width(),win.winfo_reqwidth()),
                               max(win.winfo_height(),win.winfo_reqheight())),
                              work,self.avoid() if self.avoid else None,
                              (ex,ey,ex+self.entry.winfo_width(),ey+self.entry.winfo_height()))
        self.place_window(x,y)

    def move_start(self,event):
        if self.window is not None:
            self.move_origin=(event.x_root,event.y_root,self.window.winfo_x(),self.window.winfo_y())
        return "break"

    def move_window(self,event):
        if self.window is not None and hasattr(self,"move_origin"):
            px,py,x,y=self.move_origin
            win=self.window
            left,top,right,bottom=display_state(self.root)[0]
            x=max(left,min(x+event.x_root-px,right-win.winfo_width()))
            y=max(top,min(y+event.y_root-py,bottom-win.winfo_height()))
            self.place_window(x,y)
        return "break"

    def change_gesture_language(self):
        self.cancel_pointer()
        self.gesture_language=self.language_choice.get()
        self.refresh_predictions()

    def cancel_event(self,event=None):
        self.cancel_pointer()
        return "break"

    def defer_focus_check(self,event=None):
        if self.dragging and self.window is not None:
            self.root.after_idle(self.check_gesture_focus)

    def check_gesture_focus(self):
        if self.dragging and self.window is not None and not keyboard_has_focus(self.root,self.window):
            self.cancel_pointer()

    def arm_gesture_timeout(self):
        if self.gesture_timeout is not None:
            self.root.after_cancel(self.gesture_timeout)
        self.gesture_timeout=self.root.after(5000,self.cancel_pointer)

    def prepare_gesture_geometry(self,centers):
        signature=tuple(sorted(centers.items()))
        if self.gesture_decoder is None:
            self.gesture_decoder=GestureDecoder(centers,SWIPE_WORDS)
        elif self.gesture_layout!=signature:
            # A mapped/repositioned popup can change normalized geometry
            # without changing vocabulary or valid letter paths. Retarget
            # templates without rebuilding the word and prefix indexes.
            if not self.gesture_decoder.retarget(centers):
                self.gesture_decoder=GestureDecoder(centers,SWIPE_WORDS)
        self.gesture_layout=signature

    def pointer_down(self,event):
        if not self.can_edit() or event.widget not in self.key_chars:
            return "break"
        if self.dragging:self.cancel_pointer()
        # A punctuation tap needs the anchored auto-space record until put().
        # All other new gestures invalidate alternatives immediately.
        if self.key_chars[event.widget] not in ".,?!;:" or self.replacement is None:
            self.clear_options()
        centers,transform=layout_geometry(self.key_chars)
        self.prepare_gesture_geometry(centers)
        self.gesture_transform=transform
        self.gesture_points=[]
        self.pointer_last=(event.x_root,event.y_root)
        self.trace=[self.key_chars[event.widget]]
        self.press_key=event.widget
        self.dragging=True
        self.add_gesture_point(event.x_root,event.y_root)
        import tkinter as tk
        try:
            if (self.window is not None and self.window.grab_current() is None
                    and not (self.native_touch is not None and self.native_touch.dispatching)):
                self.window.grab_set()
                self.owned_pointer_grab=self.window
        except tk.TclError:
            pass
        self.select_key(event.widget)
        self.arm_gesture_timeout()
        return "break"

    def add_gesture_point(self,x,y):
        ox,oy,w,h=self.gesture_transform
        p=((x-ox)/w,(y-oy)/h)
        if self.gesture_points and hypot(p[0]-self.gesture_points[-1][0],p[1]-self.gesture_points[-1][1])<.035:return
        if len(self.gesture_points)>=512:
            self.gesture_points=self.gesture_points[::2]
        self.gesture_points.append(p)
        preview=self.gesture_preview
        if preview is not None and len(self.gesture_points)>1:
            a,b=self.gesture_points[-2:]
            sx=max(1,preview.winfo_width())/11
            sy=max(1,preview.winfo_height())/5
            preview.create_line(a[0]*sx,a[1]*sy,b[0]*sx,b[1]*sy,fill="#70c8ff",width=2,tags="gesture")

    def pointer_move(self,event):
        if self.dragging and self.window is not None:
            if not self.can_edit():
                self.cancel_pointer();return "break"
            x,y=event.x_root,event.y_root
            self.add_gesture_point(x,y)
            target=key_at_position(self.key_chars,x,y)
            char=self.key_chars.get(target)
            if char and char.isalpha() and self.trace[-1].isalpha() and char!=self.trace[-1] and len(self.trace)<40:
                self.trace.append(char)
            self.pointer_last=(x,y)
            self.arm_gesture_timeout()
            if len(self.gesture_points)>1 and self.clipboard_preview is not None:
                self.clipboard_preview.configure(text="Swipe: "+" · ".join(self.trace[-12:]))
        return "break"

    def cancel_pointer(self):
        import tkinter as tk
        if self.gesture_timeout is not None:
            self.root.after_cancel(self.gesture_timeout)
            self.gesture_timeout=None
        grab,self.owned_pointer_grab=self.owned_pointer_grab,None
        if grab is not None:
            try:
                if grab.grab_current() is grab:grab.grab_release()
            except tk.TclError:pass
        self.trace=[]
        self.gesture_points=[]
        self.press_key=None
        self.dragging=False
        if self.gesture_preview is not None:
            try:self.gesture_preview.delete("gesture")
            except tk.TclError:pass

    def pointer_up(self,event):
        if not self.dragging:return "break"
        self.pointer_move(event)
        if not self.dragging:return "break"
        trace,pressed,points=self.trace[:],self.press_key,self.gesture_points[:]
        target=key_at_position(self.key_chars,event.x_root,event.y_root)
        self.cancel_pointer()
        self.refresh_clipboard()
        if not self.can_edit():return "break"
        # Measure peak motion in key pitches. A swipe that returns to its start
        # must not become a tap. Preserve the original key on slight letter drift.
        travel=max((hypot(x-points[0][0],y-points[0][1]) for x,y in points),default=0)
        gutter=_letter_gutter(self.key_chars,event.x_root,event.y_root) if target is None else ()
        letters=self.key_chars[pressed].isalpha() and (gutter or self.key_chars.get(target,"").isalpha())
        if (pressed is target and travel<.48) or (letters and travel<.18):
            self.put(self.key_chars[pressed])
        elif letters:
            # A finger lifted between letters can otherwise select the adjacent
            # word. Anchor only to a bordering letter actually crossed.
            if trace[-1] in gutter and trace[-1] in self.gesture_decoder.centers:
                points[-1]=self.gesture_decoder.centers[trace[-1]]
            ranked=self.gesture_decoder.rank(points,self.gesture_language)
            words=[w for w,g in ranked]
            if not words:
                self.show_options(["".join(trace)],"swipe")
            else:
                self.show_options(words,"swipe")
                if ranked[0][1]<=.72:
                    self.commit_swipe(words[0])
            if self.options:
                self.selection=(-1,0)
                self.highlight()
        return "break"

    def commit_swipe(self,word):
        # Keep alternatives anchored to this exact draft/cursor; never replace stale text.
        if self.entry.selection_present():
            start=self.entry.index("sel.first")
            self.entry.delete("sel.first","sel.last")
            self.entry.icursor(start)
        start=self.entry.index("insert")
        previous=self.entry.get()[:start]
        prefix=" " if previous and previous[-1].isalnum() else ""
        inserted=prefix+(word[:1].upper()+word[1:] if self.shift else word)+" "
        self.entry.insert("insert",inserted)
        if self.shift:self.toggle_shift()
        end=self.entry.index("insert")
        self.replacement=(self.entry.get(),start,end,prefix,inserted)
        self.entry.focus_set()

    def choose_word(self,index):
        if not self.can_edit() or not 0<=index<len(self.options):
            return
        word=self.options[index]
        if self.option_mode=="swipe":
            if self.replacement is not None:
                snapshot,start,end,prefix,inserted=self.replacement
                if self.entry.get()!=snapshot or self.entry.index("insert")!=end or self.entry.selection_present():
                    self.clear_options()
                    return
                self.entry.delete(start,end)
                self.entry.icursor(start)
                self.entry.insert("insert",prefix+(word[:1].upper()+word[1:] if inserted[len(prefix):len(prefix)+1].isupper() else word)+" ")
                self.replacement=(self.entry.get(),start,self.entry.index("insert"),prefix,self.entry.get()[start:self.entry.index("insert")])
                self.entry.focus_set()
                return
            self.commit_swipe(word)
            return
        pos=self.entry.index("insert")
        previous=self.entry.get()[:pos]
        if self.option_mode=="prefix" and not self.entry.selection_present():
            import re
            match=re.search(r"[^\W\d_]+$",previous)
            if match:
                self.entry.delete(match.start(),pos)
                self.entry.icursor(match.start())
                previous=self.entry.get()[:match.start()]
        prefix=" " if previous and previous[-1].isalnum() and not self.entry.selection_present() else ""
        self.put(prefix+word+" ")
        self.clear_options()

    def show_options(self,words,mode):
        self.replacement=None
        self.options=list(words)
        self.option_mode=mode
        for i,button in enumerate(self.suggestions):
            button.configure(text=self.options[i] if i<len(self.options) else "—",
                             state="normal" if i<len(self.options) else "disabled")
        if not self.options and self.selection[0]<0:
            self.selection=(0,0)
        self.highlight()

    def refresh_predictions(self):
        if self.window is None or not self.can_edit() or self.dragging:
            return
        import re
        pos=self.entry.index("insert")
        match=re.search(r"[^\W\d_]+$",self.entry.get()[:pos])
        prefix=match.group() if match else ""
        words=self.gesture_decoder.prefix(prefix,self.gesture_language) if self.gesture_decoder is not None else prefix_candidates(prefix)
        self.show_options(words,"prefix")

    def select_all(self):
        if self.can_edit():
            self.entry.selection_range(0,"end")
            self.entry.icursor("end")

    def clipboard_text(self):
        import tkinter as tk
        try:
            return self.root.clipboard_get()
        except tk.TclError:
            return ""

    def refresh_clipboard(self):
        if self.clipboard_preview is None or self.window is None:
            return
        if self.clipboard_visible:
            value=" ".join(self.clipboard_text().split())
            self.clipboard_preview.configure(text="Clipboard: "+(value[:55]+("…" if len(value)>55 else "") if value else "(empty)"))
        else:
            self.clipboard_preview.configure(text=CONTROLLER_HINT)

    def poll_clipboard(self):
        self.clipboard_timer=None
        if self.window is not None:
            if self.clipboard_visible and not self.dragging and self.root.focus_get() is not None:
                self.refresh_clipboard()
            self.clipboard_timer=self.root.after(750,self.poll_clipboard)

    def toggle_clipboard(self):
        self.clipboard_visible=not self.clipboard_visible
        self.refresh_clipboard()

    def copy(self):
        if not self.can_edit() or not self.entry.selection_present():
            return False
        import tkinter as tk
        value=self.entry.get()[self.entry.index("sel.first"):self.entry.index("sel.last")]
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(value)
        except tk.TclError:
            return False
        self.refresh_clipboard()
        return True

    def cut(self):
        if self.copy():
            self.entry.delete("sel.first","sel.last")
            self.refresh_predictions()

    def paste(self):
        if not self.can_edit():
            return
        value=self.clipboard_text()
        if not value:
            return
        # The composer is single-line; never execute a pasted command.
        # Preserve case and punctuation; flatten line breaks into spaces.
        value=value.replace("\r\n"," ").replace("\r"," ").replace("\n"," ")
        if self.entry.selection_present():
            self.entry.delete("sel.first","sel.last")
        self.entry.insert("insert",value)
        self.refresh_predictions()
        self.refresh_clipboard()

    def move_cursor(self,delta):
        if not self.can_edit():
            return
        if self.entry.selection_present():
            pos=self.entry.index("sel.first" if delta<0 else "sel.last")
            self.entry.selection_clear()
        else:
            pos=max(0,min(len(self.entry.get()),self.entry.index("insert")+delta))
        self.entry.icursor(pos)
        self.refresh_predictions()

    def clear_options(self):
        self.replacement=None
        self.options=[]
        for button in self.suggestions:
            button.configure(text="—",state="disabled")
        if self.selection[0]<0:
            self.selection=(0,0)
        self.highlight()

    def select_key(self,key):
        for i,row in enumerate(self.rows):
            if key in row:
                self.selection=(i,row.index(key))
                self.highlight()
                break

    def highlight(self):
        # All buttons are created with the normal style. Only the old and new
        # selected widgets need a style change; avoid a full redraw on every tap.
        r,c=self.selection
        row=self.suggestions if r==-1 else self.rows[r] if 0<=r<len(self.rows) else ()
        key=row[c] if 0<=c<len(row) else None
        old=self._highlighted_key
        if old is key:
            return
        if old is not None:
            old.configure(style="TouchKey.TButton")
        if key is not None:
            key.configure(style="SelectedTouchKey.TButton")
        self._highlighted_key=key

    def navigate(self,action):
        if not self.can_edit() or self.window is None or self.dragging:
            return
        r,c=self.selection
        if action=="hide": self.hide(); return
        if action=="backspace": self.backspace(); return
        if action=="space": self.put(" "); return
        if action=="shift": self.toggle_shift(); return
        if action=="cursor_left": self.move_cursor(-1); return
        if action=="cursor_right": self.move_cursor(1); return
        row=self.suggestions[:len(self.options)] if r<0 else self.rows[r]
        if action=="select":
            if row: row[min(c,len(row)-1)].invoke()
            return
        if action in ("left","right"):
            if row: c=(c+(-1 if action=="left" else 1))%len(row)
        elif action in ("up","down"):
            target=r+(-1 if action=="up" else 1)
            r=max(-1 if self.options else 0,min(len(self.rows)-1,target))
            row=self.suggestions[:len(self.options)] if r<0 else self.rows[r]
            c=min(c,len(row)-1)
        self.selection=(r,c)
        self.highlight()

    def poll_controller(self):
        self.controller_timer=None
        if self.window is None or not self.controller:
            return
        try:
            states=self.controller()
            if not states or not keyboard_has_focus(self.root,self.window) or not self.can_edit():
                self.previous_masks={}
            else:
                self.previous_masks,actions=controller_edges(states,self.previous_masks)
                for action in actions:
                    if self.window is None: break
                    self.navigate(action)
        finally:
            if self.window is not None:
                self.controller_timer=self.root.after(65,self.poll_controller)

    def hide(self):
        self.cancel_pointer()
        if self.native_touch is not None:
            self.native_touch.close()
            self.native_touch=None
        if self.clipboard_timer is not None:
            self.root.after_cancel(self.clipboard_timer)
            self.clipboard_timer=None
        if self.controller_timer is not None:
            self.root.after_cancel(self.controller_timer)
            self.controller_timer=None
        if self.window is not None:
            win,self.window=self.window,None
            focused=self.root.focus_get()
            restore=focused is not None and focused.winfo_toplevel() is win
            win.destroy()
            if restore:self.entry.focus_set()
            if self.on_visibility:
                self.on_visibility(False)
        self._highlighted_key=None
        self.letters=[]
        self.rows=[]
        self.suggestions=[]
        self.key_chars={}
        self.options=[]
        self.clipboard_preview=None
        self.gesture_preview=None
        self.replacement=None
        self.clipboard_visible=False
        self.trace=[]
        self.dragging=False
        self.previous_masks={}
        self.auto_opened=False

    def handle_external_keyboard(self,connected):
        # Automatic overlays may yield to a detected physical keyboard;
        # an explicit manual overlay stays open. Never interrupt a live gesture.
        if connected and self.window is not None and self.auto_opened and not self.dragging:
            self.hide()
            return True
        return False

    def toggle(self):
        if self.window is None:
            self.show()
        else:
            self.hide()

    def toggle_shift(self):
        self.shift=not self.shift
        for button,char in self.letters:
            button.configure(text=char.upper() if self.shift else char)

    def put(self,char):
        if not self.can_edit():
            return
        if self.entry.selection_present():
            self.entry.delete("sel.first","sel.last")
        # Remove only an immediately preceding auto-inserted swipe space.
        # A deliberate typed space or a changed draft must remain untouched.
        if char in ".,?!;:" and self.replacement is not None:
            snapshot,start,end,prefix,inserted=self.replacement
            if self.entry.get()==snapshot and self.entry.index("insert")==end and inserted.endswith(" "):
                self.entry.delete(end-1,end)
        self.entry.insert("insert",char.upper() if self.shift else char)
        self.entry.focus_set()
        if self.shift:
            self.toggle_shift()
        self.refresh_predictions()

    def backspace(self):
        if not self.can_edit():
            return
        if self.entry.selection_present():
            self.entry.delete("sel.first","sel.last")
        else:
            i=self.entry.index("insert")
            if i:
                self.entry.delete(i-1,i)
        self.refresh_predictions()
