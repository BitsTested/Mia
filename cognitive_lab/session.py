"""Operator-side integration. One owner, owned engine and authorization domain per session."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import sqlite3
from threading import RLock
import time

from mia_mind import AnswerCancelled
from .control import Control
from .device import plan
from .engine import Completion
from .monitor import Monitor
from .speech import SpeechGate, avatar_cue
from .trial import respond
from .workspace import Workspace


class Session:
    def __init__(self, engine, ledger=None, *, clock=time.time, last_close=None):
        self._engine = engine
        self._ledger = ledger
        self._lock = RLock()
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="mia-lab")
        self.control = Control(clock=clock)
        self.monitor = Monitor(clock=clock, last_close=last_close)
        self._speech = SpeechGate()
        self.monitor.observe(mic_enabled=False, capture_verified=None)
        self._maintenance_allowed = False
        self.space = Workspace(phase2=True)
        self.phase = "idle"
        self.trace = deque(maxlen=32)
        self._generation = 0

    def grant(self, name, *, authorized=False):
        with self._lock:
            if name == "memory" and self._ledger is None:
                raise RuntimeError("No experimental store")
            self.control.grant(name, authorized=authorized)
            if name == "microphone":
                self._speech.enable(True)
                self.monitor.observe(mic_enabled=True,capture_verified=None)

    def revoke(self, name):
        with self._lock:
            self.control.revoke(name)
            if name == "microphone":
                self._speech.enable(False)
                self.monitor.observe(mic_enabled=False,capture_verified=None)
            if name in ("microphone","memory","observations"):
                self.reset()

    def reset(self):
        """Clear all transient evidence. Persistent removal requires separate operator action."""
        with self._lock:
            self.interrupt()
            self.space = Workspace(capacity=self.space.capacity, phase2=True)
            self.trace.clear()
            self.control.set_tone("neutral",authorized=True)

    def select(self, profile, readings):
        with self._lock:
            if self.control.inspect()["busy"] or self.control.stopped:
                raise RuntimeError("Select between requests")
            policy = plan(profile,readings)
            self.space.capacity = policy["workspace_bytes"]
            self._engine.profile = policy
            self.monitor.observe(low_ram=None if policy["headroom_bytes"] is None else
                                 policy["headroom_bytes"] < 3*1024**3)
            self._maintenance_allowed = policy["effective_profile"] != "reduced"
            return policy

    def reflect(self, readings, *, budget_ms=4):
        """Explicit host idle tick. A memory sample is required for every pass."""
        with self._lock:
            if (not self._maintenance_allowed or self.phase != "idle" or
                    plan("balanced",readings)["effective_profile"] == "reduced"):
                return False
        return self.control.maintain(idle=True,budget_ms=budget_ms)

    def preference(self, style, *, authorized=False, persist=False):
        with self._lock:
            if persist and not self.control.permitted("memory"):
                raise PermissionError("Memory is disabled")
            old = self.control.inspect()["style"]
            self.control.set_tone(style,authorized=authorized)
            if persist:
                try:
                    found = self._styles()
                    if len(found)>1:
                        raise ValueError("Resolve style conflict first")
                    if found:
                        self._ledger.correct(found[0]["id"],style,authorized=authorized)
                    else:
                        self._ledger.save(style, key="lab-delivery-style",category="preference",
                                          source="approved_preference",authorized=authorized)
                except Exception:
                    self.control.set_tone(old,authorized=True)
                    raise

    def _styles(self):
        return [r for r in self._ledger.records()
                if r["category"]=="preference" and r["key"]=="lab-delivery-style"]

    def recall_style(self):
        with self._lock:
            if not self.control.permitted("memory"):
                raise PermissionError("Memory is disabled")
            matches = self._styles()
            if len(matches)==1 and matches[0]["source"] in ("approved_preference","user_correction"):
                self.control.set_tone(matches[0]["text"],authorized=True)
                return True
            return False

    def begin_audio(self):
        with self._lock:
            if self.control.inspect()["busy"] or not self.control.permitted("microphone"):
                raise PermissionError("Capture unavailable")
            ticket = self._speech.begin()
            self.phase = "listening"
            return ticket

    def review(self, ticket, text, **evidence):
        with self._lock:
            try:
                draft = self._speech.review(ticket,text,**evidence)
            except (ValueError,TypeError):
                self.phase = "idle"
                raise
            self.monitor.observe(transcript_uncertain=draft.uncertain)
            self.phase = "review"
            return draft

    def confirm(self, ticket, text, *, approved=False):
        with self._lock:
            words = self._speech.confirm(ticket,text,approved=approved,previous=self.space.language)
            self.phase = "idle"
            return self._submit(words.text,words,())

    def submit(self, question, *, observations=()):
        with self._lock:
            if self.phase in ("listening","review"):
                raise RuntimeError("Close the pending transcript first")
            return self._submit(question,None,observations)

    def _submit(self, question, words, observations):
        use = []
        if self.control.permitted("memory"):
            use.append("memory")
        if words:
            use.append("microphone")
        if observations:
            use.append("observations")
            if (not isinstance(observations,tuple) or len(observations)>4 or
                    any(type(o) is not str or not 0<len(o)<=256 for o in observations)):
                raise ValueError("Only small, explicitly authorized observations")
        token = self.control.begin(resources=use)
        self._generation += 1
        self.phase = "thinking"
        generation = self._generation

        def rollback():
            with self._lock:
                if self.control.finish(token) and generation==self._generation:
                    self.phase = "idle"
        try:
            job = self._pool.submit(self._run,generation,token,question,words,observations,"memory" in use)
        except BaseException:
            rollback()
            raise
        job.add_done_callback(lambda item: rollback() if item.cancelled() else None)
        return job

    def _run(self, generation, token, question, words, observations, memory):
        pending = []
        result = None
        try:
            if not self.control.checkpoint(token):
                raise AnswerCancelled()
            owned = self._engine.owned()
            if not owned:
                self.monitor.observe(loaded_model=None,layers=None,gpu_active=None)
            elif hasattr(self._engine, "resident"):
                # The native slot lives with the verified process. A managed
                # runner can expire during idle time, so recheck on self-query.
                from .grounding import instruments
                from qa.architecture.wet_power import fold
                need = "loaded_model" in instruments(fold(question),{})
                self.monitor.observe(loaded_model=self._engine.resident(probe=need))
            self.monitor.observe(memory=memory,available=owned)
            try:
                result = respond(self._engine,self.space,self._ledger if memory else None,
                                 self.monitor,question,token,commit=pending.append,
                                 confidence=words.confidence if words is not None else None,
                                 goal=self.control.goal_context(question),tone=self.control.tone(),
                                 observations=observations)
            except sqlite3.Error:
                self.monitor.observe(memory=False)
                result = Completion("",{},"memory_inaccessible")
            with self._lock:
                if generation != self._generation or not self.control.checkpoint(token):
                    raise AnswerCancelled()
                if pending and not self.control.commit_if_active(token,pending[0]):
                    raise AnswerCancelled()
                if result.failure in ("runtime_unverified","unavailable","engine_crashed","missing_model"):
                    self.monitor.observe(available=False,loaded_model=None,layers=None,gpu_active=None)
                if "total_s" in result.metrics:
                    if result.metrics.get("calls"):
                        self.control.record("inference",result.metrics["total_s"],not result.failure)
                        mode = result.metrics["audit"].get("mode")
                        family = {"greeting":"greeting", "decision":"complex", "revision":"complex",
                                  "recall":"memory"}.get(mode,"ordinary")
                        self.control.record(family,result.metrics["total_s"],not result.failure)
                self.trace.append(dict(**result.metrics,failure=result.failure))
                return result
        finally:
            with self._lock:
                if hasattr(self._engine, "adapter"):
                    self._engine.adapter.observation = {}
                active = self.control.finish(token)
                if generation == self._generation:
                    self.phase = "failed" if active and (result is None or result.failure) else "idle"

    def cue(self):
        with self._lock:
            return avatar_cue(self.phase)

    def interrupt(self):
        with self._lock:
            self._generation += 1
            self.control.interrupt()
            self._speech.cancel()
            self.phase = "idle"

    def pause(self):
        with self._lock:
            self.control.pause()
            self.interrupt()

    def shutdown(self, *, wait=False):
        with self._lock:
            self.interrupt()
            self.control.shutdown()
            self._speech.enable(False)
            self.monitor.observe(mic_enabled=False,capture_verified=None,available=False,loaded_model=None)
            self.space = Workspace(phase2=True)
            self.trace.clear()
        self._pool.shutdown(wait=wait,cancel_futures=True)
