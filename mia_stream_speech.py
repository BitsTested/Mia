"""Bounded speech preparation for a progressive desktop reply."""
import re
from threading import Event, Thread
from time import perf_counter

_BOUNDARY = re.compile(r'(?P<punct>[.!?])(?:["”’»\)\]]*)\s+')
_ABBREVIATIONS = frozenset(("mr", "mrs", "ms", "dr", "sr", "sra", "srta", "dra",
                            "st", "prof", "lic", "etc", "vs", "no", "ej", "p.ej"))
_STRUCTURED = re.compile(r'[`#*|]|(?:^|\n)\s*(?:[-+]|\d+[.)])\s')


def overlap_allowed(status):
    ram = status.get("available_ram_bytes")
    return status.get("external_power") is True and type(ram) is int and ram >= 6 * 1024**3


def battery_headroom(status):
    """Conservative experimental admission threshold, not a measured power limit."""
    ram=status.get("available_ram_bytes")
    battery=status.get("battery_percent")
    return (status.get("external_power") is False and type(ram) is int and ram>=6*1024**3
            and type(battery) is int and 40<=battery<=100)


def battery_overlap_allowed(status, host, report, options):
    """Fail closed without a known Z2 A, owned Vulkan runner and bounded threads."""
    return battery_headroom(status) and battery_runner_allowed(host,report,options)


def battery_runner_allowed(host, report, options):
    threads=options.get("num_thread")
    allocation=report.get("allocation") or {}
    gpu=allocation.get("gpu_bytes")
    return (host.get("device")=="ASUS ROG Xbox Ally (2025, Z2 A)"
            and report.get("runtime_verified_owned") is True
            and report.get("resident_models_count")==1
            and report.get("backend")=="vulkan"
            and report.get("radeon_vulkan_discovered") is True
            and allocation.get("placement") in ("gpu","hybrid")
            and type(gpu) is int and gpu>0
            and options.get("num_gpu")!=0
            and type(threads) is int and 1<=threads<=4
            and type(report.get("runner_threads")) is int
            and report["runner_threads"]==threads)


def early_group(text, *, verified=False):
    """Choose a complete prose group with a confirmed following space."""
    if len(text) < (56 if verified else 85) or _STRUCTURED.search(text):
        return None
    for boundary in _BOUNDARY.finditer(text, 0, 340):
        end = boundary.start() + len(boundary.group().rstrip())
        before = text[:boundary.start()]
        if boundary["punct"] == ".":
            word = re.search(r"[\w.]+$", before)
            if not word or len(word[0]) == 1 or word[0].casefold() in _ABBREVIATIONS or "." in word[0]:
                continue
        # A complete, approved answer gives us a known tail. Keep enough
        # audio ahead of the worker to prepare it while the head plays.
        # Draft streaming has no such bound and retains its original threshold.
        if verified:
            if end >= 32 and 24 <= len(text) - end <= end:
                return text[:end]
        elif end >= 80:
            return text[:end]
    return None


class SpeechPreparation:
    """Render a single chunk without playback or access to the active profile."""
    def __init__(self, text, language, prepare, stop):
        self.text = text
        self.language = language
        self.audio = None
        self.ready_at = None
        self._stop = stop
        self._discarded = Event()
        thread = Thread(target=self._render, args=(prepare,), name="mia-prepare-speech")
        try:
            thread.start()
        except RuntimeError:
            self.thread = None
        else:
            self.thread = thread

    def cancelled(self):
        return self._discarded.is_set() or self._stop.is_set()

    def _render(self, prepare):
        try:
            if not self.cancelled():
                self.audio = prepare(self.text, self.language, self.cancelled)
        except Exception:
            # Preparation has no audio side effects. A regular voice attempt is safe.
            return
        if self.audio is not None:
            self.ready_at = perf_counter()

    def finish(self, *, discard=False):
        if discard:
            self._discarded.set()
        if self.thread is not None:
            self.thread.join()
        return None if self.cancelled() else self.audio

    def remainder(self, text, language):
        if language != self.language or _STRUCTURED.search(text):
            return None
        if not text.startswith(self.text):
            return None
        remainder = text[len(self.text):]
        return remainder.lstrip() if not remainder or remainder[0].isspace() else None


def complete_audio_segments(prefix,result,prepare,stop):
    """Return privately buffered, final-text-matching segments or None.
    No playback occurs here. A failure must fall back before any segment plays.
    """
    tail=(prefix.remainder(result["text"],result["language"])
          if result.get("model_status")=="responded" else None)
    first=prefix.finish(discard=tail is None)
    if first is None or stop.is_set():
        return None
    if not tail:
        return (first,)
    continuation=SpeechPreparation(tail,result["language"],prepare,stop)
    second=continuation.finish()
    if second is None or stop.is_set():
        return None
    return (first,second)


class SpeechTurn:
    """Cancellation belongs to a queued utterance, not a reusable global flag."""
    def __init__(self):
        self.stop=Event()
        self.invalidated=Event()
        self.cancelled_at=None

    def cancel(self, *, invalidate=False):
        if invalidate:
            self.invalidated.set()
        if self.cancelled_at is None:
            self.cancelled_at=perf_counter()
        self.stop.set()
