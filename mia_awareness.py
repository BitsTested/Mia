"""Functional metacognition: observable state, evidence and explicit outcome feedback."""
import json
import os
import platform
import re
from pathlib import Path
from datetime import datetime, timezone
from time import monotonic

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
    return describe_host(system,manufacturer,product,source,platform.machine(),os.cpu_count())


def describe_host(system,manufacturer,product,source,machine,cores):
    """Map verified firmware model identifiers to names; do not guess a SKU."""
    vendor=manufacturer.casefold()
    model=product.casefold()
    label=None
    if "asus" in vendor or "asustek" in vendor:
        if re.search(r"\brc73ya\b",model):
            label="ASUS ROG Xbox Ally (2025, Z2 A)"
        elif re.search(r"\brc73xa\b",model):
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


class Awareness:
    def __init__(self, db, configured):
        self.db = db
        self.started = monotonic()
        self.model_status = "configured_unchecked" if configured else "not_configured"
        self.input_mode = "not_observed"
        self.voice_ready = False
        self.visual_interface = {"frontend":"unspecified","avatar_available":False}
        self.host = None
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
                               "animations":["idle","thinking","speaking","wardrobe","exercise"],
                               "speech_animation":"mouth cues synchronized to supported playback",
                               "outfit_count":len(outfits),
                               "limitations":"Graphical representation; no physical body or ability to see the screen."}

    def configure_host(self, host):
        self.host=dict(host)

    def location(self):
        row=self.db.execute("SELECT city,reported_at FROM host_location WHERE id=1").fetchone()
        return {"city":row[0],"reported_at":row[1],"source":"operator-reported, not live GPS"} if row else None

    def set_location(self, city):
        city=city.strip()
        if not 1<=len(city)<=100 or not re.fullmatch(r"[\w .,'’()-]+",city) or any(c.isdigit() for c in city):
            raise ValueError("Enter a city or city and region, not an address or coordinates.")
        timestamp=datetime.now().astimezone().isoformat(timespec="seconds")
        with self.db:
            self.db.execute("INSERT INTO host_location VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET city=excluded.city,reported_at=excluded.reported_at",(city,timestamp))
        return self.location()

    def clear_location(self):
        with self.db:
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
            "host_device":dict(self.host) if self.host else None,
            "last_reported_location":self.location(),
            "session_seconds": int(monotonic() - self.started),
            "drives": list(DRIVES),
            "boundaries": list(BOUNDARIES),
            "last_answer": dict(self.last_answer) if self.last_answer else None,
            "operator_ratings": counts,
            "awareness_type": "functional runtime observation, not subjective consciousness",
        }

    def context(self):
        return {"local_time":datetime.now().astimezone().isoformat(timespec="seconds"),
                "clock_source":"Operating system local clock",
                "model_status":self.model_status, "input_mode":self.input_mode,
                "voice_setup_checked":self.voice_ready, "visual_interface":dict(self.visual_interface),
                "host_device":dict(self.host) if self.host else None, "last_reported_location":self.location(), "drives":list(DRIVES),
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
