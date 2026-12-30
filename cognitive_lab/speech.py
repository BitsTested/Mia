"""Offline experiment. No device opened or assets loaded on import."""
from dataclasses import dataclass, field
from functools import lru_cache
from math import exp, isfinite
import re
from threading import Lock
import unicodedata

from mia_cognition import conversational_language, requested_language
from mia_voice import (LocalSpeech, Transcript, _capture_decoder, _clause_break, _NoSpeechFrames,
                       _protect_utterance, summarize_segments, supported_transcript)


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


def greeting_intent(text):
    """High precision hint, never alter the transcript or authorize an action.

    A clipped salutation like "I" only counts immediately before a complete
    check-in. Do not mask a separate request, quoted example or correction.
    """
    if not isinstance(text, str) or not text or len(text) > 128:
        return False
    line = re.sub(r"[\s,¡!¿?.…—-]+", " ", text.casefold()).strip()
    line = re.sub(r"^(?:(?:um+|uh+|erm|eh+|este|bueno) ){1,2}", "", line)
    en = r"(?:(?:hello|hi|hey)(?: there)?(?: mia)? )?"
    check = r"how (?:are you(?: doing| feeling)?|is it going|have you been)(?: today| this morning| tonight)?(?: mia)?"
    es = r"(?:hola(?: m[ií]a)? )?(?:qu[eé] tal|c[oó]mo (?:est[aá]s|vas|te va|andas))(?: hoy)?(?: m[ií]a)?"
    bare = r"(?:hi|hey|hello|hola|buenas|buenos d[ií]as|buenas (?:tardes|noches))(?: m[ií]a)?"
    return bool(re.fullmatch(fr"(?:{bare}|(?:i |{en}){check}|{es})", line))


class PauseSpeech(LocalSpeech):
    """Lab-only alternative. Check a single clear pause before guessing one language.

    Never combine a forced-language guess with a detected clause. Both
    sides must independently pass the same checks as the existing split.
    """
    def transcribe(self, audio, language="auto", *, supported_only=False, decoder=None):
        split = (_clause_break(audio) if language == "auto" and supported_only
                 and decoder is not None and self.model is not None else None)
        if split is None:
            return super().transcribe(audio, language, supported_only=supported_only, decoder=decoder)

        from time import perf_counter
        self.last_decode_metrics = {}
        started = perf_counter()
        parts = []
        for piece in (audio[:split], audio[split:]):
            wrapper = _capture_decoder(self.model)
            if wrapper is None:
                break
            try:
                stream, info = self._segments(wrapper, piece, "auto", deterministic=True)
            except _NoSpeechFrames:
                break
            if info.language not in ("en", "es") or not .4 <= info.language_probability <= 1:
                break
            parts.append((stream, info))
        if len(parts) == 2 and parts[0][1].language != parts[1][1].language:
            ready = perf_counter()
            left, right = (summarize_segments(*part) for part in parts)
            if supported_transcript(left) and supported_transcript(right):
                self.last_decode_metrics = {"asr_setup_vad_ms": round((ready-started)*1000,3),
                                            "asr_decode_ms": round((perf_counter()-ready)*1000,3)}
                return Transcript(left.text + " " + right.text, right.language,
                                  min(left.language_probability, right.language_probability),
                                  (left.uncertain + right.uncertain)[:20], mixed=True)
        # Keep the whole clip when split evidence is inconclusive. Avoid
        # another split on the parent path and retain explicit review.
        fallback = perf_counter()
        result = super().transcribe(audio, language, supported_only=True, decoder=None)
        self.last_decode_metrics["asr_setup_vad_ms"] += round((fallback-started)*1000,3)
        return result


def _boundary(text):
    """One conservative prose break. Keep abbreviations, quotes and lists intact."""
    if len(text) < 48 or re.search(r'[0-9\n<>:/_"“”*=\x60]', text):
        return None
    stop = re.search(r"[.!?]", text)
    if stop is None or not 14 <= stop.end() <= 140:
        return None
    pos = stop.end()
    if not re.search(r"[a-záéíóúñ]{3}[.!?]$", text[:pos]):
        return None
    if not re.match(r" [¿¡]?[A-ZÁÉÍÓÚÑ]", text[pos:]):
        return None
    return pos


def prepared_parts(result, render, *, cancelled, split=False):
    """Pull at most two audio buffers from a *completed* accepted lab turn.

    The owner must supply the current turn cancellation callback and a
    verified local renderer. Recheck the same callback at the sink. The
    generator owns neither an audio device nor a background producer.
    """
    from .engine import Completion
    if not isinstance(result, Completion) or result.failure or not result.answer.strip():
        return
    audit = result.metrics.get("audit", {})
    if ("verification_s" not in result.metrics or result.metrics.get("done_reason") != "stop"
            or audit.get("arm") != "E" or audit.get("language") not in ("en", "es")):
        return
    text = result.answer
    ordinary = audit.get("mode") == "ordinary" and not audit.get("exposure")
    cut = _boundary(text) if split and ordinary else None
    if cut and (_protect_utterance(text[:cut]) or _protect_utterance(text[cut+1:])):
        cut = None
    segments = (text[:cut], text[cut+1:]) if cut else (text,)
    for part in segments:
        if cancelled():
            return
        rendered = render(part, audit["language"], cancelled=cancelled)
        if rendered is None or cancelled():
            return
        yield rendered
