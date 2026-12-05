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


def early_group(text):
    """Choose a complete prose group with a confirmed following space."""
    if len(text) < 85 or _STRUCTURED.search(text):
        return None
    for boundary in _BOUNDARY.finditer(text, 0, 340):
        end = boundary.start() + len(boundary.group().rstrip())
        before = text[:boundary.start()]
        if boundary["punct"] == ".":
            word = re.search(r"[\w.]+$", before)
            if not word or len(word[0]) == 1 or word[0].casefold() in _ABBREVIATIONS or "." in word[0]:
                continue
        if end >= 80:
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
