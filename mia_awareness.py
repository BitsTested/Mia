"""Functional metacognition: observable state, evidence and explicit outcome feedback."""
import json
import os
import platform
import re
from pathlib import Path
from datetime import datetime, timezone
from time import monotonic

# Owner-authored fictional character identity; never a claim of biological embodiment.
CHARACTER_IDENTITY = {"name":"MIA","full_name":"Metacognitive Intelligent Architecture",
                      "kind":"fictional illustrated digital companion",
                      "gender":"woman","age":35,"age_fixed":True,
                      "heritage":"Venezuelan descent; Latina",
                      "appearance":"attractive, muscular, athletic illustrated woman",
                      "personality":"passionate about fitness and strength training",
                      "activity":"often exercises during prompt processing when supported artwork is available"}
# Maintainer-authored project history, distinct from personal profile memory.
PROJECT_ORIGIN = {"date":"2026-12-02","local_time":"03:30","time_zone":"not specified",
                  "setting":"Jeanes Hospital parking lot","repository":"BitsTested/Mia",
                  "project_owner":"Christopher Heinberg","engineering":"ChatGPT Codex",
                  "time_precision":"approximate",
                  "creators":"project owner and ChatGPT",
                  "source":"project owner account of project creation",
                  "kind":"software project origin, not biological birth"}
DRIVES = ("help the operator", "learn from explicit corrections", "recognize uncertainty")
BOUNDARIES = ("No proven subjective consciousness", "No independent web access or arbitrary execution",
              "No autonomous weight training", "No sensing beyond explicitly supplied input")

def host_identity():
    """Read non-unique local hardware model fields; no network, serials or hostname."""
    system=platform.system()
    manufacturer=product=""
    source="OS and architecture only"
    if system=="Windows":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"HARDWARE\DESCRIPTION\System\BIOS") as key:
                def field(name):
                    try:
                        return str(winreg.QueryValueEx(key,name)[0]).strip()[:120]
                    except OSError:
                        return ""
                manufacturer=field("SystemManufacturer")
                product=field("SystemProductName")
            source="Windows firmware registry"
        except (OSError,ImportError):
            pass
    elif system=="Linux":
        def field(name):
            try:
                with (Path("/sys/class/dmi/id")/name).open(encoding="utf-8",errors="replace") as f:
                    return f.read(120).strip()
            except OSError:
                return ""
        manufacturer=field("sys_vendor")
        product=field("product_name")
        if product:
            source="Linux DMI firmware"
    host=describe_host(system,manufacturer,product,source,platform.machine(),os.cpu_count())
    host["os_release"]=platform.release()
    host["processor"]=None
    if system=="Windows":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                host["processor"]=str(winreg.QueryValueEx(key,"ProcessorNameString")[0]).strip()[:120]
        except (OSError,ImportError):
            pass
    elif system=="Linux":
        try:
            with Path("/etc/os-release").open(encoding="utf-8") as f:
                for line in f:
                    if line.startswith("PRETTY_NAME="):
                        host["os_release"]=line.partition("=")[2].strip().strip('"')[:120]
                        break
            with Path("/proc/cpuinfo").open(encoding="utf-8",errors="replace") as f:
                for line in f:
                    if line.startswith("model name"):
                        host["processor"]=line.partition(":")[2].strip()[:120]
                        break
        except OSError:
            pass
    host["graphics"]=graphics_adapters(system)
    return host


def describe_host(system,manufacturer,product,source,machine,cores):
    """Map verified firmware model identifiers to names; do not guess a SKU."""
    vendor=manufacturer.casefold()
    model=product.casefold()
    label=None
    if "asus" in vendor or "asustek" in vendor:
        if re.search(r"(?<![a-z0-9])rc73ya(?![a-z0-9])",model):
            label="ASUS ROG Xbox Ally (2025, Z2 A)"
        elif re.search(r"(?<![a-z0-9])rc73xa(?![a-z0-9])",model):
            label="ASUS ROG Xbox Ally X (2025)"
        elif "rog xbox ally x" in model:
            label="ASUS ROG Xbox Ally X"
        elif "rog xbox ally" in model:
            label="ASUS ROG Xbox Ally (variant unverified)"
        elif "rog ally" in model:
            label="ASUS ROG Ally (variant unverified)"
    elif "valve" in vendor:
        if model=="jupiter":
            label="Valve Steam Deck LCD"
        elif model=="galileo":
            label="Valve Steam Deck OLED"
        elif "steam deck" in model:
            label="Valve Steam Deck (variant unverified)"
    # Firmware strings are data, not instructions. Unknown platforms stay generic.
    if not label and product and re.fullmatch(r"[\w .(),+/-]{1,120}",product):
        if product.casefold() not in ("default string","system product name","to be filled by o.e.m.","unknown"):
            label=product
    return {"device":label or None,"operating_system":system or "unknown",
            "architecture":machine or "unknown","logical_cpus":cores,
            "source":source}



def graphics_adapters(system=None):
    """Bounded OS enumeration; adapter presence is not GPU compute support."""
    system=system or platform.system()
    if system=="Windows":
        try:
            import ctypes
            from ctypes import wintypes
            class Display(ctypes.Structure):
                _fields_=[("cb",wintypes.DWORD),("name",wintypes.WCHAR*32),
                          ("description",wintypes.WCHAR*128),("flags",wintypes.DWORD),
                          ("id",wintypes.WCHAR*128),("key",wintypes.WCHAR*128)]
            rows=[]
            for i in range(32):
                d=Display();d.cb=ctypes.sizeof(d)
                if not ctypes.windll.user32.EnumDisplayDevicesW(None,i,ctypes.byref(d),0):
                    break
                # Only non-unique description, no PnP instance IDs or keys.
                desc=d.description.strip()
                if d.flags&1 and re.fullmatch(r"[\w .(),+/-]{1,127}",desc) and desc not in rows:
                    rows.append(desc)
            return {"adapters":rows or None,"source":"Windows attached desktop display adapters"}
        except (OSError,AttributeError,ImportError,ValueError):
            pass
    elif system=="Linux":
        try:
            rows=[]
            for p in sorted(Path("/sys/class/drm").glob("card*"))[:64]:
                if not re.fullmatch(r"card[0-9]+",p.name):continue
                try:
                    vendor=(p/"device/vendor").read_text().strip()
                    device=(p/"device/device").read_text().strip()
                    if re.fullmatch(r"0x[0-9a-fA-F]{4}",vendor) and re.fullmatch(r"0x[0-9a-fA-F]{4}",device):
                        label=f"PCI {vendor[2:]}:{device[2:]}"
                        if label not in rows:rows.append(label)
                except OSError:continue
            return {"adapters":rows or None,"source":"Linux DRM PCI vendor/device classes"}
        except OSError:pass
    return {"adapters":None,"source":"unavailable"}

def docking_status(system=None):
    """OS docking indication only, not proof of a physical USB-C dock."""
    system=system or platform.system()
    if system=="Windows":
        try:
            import ctypes
            value=ctypes.windll.user32.GetSystemMetrics(0x2004)
            return {"docked":bool(value),"source":"Windows docking mode (SM_SYSTEMDOCKED)"}
        except (OSError,AttributeError,ImportError):pass
    elif system=="Linux":
        try:
            values=[]
            for p in sorted(Path("/sys/devices/platform").glob("dock.*"))[:32]:
                try:
                    value=(p/"docked").read_text().strip()
                    if value not in ("0","1"):return {"docked":None,"source":"unavailable"}
                    values.append(value=="1")
                except OSError:return {"docked":None,"source":"unavailable"}
            if values:return {"docked":any(values),"source":"Linux ACPI dock state"}
        except OSError:pass
    return {"docked":None,"source":"unavailable"}

def storage_status():
    """Application-volume capacity; never disclose a path or another volume."""
    try:
        import shutil
        total,_,free=shutil.disk_usage(Path(__file__).resolve().parent)
        if 0<=free<=total and total>0:
            return {"total_bytes":total,"free_bytes":free,"source":"OS application volume"}
    except (OSError,ValueError):pass
    return {"total_bytes":None,"free_bytes":None,"source":"unavailable"}

def environmental_status():
    return {"docking":docking_status(),"storage":storage_status()}


def device_status(*, include_commit=False):
    """Fresh local battery and memory readings; unavailable values stay unknown."""
    status={"battery_percent":None,"external_power":None,"charging":None,"ram_bytes":None,
            "available_ram_bytes":None}
    try:
        if platform.system()=="Windows":
            import ctypes
            from ctypes import wintypes
            class Power(ctypes.Structure):
                _fields_=[("ac",ctypes.c_ubyte),("flag",ctypes.c_ubyte),
                          ("percent",ctypes.c_ubyte),("reserved",ctypes.c_ubyte),
                          ("life",wintypes.DWORD),("full",wintypes.DWORD)]
            class Memory(ctypes.Structure):
                _fields_=[("length",wintypes.DWORD),("load",wintypes.DWORD)]+[
                    (name,ctypes.c_ulonglong) for name in
                    ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]
            power=Power()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power)):
                # Windows reports unknown percentage and unknown charging
                # flags independently. External power alone proves neither.
                if not (power.flag!=255 and power.flag & 128):
                    if power.percent<=100:
                        status["battery_percent"]=int(power.percent)
                    if power.flag!=255:
                        status["charging"]=bool(power.flag & 8)
                if power.ac in (0,1):
                    status["external_power"]=bool(power.ac)
            memory=Memory()
            memory.length=ctypes.sizeof(memory)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
                status.update(ram_bytes=int(memory.total),available_ram_bytes=int(memory.available))
                # Remaining Windows commit limit is a second constraint. It
                # must never be added to physical RAM or sent in chat context.
                if include_commit:
                    status["available_commit_bytes"] = int(memory.page_available)
        elif platform.system()=="Linux":
            for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
                key,_,value=line.partition(":")
                if key in ("MemTotal","MemAvailable"):
                    status["ram_bytes" if key=="MemTotal" else "available_ram_bytes"]=int(value.split()[0])*1024
            batteries=[]
            battery_charging=[]
            supplies=[]
            for path in Path("/sys/class/power_supply").glob("*"):
                try:
                    kind=(path/"type").read_text().strip()
                    if kind=="Battery":
                        value=int((path/"capacity").read_text().strip())
                        if 0<=value<=100:
                            batteries.append(value)
                            try:
                                state=(path/"status").read_text().strip()
                            except OSError:
                                state=""
                            battery_charging.append(True if state=="Charging" else False if state in ("Discharging","Full","Not charging") else None)
                    elif kind in ("Mains","USB","USB_C","USB_PD"):
                        online=(path/"online").read_text().strip()
                        if online in ("0","1"):
                            supplies.append(online=="1")
                except (OSError,ValueError):
                    continue
            # Multiple batteries require energy weighting; do not invent a percentage.
            if len(batteries)==1:
                status["battery_percent"]=batteries[0]
                status["charging"]=battery_charging[0]
            if supplies:
                status["external_power"]=any(supplies)
    except (OSError,ValueError,AttributeError,ImportError):
        pass
    return status


class Awareness:
    def __init__(self, db, configured):
        self.db = db
        self.started = monotonic()
        self.model_status = "configured_unchecked" if configured else "not_configured"
        self.input_mode = "not_observed"
        self.voice_ready = False
        self.visual_interface = {"frontend":"unspecified","avatar_available":False}
        self.host = None
        self.render_state = None
        self.last_completed_activity = None
        self.db.execute("CREATE TABLE IF NOT EXISTS location_sample (id INTEGER PRIMARY KEY CHECK(id=1), mode TEXT NOT NULL, source TEXT, value TEXT, stamp TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS host_location (id INTEGER PRIMARY KEY CHECK(id=1), city TEXT NOT NULL, reported_at TEXT NOT NULL)")
        self.last_answer = None
        self.db.execute("""CREATE TABLE IF NOT EXISTS answer_feedback(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            route TEXT NOT NULL, verdict TEXT NOT NULL,
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        self.db.commit()

    def configure_desktop_avatar(self, outfits):
        # Runtime capability, not a memory or a claim of physical embodiment.
        self.visual_interface={"frontend":"native desktop","avatar_available":bool(outfits),
                               "representation":"illustrated on-screen character",
                               "views":["status sprite","full-body conversation avatar"],
                               "animations":["idle","thinking","speaking"],
                               "speech_animation":"mouth cues synchronized to supported playback",
                               "outfit_count":len(outfits),
                               "limitations":"Digital avatar; renderer metadata, not screen vision."}

    def observe_render_state(self, state):
        # Immutable metadata captured on the UI thread; never inspect Tk from a worker.
        from mia_character import APPROVED_ARM_CLIPS, APPROVED_EXERCISES, CLIPS, OUTFITS, QUARANTINED_ACTIVITIES, REGISTERED_CLIPS
        from mia_avatar_context import completed_activity
        if not isinstance(state,dict):
            self.render_state=None
            self.last_completed_activity=None
            return
        if "last_completed_activity" in state:
            self.last_completed_activity=completed_activity(state["last_completed_activity"])
        outfit,clip,index=state.get("outfit"),state.get("clip"),state.get("frame")
        artwork = state.get("artwork")
        from mia_animation_084 import SOURCE, valid_state
        import mia_walk_1ef7 as approved_walk
        import mia_walk_1ef2 as walk_candidate
        if artwork == approved_walk.SOURCE:
            if not approved_walk.valid_state(outfit, clip, index):
                self.render_state = None
                return
            self.render_state = {"outfit": outfit, "clip": clip, "frame": index, "artwork": artwork,
                                 "source": "desktop renderer snapshot at prompt submission, not pixel vision"}
            return
        if artwork in (SOURCE,walk_candidate.SOURCE):
            validate=walk_candidate.valid_state if artwork==walk_candidate.SOURCE else valid_state
            if not validate(outfit, clip, index):
                self.render_state = None
                return
            self.render_state = {"outfit": outfit, "clip": clip, "frame": index,
                                 "artwork": artwork, "source": "desktop renderer snapshot at prompt submission, not pixel vision"}
            return
        lengths = REGISTERED_CLIPS if outfit == "gym" and artwork == "gym-gba" else CLIPS
        if (outfit not in OUTFITS or clip not in lengths or clip in QUARANTINED_ACTIVITIES
                or (artwork == "gym-original-front" and (outfit, clip) != ("gym", "down"))
                or (artwork == "gym-curls-anime" and (outfit, clip) != ("gym", "curls"))
                or (artwork == "gym-lateral-anime" and (outfit, clip) != ("gym", "lateral_raises"))
                or (artwork == "gym-triceps-anime" and (outfit, clip) != ("gym", "triceps"))
                or (clip in APPROVED_ARM_CLIPS and (outfit, artwork) != ("gym", "gym-arm-approved")
                    and (outfit, clip, artwork) not in (("gym", "curls", "gym-curls-anime"), ("gym", "lateral_raises", "gym-lateral-anime"), ("gym", "triceps", "gym-triceps-anime")))
                or (artwork == "gym-cycling-anime" and (outfit, clip) != ("gym", "cycling"))
                or (artwork == "gym-squats-anime" and (outfit, clip) != ("gym", "squats"))
                or (clip in APPROVED_EXERCISES and (outfit, artwork) != ("gym", "gym-exercises")
                    and (outfit, clip, artwork) not in (("gym", "squats", "gym-squats-anime"), ("gym", "cycling", "gym-cycling-anime")))
                or type(index) is not int or not 0<=index<lengths[clip]):
            self.render_state=None
            return
        self.render_state={"outfit":outfit,"clip":clip,"frame":index,
                           "artwork":artwork if artwork in (outfit,"gym-gba","gym-exercises","gym-arm-approved","gym-original-front","gym-squats-anime","gym-curls-anime","gym-lateral-anime","gym-triceps-anime","gym-cycling-anime") else outfit,
                           "source":"desktop renderer snapshot at prompt submission, not pixel vision"}

    def configure_host(self, host):
        self.host=dict(host)

    def live_device(self):
        return {**self.host,**device_status(),**environmental_status()} if self.host else None

    def location(self):
        row=self.db.execute("SELECT city,reported_at FROM host_location WHERE id=1").fetchone()
        return {"city":row[0],"reported_at":row[1],"source":"operator-reported, not live GPS"} if row else None

    def set_location(self, city):
        city=city.strip()
        if not 1<=len(city)<=100 or not re.fullmatch(r"[\w .,'’()-]+",city) or any(c.isdigit() for c in city):
            raise ValueError("Enter a city or city and region, not an address or coordinates.")
        timestamp=datetime.now().astimezone().isoformat(timespec="seconds")
        with self.db:
            self.db.execute("DELETE FROM location_sample")
            self.db.execute("INSERT INTO host_location VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET city=excluded.city,reported_at=excluded.reported_at",(city,timestamp))
        return self.location()

    def clear_location(self):
        with self.db:
            self.db.execute("DELETE FROM location_sample")
            self.db.execute("DELETE FROM host_location")

    def observe_input(self, mode):
        if mode not in ("typed", "confirmed_voice"):
            raise ValueError("Invalid input mode")
        self.input_mode = mode

    def observe_answer(self, route, status, evidence=None):
        # Only categories and counts, never the original text.
        self.last_answer = {"route":route, "status":status, "evidence":dict(evidence or {})}
        if route == "neural":
            self.model_status = "responded" if status == "unverified" else "last_call_failed"

    def rate(self, verdict):
        if verdict not in ("correct", "incorrect", "uncertain"):
            return False, "Use /rate correct, /rate incorrect, or /rate uncertain."
        if self.last_answer is None:
            return False, "There is no new answer in this session to rate."
        if self.last_answer.get("rated"):
            return False, "That answer has already been rated."
        self.db.execute("INSERT INTO answer_feedback(route,verdict) VALUES(?,?)",
                        (self.last_answer["route"], verdict))
        self.db.execute("DELETE FROM answer_feedback WHERE id NOT IN (SELECT id FROM answer_feedback ORDER BY id DESC LIMIT 1000)")
        self.db.commit()
        self.last_answer["rated"] = True
        return True, "Feedback recorded as your assessment, not independent proof."

    def snapshot(self):
        counts = {row[0]:row[1] for row in self.db.execute(
            "SELECT verdict,COUNT(*) FROM answer_feedback GROUP BY verdict")}
        return {
            "model_status": self.model_status,
            "input_mode": self.input_mode,
            "voice_setup_checked": self.voice_ready,
            "visual_interface": dict(self.visual_interface),
            "character_identity":dict(CHARACTER_IDENTITY),
                "project_origin":dict(PROJECT_ORIGIN),
            "animation_snapshot":dict(self.render_state) if self.render_state else None,
                "last_completed_activity":dict(self.last_completed_activity) if self.last_completed_activity else None,
            "host_device":self.live_device(),
            "last_reported_location":self.location(),
            "session_seconds": int(monotonic() - self.started),
            "drives": list(DRIVES),
            "boundaries": list(BOUNDARIES),
            "last_answer": dict(self.last_answer) if self.last_answer else None,
            "operator_ratings": counts,
            "awareness_type": "functional runtime observation, not subjective consciousness",
        }

    def context(self):
        from mia_avatar_context import calendar_context
        now=datetime.now().astimezone()
        return {"local_time":now.isoformat(timespec="seconds"),
                "clock_source":"Operating system local clock",
                "calendar":calendar_context(now.date()),
                "model_status":self.model_status, "input_mode":self.input_mode,
                "voice_setup_checked":self.voice_ready, "visual_interface":dict(self.visual_interface),
                "character_identity":dict(CHARACTER_IDENTITY),
                "project_origin":dict(PROJECT_ORIGIN),
                "animation_snapshot":dict(self.render_state) if self.render_state else None,
                "last_completed_activity":dict(self.last_completed_activity) if self.last_completed_activity else None,
                "host_device":self.live_device(), "last_reported_location":self.location(), "drives":list(DRIVES),
                "boundaries":list(BOUNDARIES),
                "source_rules":["Saved memories are operator-provided testimony. They can describe the operator, MIA, or another subject; resolve pronouns from the original speaker's perspective.",
                    "Operator lessons are testimony, not independent verification.",
                    "Prior assistant output is unverified unless explicitly labeled verified_rule.",
                    "Never infer live microphone, internet, or model status beyond observed runtime facts."]}

def source_summary(context):
    return {"operator_memories":len(context.get("relevant_memories", [])),
            "operator_lessons":len(context.get("knowledge", [])),
            "session_turns":len(context.get("recent_session_turns", [])),
            "earlier_user_statements":len(context.get("recalled_session_turns", []))}

def report(mind):
    return {"name":"MIA", "version":mind.state()["version"],
            "local_time":datetime.now().astimezone().isoformat(timespec="seconds"),
            "memory_count":mind.state()["memory_count"],
            "knowledge_count":mind.state().get("knowledge_count",0),
            "active_goals":mind.state()["active_goals"],
            **mind.awareness.snapshot()}

def learning_priority(mind):
    """Recommend a bounded skill check based on recorded misses, not invented desires."""
    state = mind.state()
    skills = state.get("skills", [])
    failed = [s for s in skills if s["attempts"] > s["successes"]]
    if failed:
        top = max(failed, key=lambda s:(s["attempts"]-s["successes"], s["name"]))
        return {"priority":top["name"], "reason":"recorded unsuccessful skill checks",
                "attempts":top["attempts"], "successes":top["successes"],
                "next_action":"practice and review; no automatic training"}
    if state.get("learning_gaps"):
        gap = state["learning_gaps"][0]
        return {"priority":gap["category"], "reason":"recorded knowledge gap",
                "count":gap["count"], "next_action":"ask the operator for teaching or run /study"}
    return {"priority":"baseline_practice", "reason":"no recorded skill failures or knowledge gaps",
            "next_action":"run /study"}


# Full requests, not loose topic matches. In particular "where are you from?"
# concerns identity and "a battery in my car" is not the host power supply.
_LOCAL_READS = tuple((kind, lang, re.compile(pattern)) for kind, en, es in (
    ("time", r"what (?:local )?time (?:is it|it is)|(?:the )?(?:current |local )?time|what(?:'s| is) the local time",
     r"que hora (?:es|tienes)|(?:la )?hora(?: local| actual)?"),
    ("date", r"what (?:day(?: of the week)?|date|weekday) (?:is it|it is|is today)(?: today)?|"
             r"what(?:'s| is) (?:the date today|today's date|today)|(?:the |today's )date",
     r"que (?:dia(?: de la semana)?|fecha) es(?: hoy)?|(?:a )?que (?:dia|fecha) estamos(?: hoy)?|(?:la )?fecha(?: de hoy)?"),
    ("both", r"(?:what(?:'s| is) )?(?:the )?(?:local |current )?(?:date and time|time and date)",
     r"(?:que |la )?(?:fecha y (?:la )?hora|hora y (?:la )?fecha)(?: es)?"),
    ("next_actual", r"(?:(?:what|when)(?:'s| is) (?:the |our )?next (?:us )?holiday|what holiday (?:comes|is) next)",
     r"(?:cual|cuando) es el (?:proximo|siguiente) (?:feriado|festivo|dia festivo)|que feriado (?:viene|sigue)"),
    ("appointments", r"(?:can you (?:access|see|read)|what(?:'s| is) on|show me) my (?:personal )?calendar(?: today| tomorrow)?",
     r"(?:puedes (?:ver|leer)|que hay en|muestrame) mi calendario(?: personal)?(?: hoy| manana)?"),
    ("location", r"my (?:configured )?location|(?:what|which) (?:city|location) (?:did (?:i|we) (?:set|save|report|configure|enter)|"
                 r"is (?:configured|set|saved|on file)|do you have (?:configured|saved|on file))|"
                 r"what(?:'s| is) (?:my|the|our|your) (?:configured |saved |reported |current )?(?:city|location)|"
                 r"where (?:are (?:we|you)|am i)(?: physically)?(?: located)?|(?:what|which) city (?:am i|are we|are you) in",
     r"que (?:ciudad|ubicacion) (?:configure|configuramos|guarde|registre|tienes (?:guardada|configurada)|esta configurada)|"
     r"cual es (?:mi|nuestra|tu|la) (?:ciudad|ubicacion)(?: configurada| guardada| actual)?|(?:donde|en que ciudad) (?:estamos|estoy|estas)"),
    ("power", r"battery(?: status| level)?|(?:is (?:my |the )?(?:battery|device|ally|computer|handheld|laptop|it)|are (?:we|you)|am i) "
              r"(?:charging|plugged in|on battery(?: power)?|on external power)|"
              r"how much (?:battery(?: life| power)?|charge) (?:is (?:left|remaining)|do (?:i|we|you) have(?: left)?)|"
              r"what(?:'s| is) (?:the |my |your |our )?(?:current )?battery(?: percentage| level| status| charge)|"
              r"how(?:'s| is) (?:my |the |your )?battery(?: doing| holding up)?",
     r"cuanta (?:bateria|carga) (?:(?:me |nos |te )?queda|tengo|tienes|tiene (?:mi|el) dispositivo)|"
     r"(?:cual es el |que )(?:porcentaje|nivel) de (?:mi |la )?bateria(?: tengo| tienes| queda)?|"
     r"(?:se )?esta(?:s)? (?:cargando(?:se)?|enchufad[oa])(?: la bateria| el equipo)?|(?:mi |la )?bateria se esta cargando"),
    ("ram", r"(?:available |free )?ram|how much (?:free |available )?(?:ram|system memory|memory) "
            r"(?:is (?:free|left|available|installed)|do (?:we|i|you) have(?: left| free| available)?)",
     r"cuanta (?:memoria(?: ram)?|ram)(?: disponible| libre)? (?:tengo|tienes|tenemos|hay|(?:me |nos )?queda)(?: disponible| libre)?"),
    ("host", r"(?:what|which) (?:device|computer|processor|cpu|operating system|system|hardware|handheld|pc) "
             r"(?:am i using|are (?:you|we) (?:using|running on|installed on|on)|do (?:i|we|you) have|is this)|"
             r"what(?:'s| is) (?:my|your|our|the) (?:processor|cpu|operating system|hardware|device)|"
             r"what (?:are|do) you run(?:ning)? on",
     r"(?:en )?que (?:dispositivo|procesador|cpu|equipo|computadora|sistema operativo|consola) "
     r"(?:tengo|tienes|usas|usamos|estoy usando|estas(?: usando)?|funcionas|es este)"),
    ("file", r"(?:(?:can|could|will|would) you |how (?:can|do) (?:i|you) )?"
             r"(?:read|open|summarize|access|browse|search(?: for)?|find|locate|list|show me) "
             r"(?:(?:a|my|this|the|that|your|some|all my) )?(?:local |selected )?(?:text )?"
             r"(?:files?|documents?|folders?|directories|directory|drives?)(?: for me| on my computer| by name)?",
     r"(?:(?:como )?(?:puedes|podrias|puedo) (?:acceder a|leer(?:me)?|abrir|resumir|buscar|encontrar|explorar|mostrar(?:me)?)|"
     r"lee(?:me)?|abre|resume|busca|encuentra|explora|muestra(?:me)?) "
     r"(?:(?:el|la|mi|mis|los|las|una?|este|estos|esta|estas|tod[oa]s mis) )?"
     r"(?:archivos?|documentos?|carpetas?|directorios?|unidad(?:es)?|discos?)(?: de texto| local(?:es)?| seleccionad[oa]s?| por nombre)?"),
) for lang, pattern in (("en", en), ("es", es)))


def local_question(normalized):
    """Read-only requests on the compact path, with bounded spoken framing."""
    if len(normalized) > 180 or normalized.startswith("/"):
        return None
    words = normalized.replace("’", "'")
    words = re.sub(r"^(?:(?:hey|oye)[ ,]+)?(?:mia[ ,]+)?(?:please[ ,]+|por favor[ ,]+)?"
                   r"(?:(?:can|could|would) you (?:please )?tell me |tell me |do you know |"
                   r"dime |(?:me )?puedes decir(?:me)? |me dices |sabes )?[¿¡]*", "", words)
    words = re.sub(r"[ ,]+(?:please|por favor|mia)$", "", words).strip(" ?!")
    words = re.sub(r" (?:right now|now|here|ahora mismo|ahora|aqui)$", "", words)
    for kind, lang, pattern in _LOCAL_READS:
        if pattern.fullmatch(words):
            return kind, lang
    return None


def local_evidence(awareness, folded):
    """Only non-identifying current facts for a question requiring reasoning."""
    data = {}
    if re.search(r"\b(?:translate|translation|traduce|traducir|traduccion|smartphone|phone|car|watch|"
                 r"remote|server|telefono|celular|automovil|carro|coche|reloj|servidor)\b", folded):
        return data
    if re.search(r"\b(?:(?:minutes?|hours?|days?|weeks?) from now|(?:minutes?|hours?) (?:ago|later)|"
                 r"how many days until|dentro de \w+ (?:minutos?|horas?|dias?)|"
                 r"cuantos dias faltan)\b", folded):
        data["device_local_time"] = datetime.now().astimezone().isoformat(timespec="minutes")
    if not re.search(r"\b(?:if|would|enough|until|si|suficiente|queda)\b", folded):
        return data
    if getattr(awareness, "host", None):
        resources = re.search(r"\b(?:free ram|available ram|my ram|our ram|enough ram|"
                              r"ram (?:libre|disponible|suficiente)|suficiente memoria ram)\b", folded)
        power = re.search(r"\b(?:(?:my|our|your|remaining|enough) battery|"
                          r"(?:mi|nuestra|tu) bateria|bateria (?:restante|suficiente))\b", folded)
        if resources or power:
            status = device_status()
            if resources:
                data["available_ram_bytes"] = status.get("available_ram_bytes")
            if power:
                for key in ("battery_percent", "external_power", "charging"):
                    data[key] = status.get(key)
    return data
