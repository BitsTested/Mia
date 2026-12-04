"""One early sentence group for the experimental local speech pipeline."""
import re
from threading import Thread

_BOUNDARY = re.compile(r'(?P<punct>[.!?])(?:["”’»\)\]]*)\s+')
_ABBREVIATIONS = frozenset(("mr", "mrs", "ms", "dr", "sr", "sra", "srta", "dra",
                            "st", "prof", "lic", "etc", "vs", "no", "ej", "p.ej"))


def early_group(text):
    """Allow a single natural handoff and leave markup and short replies intact."""
    if len(text) < 85 or re.search(r'[`#*|]|(?:^|\n)\s*(?:[-+]|\d+[.)])\s', text[:340]):
        return None
    for boundary in _BOUNDARY.finditer(text, 0, 340):
        end = boundary.start() + len(boundary.group().rstrip())
        before = text[:boundary.start()]
        if boundary["punct"] == ".":
            word = re.search(r"[\w.]+$", before)
            if not word or len(word[0]) == 1 or word[0].casefold() in _ABBREVIATIONS or before.endswith("."):
                continue
        if end >= 80:
            return text[:end]
    return None


class EarlySpeech:
    """Sequence one early group and any final remainder without replaying a prefix."""
    def __init__(self, stop, speak, playback_ready, finished):
        self.stop = stop
        self.speak = speak
        self.playback_ready = playback_ready
        self.finished = finished
        self.thread = None
        self.prefix = None
        self.language = None
        self.outcome = None

    def offer(self, text, language):
        if self.thread is not None or self.stop.is_set():
            return
        prefix = early_group(text)
        if prefix is None:
            return
        self.prefix, self.language = prefix, language
        self.thread = Thread(target=self._play, name="mia-early-speech")
        self.thread.start()

    def _play(self):
        try:
            self.outcome = self.speak(self.prefix, self.language, self.playback_ready)
        except Exception:
            # Playback could have begun. A whole-response fallback could repeat it.
            self.outcome = False
        finally:
            self.finished()

    def join(self):
        if self.thread is not None:
            self.thread.join()

    def remainder(self, text, language):
        self.join()
        if self.stop.is_set():
            return "stopped", ""
        if self.outcome is None:
            return "whole", text
        if self.outcome is True and language == self.language and text.startswith(self.prefix):
            return "rest", text[len(self.prefix):].lstrip()
        return "uncertain", ""
