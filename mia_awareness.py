"""Functional metacognition: observable state, evidence and explicit outcome feedback."""
import json
from datetime import datetime, timezone
from time import monotonic

DRIVES = ("help the operator", "learn from explicit corrections", "recognize uncertainty")
BOUNDARIES = ("No proven subjective consciousness", "No independent web access or arbitrary execution",
              "No autonomous weight training", "No sensing beyond explicitly supplied input")

class Awareness:
    def __init__(self, db, configured):
        self.db = db
        self.started = monotonic()
        self.model_status = "configured_unchecked" if configured else "not_configured"
        self.input_mode = "not_observed"
        self.voice_ready = False
        self.visual_interface = {"frontend":"unspecified","avatar_available":False}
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
                "voice_setup_checked":self.voice_ready, "visual_interface":dict(self.visual_interface), "drives":list(DRIVES),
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
