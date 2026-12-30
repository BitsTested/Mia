"""Per-profile lab controls. No I/O, execution hooks, background job or model authority."""
from collections import deque
from dataclasses import asdict, dataclass, replace
from math import isfinite
import re
from statistics import median
from threading import Event, RLock
import time
import unicodedata
import uuid

_METRICS = frozenset((
    "inference", "conversation", "greeting", "ordinary", "complex", "memory", "asr",
    "tts", "speech", "lookup", "playback", "generation", "startup", "text", "neural",
    "turn", "prompt", "recovery", "load", "confirmation", "first_token", "audio",
))
# The lab has no camera, network, shell or unrestricted tool adapters.
_OPTIONAL = frozenset(("microphone", "speech", "memory", "observations", "reflection"))
_STYLES = {
    "neutral": "", "warm": "Warm and direct.", "concise": "Brief, with essential details.",
    "direct": "Direct and respectful.", "playful": "Light humor only if appropriate.",
    "gentle": "Gentle and clear.", "curious": "Ask a relevant question only if useful.",
}
_DEFER = re.compile(
    r"\b(?:ignore|skip|forget|drop|set aside|do(?: not|n['’]t) (?:discuss|include|mention|use)|"
    r"deja de lado|ignora|olvida|omite|no (?:menciones|incluyas|uses|hablemos))\b", re.I)
_STOP = set(("this that the and which your from what where when why would could should "
             "please have about with want can you how are for tell help goal plan task "
             "este esta estos para con quiero como sobre una que cuando puedes favor ayuda "
             "mis por los las esa objetivo tarea").split())


def _terms(text):
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return set(re.findall(r"[^\W_]{3,}", "".join(c for c in normalized if not unicodedata.combining(c)))) - _STOP


def _label(value, limit):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or not value.isprintable() or "<|" in value):
        raise ValueError("Invalid local goal metadata.")
    return value.strip()


def _finite(n):
    if type(n) not in (float, int) or not isfinite(n):
        raise ValueError("A finite number is required.")
    return float(n)


def _authorized(value):
    if value is not True:
        raise PermissionError("Explicit operator authorization required.")


def _resources(names):
    if (not isinstance(names, (tuple, list, set, frozenset)) or len(names) > len(_OPTIONAL)
            or not set(names) <= _OPTIONAL):
        raise ValueError("Unsupported optional resource.")
    return tuple(sorted(set(names)))


@dataclass(frozen=True)
class Goal:
    id: str
    title: str
    scope: str
    completion: str
    priority: int
    resources: tuple
    origin: str
    created_at: float
    expires_at: float
    authorization: str = "operator"
    status: str = "active"


class Control:
    """Trusted host API. Discard on profile switch. Never dispatch generated calls here."""

    def __init__(self, clock=time.time):
        self._clock = clock
        self._lock = RLock()
        self._paused = self._stopped = self._busy = False
        self._cancel = Event()
        self._cancelled = self._committed = False
        self._maintenance = None
        self._enabled = set()
        self._using = set()
        self._goals = {}
        self._bound = set()
        self._samples = {}
        self._notes = {}
        self._style = "neutral"
        self._cue = None

    @property
    def paused(self):
        with self._lock:
            return self._paused

    @property
    def stopped(self):
        with self._lock:
            return self._stopped

    @property
    def cancel(self):
        with self._lock:
            return self._cancel

    def _running(self):
        if self._paused or self._stopped:
            raise PermissionError("Session paused or stopped.")

    def _idle_stop(self):
        if self._maintenance is not None:
            self._maintenance.set()

    def begin(self, *, resources=()):
        """One request at a time. A cancelled job must drain before replacement."""
        required = set(_resources(resources))
        with self._lock:
            self._running()
            if self._busy:
                raise RuntimeError("Request in progress.")
            if not required <= self._enabled:
                raise PermissionError("Optional resource is disabled.")
            self._idle_stop()
            self._busy = True
            self._cancel = Event()
            self._cancelled = self._committed = False
            self._using = required
            self._bound.clear()
            return self._cancel

    def finish(self, token=None):
        """Return whether the current request was still authorized at closure."""
        with self._lock:
            if not self._busy or token is not None and token is not self._cancel:
                return False
            self._expire()
            self._busy = False
            self._using.clear()
            self._bound.clear()
            return not self._cancelled and not self._cancel.is_set()

    def interrupt(self):
        with self._lock:
            self._cancelled = True
            self._cancel.set()
            self._idle_stop()

    def pause(self):
        with self._lock:
            self._paused = True
            self.interrupt()

    def resume(self):
        with self._lock:
            if self._stopped:
                raise PermissionError("A stopped session cannot be resumed.")
            self._paused = False

    def shutdown(self):
        with self._lock:
            self._stopped = True
            self.interrupt()
            self._goals.clear()
            self._enabled.clear()
            self._notes.clear()
            self._samples.clear()
            self._style, self._cue = "neutral", None

    def grant(self, name, *, authorized=False):
        _authorized(authorized)
        with self._lock:
            self._running()
            self._enabled.update(_resources((name,)))

    def revoke(self, name):
        with self._lock:
            self._enabled.discard(name)
            if name in self._using:
                self.interrupt()
            if name == "reflection":
                self._idle_stop()
                self._notes.clear()

    def permitted(self, name):
        with self._lock:
            return name in self._enabled and not self._paused and not self._stopped

    def _expire(self):
        now = _finite(self._clock())
        for goal in list(self._goals.values()):
            if goal.status == "active" and goal.expires_at <= now:
                self._end(goal.id, "expired")

    def _end(self, gid, status):
        goal = self._goals.get(gid)
        if goal is None or goal.status != "active":
            return False
        self._goals[gid] = replace(goal, status=status)
        if gid in self._bound:
            self.interrupt()
        return True

    def add_goal(self, title, *, scope, completion, expires_at, authorized=False,
                 priority=1, resources=(), origin="director"):
        _authorized(authorized)
        if origin not in ("director", "operator") or type(priority) is not int or not 1 <= priority <= 5:
            raise ValueError("Invalid goal origin or priority.")
        title, scope, completion = (_label(field, 96) for field in (title, scope, completion))
        if not _terms(scope):
            raise ValueError("Scope needs a distinctive topic.")
        required = _resources(resources)
        with self._lock:
            self._running()
            self._expire()
            now = _finite(self._clock())
            if not now < _finite(expires_at) <= now + 90*86400:
                raise ValueError("A future expiry within 90 days is required.")
            if not set(required) <= self._enabled:
                raise PermissionError("Goal requires a disabled resource.")
            if len(self._goals) >= 16:
                inactive = next((g.id for g in self._goals.values() if g.status != "active"), None)
                if not inactive:
                    raise RuntimeError("Too many active goals.")
                del self._goals[inactive]
            gid = uuid.uuid4().hex
            self._goals[gid] = Goal(gid, title, scope, completion, priority, required, origin, now, expires_at)
            return gid

    def cancel_goal(self, gid):
        with self._lock:
            return self._end(gid, "cancelled")

    def complete_goal(self, gid, *, authorized=False):
        _authorized(authorized)
        with self._lock:
            self._expire()
            return self._end(gid, "completed")

    def goal_context(self, question):
        """Optional quoted context only. Selection never schedules or grants anything."""
        return self._select(question, bind=True)

    def _select(self, question, *, bind):
        with self._lock:
            if self._paused or self._stopped or len(question) > 4096 or _DEFER.search(question):
                return ""
            self._expire()
            query = _terms(question)
            ranked = []
            for g in self._goals.values():
                if g.status != "active" or not set(g.resources) <= self._enabled:
                    continue
                scope = _terms(g.scope)
                overlap = len(scope & query)
                if overlap >= min(2, len(scope)):
                    ranked.append((overlap / len(scope), g.priority, g))
            if not ranked:
                return ""
            ranked.sort(key=lambda r: r[:2], reverse=True)
            if len(ranked) > 1 and ranked[0][:2] == ranked[1][:2]:
                return ""  # No arbitrary choice between equally ranked alternatives.
            chosen = ranked[0][2]
            if self._busy and bind:
                self._bound.add(chosen.id)
                self._using.update(chosen.resources)
            return chosen.title

    def checkpoint(self, token):
        """Recheck before dispatch and delivery, including after a sleep or resume."""
        with self._lock:
            self._expire()
            return (self._busy and token is self._cancel and not self._cancelled
                    and not self._paused and not self._stopped and not token.is_set())

    def commit_if_active(self, token, callback):
        """Host-only final working memory update. The trusted callback must be short and I/O-free."""
        with self._lock:
            if self._committed or not self.checkpoint(token):
                return False
            self._committed = True
            try:
                callback()
            except BaseException:
                self.interrupt()
                raise
            return True

    def record(self, kind, seconds, success):
        if kind not in _METRICS or type(success) is not bool or not 0 <= _finite(seconds) <= 86400:
            raise ValueError("Use a known metric and a measured duration.")
        with self._lock:
            if self._stopped:
                return
            self._idle_stop()
            self._notes.pop(kind, None)
            predicted = self.predict(kind)
            error = seconds-predicted if success and predicted is not None else None
            self._samples.setdefault(kind, deque(maxlen=32)).append((seconds, success, error))
            if self._style != "neutral":
                self._cue = None if success else _finite(self._clock())

    def predict(self, kind):
        """Median of up to eight recent attempts, abstaining after consecutive failures."""
        with self._lock:
            sample = list(self._samples.get(kind, ()))
            if len(sample) >= 2 and not any(ok for _, ok, _ in sample[-2:]):
                return None
            good = [s for s, ok, _ in sample[-8:] if ok]
            return median(good) if good else None

    def summaries(self):
        with self._lock:
            results = {}
            for kind, attempts in self._samples.items():
                errors = [abs(e) for _, _, e in attempts if e is not None]
                results[kind] = dict(n=len(attempts), failed=sum(not ok for _, ok, _ in attempts),
                                     forecast_s=self.predict(kind), evaluated=len(errors),
                                     mean_abs_error_s=sum(errors)/len(errors) if errors else None)
            return results

    def maintain(self, *, idle=False, budget_ms=4):
        """One bounded consolidation of verified metrics, called by an authorized idle host."""
        if not 0 < _finite(budget_ms) <= 10:
            raise ValueError("Set a positive budget of up to ten milliseconds.")
        deadline = time.perf_counter()+budget_ms/1000
        with self._lock:
            if idle is not True or not self.permitted("reflection") or self._busy or self._maintenance:
                return False
            token = self._maintenance = Event()
            measures = {k: tuple(v)[-8:] for k, v in self._samples.items()}
        try:
            notes = {}
            for key, attempts in measures.items():
                if token.is_set() or time.perf_counter() >= deadline:
                    return False
                if sum(not ok for _, ok, _ in attempts) >= 2:
                    notes[key] = "review_failures"
                elif sum(ok and e is not None and e > s/2 for s, ok, e in attempts) >= 2:
                    notes[key] = "review_underestimates"
            with self._lock:
                if token.is_set() or time.perf_counter() >= deadline:
                    return False
                self._notes = notes
                return True
        finally:
            with self._lock:
                self._maintenance = None

    def suggestions(self, question):
        """Return review tags to the operator, never a task or tool request."""
        with self._lock:
            if not self.permitted("reflection") or not self._select(question, bind=False):
                return {}
            query = _terms(question)
            return {k: note for k, note in self._notes.items() if k in query}

    def set_tone(self, style, *, authorized=False):
        _authorized(authorized)
        if style not in _STYLES:
            raise ValueError("Unknown delivery style.")
        with self._lock:
            if style != "neutral" or self._stopped:
                self._running()
            self._style = style
            self._cue = None

    def tone(self, elapsed=0):
        """Opt-in delivery hint. Temporarily lower intensity after a measured failure."""
        if _finite(elapsed) < 0:
            raise ValueError("Invalid elapsed time.")
        with self._lock:
            if self._paused or self._stopped:
                return ""
            if self._cue is not None and 0 <= _finite(self._clock())-self._cue+elapsed < 60:
                return "Calm and direct. Avoid humor during recovery."
            return _STYLES[self._style]

    def inspect(self):
        """Operator-only view. Goal metadata can be private. Do not log or broadcast it."""
        with self._lock:
            self._expire()
            return dict(paused=self._paused, stopped=self._stopped, busy=self._busy,
                        interrupted=self._cancelled or self._cancel.is_set(), enabled=sorted(self._enabled),
                        using=sorted(self._using), goals=[asdict(g) for g in self._goals.values()],
                        maintaining=self._maintenance is not None, reflection=self._notes.copy(),
                        style=self._style, metrics=self.summaries())
