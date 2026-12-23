"""Offline experiment. No recording, model loading, storage, actions or worker threads."""
from dataclasses import dataclass, field
from functools import lru_cache
from math import exp, isfinite
import re
from threading import Lock
import unicodedata

from mia_cognition import conversational_language, requested_language
from mia_voice import _protect_utterance


def _text(value):
    if not isinstance(value, str) or not 0 < len(value) <= 4000:
        raise ValueError("Expected a single transcript up to 4000 characters")
    if any(unicodedata.category(ch) in {"Cc", "Cf", "Cs"} for ch in value):
        raise ValueError("Invalid control in transcript")
    text = value.strip()
    if not any(ch.isalnum() for ch in text) or text.startswith("/"):
        raise ValueError("No conversational text")
    return text


def reply_language(text, previous="en"):
    """Route confirmed words, independently of the recognizer, voice and accent."""
    text = _text(text)
    fallback = previous if previous in ("es", "en") else "en"
    # A question about quoted material does not implicitly switch the conversation.
    frame = re.sub(r'"[^"]*"|“[^”]*”|«[^»]*»|‘[^’]*’|(?<!\w)\x27[^\x27]*\x27(?!\w)', ' ', text)
    explicit = requested_language(frame)
    if explicit:
        return explicit
    language = conversational_language(frame, fallback=None)
    if language:
        return language
    tokens = set(re.findall(r"[^\W\d_]+", frame.casefold()))
    if tokens.intersection({"hi", "hey"}) and len(tokens) <= 2:
        return "en"
    if len(tokens) < 2:
        return fallback
    # Use existing offline bilingual frequency data for ambiguous turns only.
    # A single isolated loanword, name or place should not switch languages.
    scores = _lexical_signals()
    votes = sum(scores.get(token, 0) for token in tokens)
    if abs(votes) >= 2:
        return "en" if votes > 0 else "es"
    return fallback


@lru_cache(maxsize=1)
def _lexical_signals():
    from mia_gesture_decoder import load_words
    entries, maxima = load_words()
    if not all(lang in maxima for lang in ("en", "es")):
        return {}
    votes = {}
    for word, counts in entries.items():
        en = counts.get("en", 0) / maxima["en"]
        es = counts.get("es", 0) / maxima["es"]
        if max(en, es) > 4 * min(en, es):
            votes[word] = 1 if en > es else -1
    return votes


def voice_route(language, *, voice="Windows", regional=False, speed=1.0):
    """Map an independently selected output language to existing local engines."""
    from mia_neural_voice import ASSETS, VOICES, selected_engine
    from mia_speech_rate import PLAYBACK_RATES
    if language not in ("en", "es") or voice not in VOICES:
        raise ValueError("Unsupported voice or output language")
    if type(regional) is not bool or (regional and voice not in ASSETS):
        raise ValueError("Unsupported accent setting")
    if isinstance(speed, bool) or speed not in PLAYBACK_RATES.values():
        raise ValueError("Unsupported playback speed")
    return {"language": language, "engine": selected_engine(voice, language, regional=regional),
            "regional": regional, "speed": speed}


def _number(value, upper=1):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not 0 <= value <= upper or not isfinite(value):
        raise ValueError("Invalid measurement")
    return float(value)


@dataclass(frozen=True)
class Review:
    text: str = field(repr=False)
    detected: str
    confidence: float | None
    uncertain: bool
    sensitive: bool


@dataclass(frozen=True)
class Confirmed:
    text: str = field(repr=False)
    language: str
    confidence: float | None
    edited: bool
    uncertain: bool


class SpeechGate:
    """One active turn per gate. Revoke at disconnect, profile change or shutdown."""

    def __init__(self):
        self._lock = Lock()
        self._enabled = False
        self._ticket = self._draft = None

    def enable(self, enabled):
        if type(enabled) is not bool:
            raise TypeError("A boolean microphone permission is required")
        with self._lock:
            self._enabled = enabled
            if not enabled:
                self._ticket = self._draft = None

    def begin(self):
        with self._lock:
            if not self._enabled:
                raise PermissionError("Microphone disabled")
            if self._ticket is not None:
                raise RuntimeError("A speech turn is already pending")
            self._ticket = object()
            return self._ticket

    def _require(self, ticket):
        if not self._enabled or ticket is None or ticket is not self._ticket:
            raise PermissionError("Expired speech turn")

    def cancel(self, ticket=None):
        """No argument clears all work. A stale callback cannot cancel a new turn."""
        with self._lock:
            if ticket is None or ticket is self._ticket:
                self._ticket = self._draft = None

    def review(self, ticket, text, *, detected="en", confidence=None, uncertain=False):
        """Stage exactly what was heard. A score is optional, never authorization."""
        with self._lock:
            self._require(ticket)
            if self._draft is not None:
                raise RuntimeError("Already awaiting confirmation")
            try:
                text = _text(text)
                if detected not in ("en", "es", "mixed"):
                    raise ValueError("Unsupported language")
                score = None if confidence is None else _number(confidence)
                flag = bool(uncertain) or score is None or score < .8 or detected == "mixed"
                self._draft = Review(text, detected, score, flag, _protect_utterance(text))
                return self._draft
            except (ValueError, TypeError):
                self._ticket = None
                raise

    def review_result(self, ticket, review):
        """Stage DesktopSession.listen output without accepting an inferred repair.

        A language probability does not estimate individual word accuracy.
        Require explicit review even when all acoustic scores look good.
        """
        return self.review(ticket, review.get("original"), detected=review.get("language"),
                           uncertain=bool(review.get("uncertain") or review.get("recognition_retry")))

    def confirm(self, ticket, text, *, approved=False, previous="en"):
        """Only a distinct operator action can authorize the exact submitted text."""
        with self._lock:
            self._require(ticket)
            draft = self._draft
            if draft is None or approved is not True:
                raise PermissionError("Explicit review and approval required")
            final = _text(text)
            language = reply_language(final, previous)
            self._ticket = self._draft = None
            # Original acoustic confidence cannot be assigned to edited words.
            edited = final != draft.text
            return Confirmed(final, language, None if edited else draft.confidence,
                             edited, draft.uncertain)


def avatar_cue(phase, *, uncertainty=0.0, engagement=0.0, elapsed=0.0,
               visemes=(), played_ms=None):
    """Project a live worker/sink state onto existing MIA PCM visemes, without timers.

    Pass elapsed seconds since the last interaction and the sink's *source*
    PCM position. Do not calculate a mouth position from time since inference.
    """
    if phase not in ("idle", "listening", "review", "thinking", "preparing", "speaking", "failed"):
        raise ValueError("Unknown phase")
    attention = _number(engagement) * exp(-_number(elapsed, float("inf")) / 8)
    caution = _number(uncertainty)
    mouth = 0
    playing = phase == "speaking" and played_ms is not None
    if playing:
        when = _number(played_ms, float("inf"))
        # PCM positions from mia_neural_voice.wave_visemes are sorted.
        from bisect import bisect_right
        index = bisect_right(visemes, when, key=lambda pair: pair[0]) - 1
        if index >= 0:
            mouth = visemes[index][1]
            if mouth not in (0, 1, 5):
                raise ValueError("Unknown PCM mouth pose")
    return {"phase": "preparing" if phase == "speaking" and not playing else phase,
            "mouth": mouth, "processing": phase == "thinking",
            "engagement": round(attention, 5) if phase != "failed" else 0.0,
            "uncertainty": caution, "listen": phase == "listening"}
