"""Opt-in local speech interface. No microphone access until explicitly requested."""
import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from time import perf_counter

MODEL_NAME = "base"  # multilingual Whisper, not base.en
QA_MODEL_NAMES = (MODEL_NAME, "small")
MODEL_CACHE = Path.home() / ".mia" / "speech-models"
MAX_SECONDS = 20
MIN_RMS = 0.002
WORD_THRESHOLD = 0.65  # heuristic, not calibrated confidence

def normalize_phrase(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())

@dataclass
class Transcript:
    text: str
    language: str
    language_probability: float
    uncertain: tuple = ()
    retry_language: str | None = None
    mixed: bool = False


def _supported_retry_language(probabilities):
    """Break ties with the chat language unless this clip has a clear alternative.

    Only for an unsupported winner in automatic mode. The heuristic does
    not confer confidence or bypass review. Never reuse scores across clips.
    """
    if not isinstance(probabilities, (tuple, list)):
        return None
    scores = {}
    for pair in probabilities:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            return None
        language, score = pair
        if language in ("en", "es"):
            if language in scores or type(score) not in (int, float) or not 0 <= score <= 1:
                return None
            scores[language] = score
    if len(scores) != 2:
        return None
    best, other = sorted(scores, key=scores.get, reverse=True)
    if scores[best] >= .10 and scores[best] >= 2 * scores[other]:
        return best
    return None


def supported_transcript(transcript):
    """A detected language can differ from Whisper's segment language.

    Reject wholly unrelated scripts before repair or confirmation. Preserve
    digits, accented Latin letters and mixed-language names verbatim.
    """
    if not transcript.text.strip() or transcript.language not in ("en", "es"):
        return False
    letters = [c for c in transcript.text if c.isalpha()]
    return not letters or any("LATIN" in unicodedata.name(c, "") for c in letters)


class SpeechCorrections:
    """Only explicitly taught phrase mappings persist. Suggestions never execute."""
    def __init__(self, db):
        self.db = db
        db.execute("""CREATE TABLE IF NOT EXISTS speech_corrections(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            heard_key TEXT NOT NULL UNIQUE, heard TEXT NOT NULL,
            corrected TEXT NOT NULL)""")
        db.commit()

    def teach(self, expression):
        heard, sep, corrected = expression.partition("=")
        heard, corrected = heard.strip(), corrected.strip()
        key = normalize_phrase(heard)
        if not sep or not key or not corrected or len(heard) > 100 or len(corrected) > 100:
            return "Use /hearfix misheard phrase = intended phrase (max 100 characters each)."
        if heard.startswith("/") or corrected.startswith("/") or any(c in heard + corrected for c in "\r\n\x00"):
            return "Corrections must be ordinary spoken phrases, not commands."
        existing = self.db.execute("SELECT id FROM speech_corrections WHERE heard_key=?", (key,)).fetchone()
        count = self.db.execute("SELECT COUNT(*) FROM speech_corrections").fetchone()[0]
        if not existing and count >= 100:
            return "Correction limit reached; remove an entry first."
        self.db.execute("INSERT INTO speech_corrections(heard_key,heard,corrected) VALUES(?,?,?) "
                        "ON CONFLICT(heard_key) DO UPDATE SET heard=excluded.heard,corrected=excluded.corrected",
                        (key, heard, corrected))
        self.db.commit()
        return "Speech correction saved. Future matches will be suggested for your approval."

    def entries(self):
        return [dict(row) for row in self.db.execute(
            "SELECT id,heard,corrected FROM speech_corrections ORDER BY id")]

    def remove(self, value):
        if not value.isascii() or not value.isdigit() or len(value) > 18:
            return "Use /hearforget ID."
        changed = self.db.execute("DELETE FROM speech_corrections WHERE id=?", (int(value),)).rowcount
        self.db.commit()
        return "Removed." if changed else "No matching correction."

    def suggest(self, raw):
        # Match longest phrases first, case-insensitively, once against the original text.
        entries = sorted(self.entries(), key=lambda r: len(r["heard"]), reverse=True)
        if not entries:
            return raw
        pattern = re.compile(r"(?<!\w)(?:" + "|".join(
            re.escape(row["heard"]) for row in entries) + r")(?!\w)", re.I)
        lookup = {normalize_phrase(r["heard"]): r["corrected"] for r in entries}
        return pattern.sub(lambda match: lookup.get(normalize_phrase(match[0]), match[0]), raw)

def select_transcript(raw, suggestion, choice):
    """Enter accepts original; s accepts suggestion; edit by typing; x cancels."""
    selection = choice.strip()
    if selection.casefold() == "/cancel":
        return None
    if selection.casefold() == "/suggest":
        value = suggestion
    elif not selection:
        value = raw
    else:
        value = selection
    value = value.strip()
    # Speech cannot dispatch slash commands; typed commands belong in the main console.
    if not value or value.startswith("/") or len(value) > 4000:
        return None
    return value

PROTECTED_WORDS = {"no","not","never","none","without","cannot","nunca","jamás","jamas","sin","ni","ningún","ninguna",
             "zero","one","two","three","four","five","six","seven","eight","nine","ten","eleven","twelve",
             "cero","uno","una","dos","tres","cuatro","cinco","seis","siete","ocho","nueve","diez","once","doce",
             "thirteen","fourteen","fifteen","sixteen","seventeen","eighteen","nineteen",
             "trece","catorce","quince","dieciseis","dieciséis","diecisiete","dieciocho","diecinueve",
             "twenty","hundred","thousand","veinte","cien","mil","minus","menos"}
PROTECTED_WORDS.update("""
    nothing nobody neither nor nowhere dont cant wont nada nadie
    ningun ninguno tampoco salvo excepto except
    thirty forty fifty sixty seventy eighty ninety million billion half dozen
    treinta cuarenta cincuenta sesenta setenta ochenta noventa ciento millón
    millon millones medio media docena un
""".split())

# Recognized slang is not a spelling error. Keep it in model suggestions.
# The operator can still explicitly edit the review text.
DIALECT_WORDS = set("jawn jawns drawlin drawling boul youse yous tryna finna gonna wanna gotta epa pana chamo chama chévere chevere burda vaina ladilla arrecho arrecha parce parcero bacano bacán bacan cachái cachai po laburo pibe quilombo porfa janguear textear chequear".split())



def interface_transcript_suggestion(text):
    """Suggest a known sound-alike only when the utterance describes MIA's UI.

    Even confident ASR can mishear a word. Never rewrite general ammunition
    references, and never execute or persist a correction without review.
    """
    if not re.search(r"\bammunition\b",text,re.I):
        return text
    if re.search(r"\b(?:ammo|bullets?|guns?|firearms?|weapons?|cartridges?|rounds?|shooting|rifles?|pistols?|magazines?|reload|ammunition\s+(?:supply|stockpile|count|box|storage))\b",text,re.I):
        return text
    avatar=re.search(r"\b(?:avatar|sprite|animated character|on.screen character)\b",text,re.I)
    activity=re.search(r"\b(?:loading|thinking|speaking|talk(?:ing|s)?|display(?:s|ed)?|screen|render(?:s|ing)?|moving|movement|walking|lip.sync)\b",text,re.I)
    if not (avatar and activity):
        return text
    return re.sub(r"\bammunition\b",lambda m:"Animation" if m[0][0].isupper() else "animation",text,flags=re.I)


def transcript_question_option(text, language):
    """Offer a separately confirmable Spanish question without changing the draft."""
    if language != "es":
        return None
    text = text.strip()
    match = re.fullmatch(r"porque\s+(un(?:a|os|as)?\s+[^¿?!.;:\n]{12,180})\.?",text,re.I)
    if match:
        return f"¿Por qué {match[1]}?"
    # Recognition sometimes inserts a sentence break between an incomplete
    # "How does it work?" and its subject. Only offer the joined question
    # for that complete short pattern. Keep every word in its original order.
    match = re.fullmatch(r"¿(cómo funciona)\?[ \t]+(el|la|un|una)[ \t]+([^¿?!.;:\r\n]{3,180})\.?",
                         text, re.I)
    if match:
        intro, article, subject = match.groups()
        return f"¿{intro} {article.lower()} {subject}?"
    return None


def transcript_words(text):
    return re.findall(r"\w+(?:[.,]\d+|['-]\w+)*", text.replace("’", "'").casefold())

def sensitive_words(sequence):
    return any(part in PROTECTED_WORDS or part.endswith("n't") or part.startswith("veinti")
               or part.endswith(("cientos", "cientas")) or any(char.isdigit() for char in part)
               for word in sequence for part in word.split("-"))


def _protect_utterance(text):
    """A changed verb can reverse a prohibition even if 'not' survives."""
    if sensitive_words(transcript_words(text)):
        return True
    if re.search(r"\b(?:name|named|call|called|nombre|llamo|llama|llaman|apellido)\b", text, re.I):
        return True
    # An internal capital can identify a person or place. Don't infer a
    # replacement from the profile, even when Whisper marked it uncertain.
    return any(token[0].isupper() for token in re.findall(r"\w+", text)[1:])

def repairable_uncertain_words(text, uncertain):
    """Skip neural repair if no uncertain word is eligible to change."""
    if not uncertain or _protect_utterance(text):
        return ()
    present = set(transcript_words(text))
    return tuple(dict.fromkeys(word for span in uncertain for word in transcript_words(span)
                 if word in present and word not in DIALECT_WORDS and not sensitive_words([word])))


def safe_transcript_suggestion(original, candidate, uncertain):
    """Permit a model to change recognized uncertain spans only."""
    if not isinstance(candidate, str) or not candidate.strip() or candidate.lstrip().startswith("/"):
        return False
    if len(candidate) > 4000 or "\n" in candidate or "\x00" in candidate or _protect_utterance(original):
        return False
    numeric = r"(?<!\w)[+\-−]?\s*\d+(?:[.,:/]\d+)*"
    if [part.strip() for part in re.findall(numeric, original)] != [part.strip() for part in re.findall(numeric, candidate)]:
        return False

    source, proposal = transcript_words(original), transcript_words(candidate)
    uncertain_words = {word for span in uncertain for word in transcript_words(span)}

    for action, begin, end, proposed_begin, proposed_end in SequenceMatcher(None, source, proposal, autojunk=False).get_opcodes():
        if action == "equal":
            continue
        before = source[begin:end]
        after = proposal[proposed_begin:proposed_end]
        if (action != "replace" or not set(before) <= uncertain_words
                or sensitive_words(before + after) or set(before) & DIALECT_WORDS):
            return False
    return True

def summarize_segments(segments, info, *, forced_retry=False):
    chunks, uncertain = [], []
    for segment in segments:
        if getattr(segment, "no_speech_prob", 0) > 0.6 and getattr(segment, "avg_logprob", 0) < -1:
            continue
        words = getattr(segment, "words", None) or []
        if (forced_retry and len(words) >= 4 and getattr(segment, "avg_logprob", 0) <= -.9
                and 4 * sum(w.probability < .5 for w in words) >= 3 * len(words)):
            # A forced language can turn unsupported audio into fluent
            # hallucinations. Abstain on the entire recording, never on
            # one clause which could contain a negation or correction.
            raise ValueError("Speech was too uncertain. Please repeat or select English/Spanish in Settings.")
        chunks.append(segment.text.strip())
        for word in words:
            if word.probability < WORD_THRESHOLD:
                uncertain.append(word.word.strip())
    return Transcript(" ".join(chunks).strip(), info.language,
                      float(info.language_probability), tuple(uncertain[:20]))

def recording_cue_wave(*, ending=False):
    """Generate a high start tone or a short descending confirmation boop."""
    import math
    import struct
    import wave
    from io import BytesIO

    rate = 16000
    frames = round(rate * (0.12 if ending else 0.14))
    pcm = bytearray()
    for index in range(frames):
        time = index / rate
        if ending:
            # Phase of a linear sweep from 510 to 320 Hz.
            cycles = 510*time - 95*time*time/(frames/rate)
            level = 4900 * (1 - index/frames)
        else:
            cycles, level = 880*time, 5500
        envelope = min(1, index/120, (frames-index-1)/120)
        pcm.extend(struct.pack("<h", int(level * envelope * math.sin(2*math.pi*cycles))))
    output = BytesIO()
    with wave.open(output,"wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)
    return output.getvalue()


def recording_tone(*, ending=False):
    try:
        from mia_neural_voice import play_audio
        return play_audio(recording_cue_wave(ending=ending))
    except (OSError, RuntimeError, ImportError):
        return False


def recording_done_tone():
    return recording_tone(ending=True)


def capture_input(stream, rate, seconds, report, stop=None, cue=recording_tone, done_cue=recording_done_tone):
    """Play start and Done cues outside live capture."""
    chunks=[]
    captured=0
    last_remaining=None
    started=False
    try:
        if stop is not None and stop.is_set():
            return chunks
        report("Get ready — recording starts after the tone.")
        cue()
        if stop is not None and stop.is_set():
            return chunks
        stream.start()
        started=True
        # Read 200 ms at a time, so Done responds promptly without cutting
        # off a speaker based on an unreliable silence heuristic.
        while captured<rate*seconds:
            if stop is not None and stop.is_set():
                break
            remaining=(rate*seconds-captured+rate-1)//rate
            if remaining!=last_remaining:
                report(f"Listening — speak now · {remaining}s")
                last_remaining=remaining
            size=min(max(1,rate//5),rate*seconds-captured)
            chunk,overflow=stream.read(size)
            if overflow:
                raise ValueError("Microphone input overflow; try again.")
            if len(chunk)!=size:
                raise ValueError("Incomplete microphone input; try again.")
            chunks.append(chunk)
            captured+=size
    finally:
        try:
            if started:
                stream.stop()
        finally:
            stream.close()
    if stop is not None and stop.is_set():
        done_cue()
    report("Recording complete.")
    return chunks

def recognition_cpu_threads():
    """Keep the existing four-thread ceiling within visible Linux CPU limits."""
    threads=4
    if sys.platform!="linux":
        return threads
    try:
        threads=max(1,min(threads,len(os.sched_getaffinity(0))))
    except (AttributeError,OSError):
        pass
    try:
        quota,period=Path("/sys/fs/cgroup/cpu.max").read_text(encoding="ascii").split()
        if quota!="max":
            period=int(period)
            threads=max(1,min(threads,(int(quota)+period-1)//period))
    except (OSError,ValueError,ZeroDivisionError):
        pass
    return threads


def onset_padding_ms(levels):
    """Choose pre-roll for speech already present at the recording boundary.

    Input is frame RMS at 20 ms intervals. Values are relative to this
    capture. Leave clips with an existing lead-in or no clear onset alone.
    """
    if len(levels) < 20:
        return 0
    ordered = sorted(levels)
    floor = ordered[len(ordered) // 10]
    speech = ordered[3 * len(ordered) // 4]
    threshold = max(MIN_RMS, 2 * floor)
    if speech <= threshold or max(levels[:3]) <= threshold:
        return 0
    # Stay inside the existing VAD's 400 ms speech padding. With a quiet
    # floor, a sustained voiced onset needs less pre-roll. For a clearly
    # rising attack (12 dB over 60 ms), excess silence can turn a weak
    # opening consonant into a number. Never trim actual PCM.
    pad = 200 if levels[0] >= speech else 350
    if floor < MIN_RMS and levels[0] > threshold:
        if len(levels) >= 75 and levels[2] >= 4 * levels[0]:
            return 150
        # The sustained-onset adjustment helps brief utterances but can
        # damage names in longer, multi-clause speech.
        if len(levels) < 75 and min(levels[:3]) > .25 * speech and max(levels[:3]) < 1.25 * min(levels[:3]):
            return 200
    # Language detection regressed on very short, noisy speech. Avoid
    # changing the noise distribution when padding would exceed 15%
    # of an input with a sustained, non-silent floor.
    if floor >= MIN_RMS and pad > 0.15 * 20 * len(levels):
        return 0
    return pad


def _microphone_16k(audio, rate):
    """Same centered anti-alias filter as resample_poly for integer decimation.

    Avoid importing scipy.signal after the first recording on common Windows
    devices. Fractional ratios and upsampling retain the existing polyphase path.
    """
    if rate == 16000:
        return audio
    import numpy as np
    if rate in (32000, 48000, 96000, 192000):
        factor = rate // 16000
        radius = 10 * factor
        offsets = np.arange(-radius, radius + 1, dtype=np.float64)
        kernel = np.sinc(offsets / factor) * np.kaiser(len(offsets), 5.0)
        kernel = (kernel / kernel.sum()).astype(np.float32)
        frames = np.lib.stride_tricks.sliding_window_view(
            np.pad(audio, (radius, radius)), len(kernel))[::factor]
        return np.einsum("ij,j->i", frames, kernel, optimize=False)
    from math import gcd
    from scipy.signal import resample_poly
    factor = gcd(rate, 16000)
    return resample_poly(audio, 16000 // factor, rate // factor).astype(np.float32)


def _prepare_onset(audio):
    """Add only leading zeros to a short, mono 16 kHz microphone buffer."""
    if getattr(audio, "ndim", None) != 1 or not 6400 <= len(audio) <= 8 * 16000:
        return audio
    import numpy as np
    if not isinstance(audio, np.ndarray) or audio.dtype != np.float32:
        return audio
    frames = audio[:len(audio) // 320 * 320].reshape(-1, 320)
    levels = np.sqrt(np.mean(frames * frames, axis=1))
    if not np.isfinite(levels).all():
        return audio
    padding = onset_padding_ms(levels.tolist())
    return np.pad(audio, (padding * 16, 0)) if padding else audio


def _possible_language_change(info):
    """Flag uncertain recordings or competing English and Spanish evidence.

    A dominant first clause can win the whole window while the other language
    is still plausible. Scores nominate a pause for checking, never a split
    or a language override on their own.
    """
    if info is None or info.language_probability < .5:
        return True
    if info.language not in ("en", "es") or info.language_probability > .9:
        return False
    other = "es" if info.language == "en" else "en"
    return any(code == other and score >= .1 for code, score in
               (getattr(info, "all_language_probs", None) or ()))


def _clause_break(audio):
    """One clear pause with speech on both sides, in short 16 kHz captures only."""
    if getattr(audio, "ndim", None) != 1 or not 24000 <= len(audio) <= 10 * 16000:
        return None
    import numpy as np
    if not isinstance(audio, np.ndarray) or audio.dtype != np.float32:
        return None
    frames = audio[:len(audio) // 320 * 320].reshape(-1, 320)
    rms = np.sqrt(np.mean(frames * frames, axis=1))
    if not np.isfinite(rms).all():
        return None
    active = np.flatnonzero(rms >= MIN_RMS)
    # Ignore edge noise. With multiple internal pauses, only consider a
    # clearly dominant break. Never drop samples or decode a third clause.
    durations = np.diff(active)
    gaps = [int(i) for i in np.flatnonzero(durations > 25)
            if min(i + 1, len(active) - i - 1) >= 16]
    if not gaps:
        return None
    gaps.sort(key=durations.__getitem__, reverse=True)
    i = gaps[0]
    if len(gaps) > 1 and durations[i] < 2 * durations[gaps[1]]:
        return None
    return int(active[i] + 1 + active[i + 1]) * 160


class _NoSpeechFrames(ValueError):
    """The pinned recognizer found only its synthetic padding hop after VAD."""


def _capture_decoder(model):
    """Share the first encoder result within one automatic microphone review.

    faster-whisper 1.2.1 includes the final padding hop in language
    detection, then excludes it for segment decoding. Align the detector
    to the first decoded segment, leaving the original waveform, VAD,
    multilingual decoding, beam and word alignment intact. Only reuse
    a result when the entire padded feature matrix matches exactly.
    """
    if type(model).__module__ != "faster_whisper.transcribe":
        return None
    import faster_whisper
    if (getattr(faster_whisper, "__version__", None) != "1.2.1"
            or type(model) is not faster_whisper.WhisperModel):
        return None
    from copy import copy
    import numpy as np

    # Only the Python wrappers are copied. The same model weights serve
    # both calls. No replacement methods or audio on the resident model.
    decoder = copy(model)
    detector = copy(model)
    first = None

    def encode(features):
        nonlocal first
        if first is not None and np.array_equal(first[0], features):
            return first[1]
        output = model.encode(features)
        if first is None:
            first = (features.copy(), output)
        return output

    def detect(*, features, **options):
        # In 1.2.1 generate_segments computes content_frames = width - 1.
        # No segment can ever be decoded in this case. Avoid encoding 30 s
        # of zeros and then repeating the empty VAD in a forced language.
        if features.shape[-1] == 1:
            raise _NoSpeechFrames()
        if 1 < features.shape[-1] <= detector.feature_extractor.nb_max_frames:
            features = features[..., :-1]
        return detector.detect_language(features=features, **options)

    detector.encode = decoder.encode = encode
    decoder.detect_language = detect
    return decoder


class LocalSpeech:
    def __init__(self, model_name=MODEL_NAME):
        if model_name not in QA_MODEL_NAMES:
            raise ValueError("Choose a supported multilingual Whisper model.")
        self.model_name = model_name
        self.model = None
        self.device = None
        self.last_record_metrics = {}
        self.last_decode_metrics = {}

    def load(self, download=False):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(self.model_name, device="cpu", compute_type="int8",
                                  cpu_threads=recognition_cpu_threads(), download_root=str(MODEL_CACHE),
                                  local_files_only=not download)
        return self.model

    def microphones(self):
        import sounddevice as sd
        return [(i, d["name"]) for i, d in enumerate(sd.query_devices())
                if d["max_input_channels"] > 0]

    def record(self, seconds=8, progress=None, stop=None):
        self.last_record_metrics = {}
        started = perf_counter()
        import sounddevice as sd
        import numpy as np
        if not 2 <= seconds <= MAX_SECONDS:
            raise ValueError("Record for 2–20 seconds.")
        info = sd.query_devices(self.device, "input")
        # Some Windows microphones support 48 kHz but not 16 kHz.
        rate = int(info["default_samplerate"])
        if not 8000 <= rate <= 192000:
            raise ValueError("Unsupported microphone sampling rate.")
        report = progress or (lambda value: print(value, flush=True))
        report("Opening microphone...")
        stream=sd.InputStream(samplerate=rate, channels=1, dtype="float32", device=self.device)
        capture_started = perf_counter()
        chunks=capture_input(stream,rate,seconds,report,stop=stop)
        capture_returned = perf_counter()
        self.last_record_metrics = {
            "microphone_setup_ms": round((capture_started-started)*1000,3),
            "capture_including_cues_ms": round((capture_returned-capture_started)*1000,3),
        }
        if not chunks:
            raise ValueError("Recording ended before speech was captured. Try again.")
        audio=np.concatenate([chunk.reshape(-1) for chunk in chunks])
        rms = float(np.sqrt(np.mean(audio ** 2)))
        if not np.isfinite(rms) or rms < MIN_RMS:
            raise ValueError("No usable speech detected; check microphone volume.")
        # Modest peak-limited gain for quiet speech; never amplify rejected silence.
        peak = float(np.max(np.abs(audio)))
        audio = audio * min(4.0, max(1.0, 0.035/max(rms,1e-9)), 0.95/max(peak,1e-9))
        audio = _microphone_16k(audio, rate)
        self.last_record_metrics["audio_preprocess_ms"] = round((perf_counter()-capture_returned)*1000,3)
        return audio

    def transcribe(self, audio, language="auto", *, supported_only=False, decoder=None):
        self.last_decode_metrics = {}
        if self.model is None:
            self.load(download=False)
        started = perf_counter()
        backend = self.model if decoder is None else decoder
        # With English or Spanish selected, including a forced retry, keep
        # the first five-beam draft for review. Up to five extra random
        # guesses delayed uncertain speech. Auto detection stays unchanged.
        retry = decoder is not None and language != "auto"
        try:
            segments, info = self._segments(backend, audio, language,
                                            deterministic=retry or language in ("en", "es"))
        except _NoSpeechFrames:
            # Independent clauses can still contain speech. Keep the same
            # bounded bilingual check before rejecting the capture.
            info = None
        # Segment generation is lazy. Reuse its whole-clip language score
        # to avoid two extra encodes for an ordinary monolingual pause.
        split = None
        if (decoder is not None and supported_only and language == "auto"
                and _possible_language_change(info)):
            split = _clause_break(audio)
        if split is not None:
            # Whisper detects one language per window. Keep both clauses
            # only for a supported language change. Never splice guesses
            # from a forced retry or present half of a recording.
            parts = []
            for clause in (audio[:split], audio[split:]):
                part_decoder = _capture_decoder(self.model)
                if part_decoder is None:
                    break
                try:
                    stream, metadata = self._segments(part_decoder, clause, "auto", deterministic=True)
                except _NoSpeechFrames:
                    break
                if metadata.language not in ("en", "es") or metadata.language_probability < .4:
                    break
                parts.append((stream, metadata))
            if len(parts) == 2 and parts[0][1].language != parts[1][1].language:
                prepared = perf_counter()
                left, right = (summarize_segments(*part) for part in parts)
                if supported_transcript(left) and supported_transcript(right):
                    self.last_decode_metrics = {"asr_setup_vad_ms": round((prepared-started)*1000,3),
                                                "asr_decode_ms": round((perf_counter()-prepared)*1000,3)}
                    return Transcript(left.text + " " + right.text, right.language,
                                      min(left.language_probability, right.language_probability),
                                      (left.uncertain + right.uncertain)[:20], mixed=True)
        if info is None:
            raise ValueError("No supported speech recognized. Try again or select English/Spanish in Settings.")
        features_ready = perf_counter()
        # Whisper's segments are lazy. Keep only a supported language
        # hint from the detector and discard the unsupported decode.
        skipped = supported_only and language == "auto" and info.language not in ("en", "es")
        transcript = summarize_segments(() if skipped else segments, info, forced_retry=retry)
        if retry:
            # A forced retry can hallucinate a short phrase until the token
            # limit, sometimes ending mid-phrase. Reject only an exact loop
            # across the entire draft at an implausible rate for 16 kHz PCM.
            # Never trim repetitions or silently modify a negation.
            samples = getattr(audio, "size", None)
            tokens = transcript_words(transcript.text)
            if (type(samples) is int and samples > 0 and len(tokens) > 24
                    and len(tokens) * 16000 > 12 * samples
                    and any(tokens[period:] == tokens[:-period] for period in range(1, 5))):
                raise ValueError("Speech was too uncertain. Please repeat or select English/Spanish in Settings.")
        if skipped:
            transcript.retry_language = _supported_retry_language(getattr(info, "all_language_probs", None))
        self.last_decode_metrics = {"asr_setup_vad_ms": round((features_ready-started)*1000,3),
                                    "asr_decode_ms": round((perf_counter()-features_ready)*1000,3),
                                    "unsupported_language_decode_skipped": skipped}
        return transcript

    @staticmethod
    def _segments(backend, audio, language, *, deterministic):
        options = {"temperature": 0.0} if deterministic else {}
        return backend.transcribe(_prepare_onset(audio), task="transcribe", **options,
            language=None if language == "auto" else language, beam_size=5,
            vad_filter=True, vad_parameters={"speech_pad_ms":400,"min_silence_duration_ms":500},
            word_timestamps=True, condition_on_previous_text=False,
            multilingual=language == "auto")

# Fixed PowerShell script; reply text is supplied as JSON on stdin, never executable code.
TTS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$payload = [Console]::In.ReadToEnd() | ConvertFrom-Json
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voices = @($synth.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq $payload.language
    })
    if ($voices.Count -eq 0) { exit 3 }
    $female = @($voices | Where-Object { $_.VoiceInfo.Gender.ToString() -eq 'Female' })
    $venezuelan = @($female | Where-Object { $_.VoiceInfo.Culture.Name -eq 'es-VE' })
    $voice = if ($venezuelan.Count -gt 0) { $venezuelan[0] } elseif ($female.Count -gt 0) { $female[0] } else { $voices[0] }
    $synth.SelectVoice($voice.VoiceInfo.Name)
    $synth.Speak([string]$payload.text)
} finally { $synth.Dispose() }
"""

def speak_local(text, language, stop=None):
    if sys.platform != "win32" or language not in ("en", "es"):
        return False
    import base64
    executable = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    encoded = base64.b64encode(TTS_SCRIPT.encode("utf-16le")).decode("ascii")
    try:
        if stop is not None:
            if stop.is_set():
                return True
            with subprocess.Popen([str(executable), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                    stdin=subprocess.PIPE, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as child:
                from time import monotonic
                deadline=monotonic()+max(180,len(text)//5+60)
                payload=json.dumps({"text":text,"language":language},ensure_ascii=True)
                try:
                    while True:
                        if stop.is_set():
                            child.kill()
                            child.communicate()
                            return True
                        if monotonic()>=deadline:
                            return False
                        try:
                            child.communicate(input=payload,timeout=0.05)
                        except subprocess.TimeoutExpired:
                            payload=None
                            continue
                        return child.returncode==0
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.communicate()
        result = subprocess.run([str(executable), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            input=json.dumps({"text": text, "language": language}, ensure_ascii=True),
            text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=max(180, len(text) // 5 + 60), check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False

class VoiceSession:
    def __init__(self, mind, speech=None):
        self.mind = mind
        self.speech = speech or LocalSpeech()
        self.corrections = SpeechCorrections(mind.db)
        self.language = "auto"
        self.speech_enabled = False
        self.reply_language = None

    def handle(self, message, ask=input, show=print):
        """Return (handled, confirmed_message). No audio or reply is saved automatically."""
        command, _, arg = message.partition(" ")
        cmd, arg = command.casefold(), arg.strip()
        if cmd == "/hearfix":
            show(self.corrections.teach(arg))
        elif cmd == "/hearfixes":
            show(json.dumps(self.corrections.entries(), ensure_ascii=False, indent=2))
        elif cmd == "/hearforget":
            show(self.corrections.remove(arg))
        elif cmd == "/voice":
            if arg not in ("auto", "en", "es"):
                show("Use /voice auto, /voice en, or /voice es.")
            else:
                self.language = arg
                show("Speech recognition language: " + arg)
        elif cmd == "/speak":
            if arg not in ("on", "off"):
                show("Use /speak on or /speak off.")
            else:
                self.speech_enabled = arg == "on"
                show("Spoken replies: " + arg)
        elif cmd == "/mic":
            try:
                devices = self.speech.microphones()
                if arg == "default":
                    self.speech.device = None
                elif arg:
                    if not arg.isdigit() or int(arg) not in dict(devices):
                        show("Choose a listed microphone index or /mic default.")
                        return True, None
                    self.speech.device = int(arg)
                show("Microphones (default unless selected): " + str(devices))
            except Exception:
                show("Microphone unavailable. Check Windows microphone permissions and restart Start-MIA.cmd to repair voice setup.")
        elif cmd == "/listen":
            self.reply_language = None
            try:
                seconds = int(arg) if arg else 8
                if not 2 <= seconds <= MAX_SECONDS:
                    raise ValueError("Use /listen 2 through /listen 20.")
                if isinstance(self.speech, LocalSpeech) and self.speech.model is None:
                    show("Loading locally installed speech model...")
                    self.speech.load(download=False)
                transcript = self.speech.transcribe(self.speech.record(seconds), self.language)
            except (EOFError, KeyboardInterrupt):
                show("Recording cancelled.")
                return True, None
            except Exception as exc:
                show(f"Voice input unavailable ({type(exc).__name__}). Check microphone permissions, run Setup-Voice.cmd, or type instead.")
                return True, None
            if not transcript.text or transcript.language not in ("en", "es"):
                show("No supported English/Spanish speech detected. Try again or set /voice en or es.")
                return True, None
            show("Heard: " + transcript.text)
            if transcript.language_probability < 0.75:
                show("Language detection uncertain; check the transcription.")
            if transcript.uncertain:
                show("Possibly misheard: " + ", ".join(transcript.uncertain))
            suggestion = self.corrections.suggest(transcript.text)
            if suggestion != transcript.text:
                show("Learned correction suggestion: " + suggestion)
            try:
                choice = ask("Enter = accept original; /suggest = accept suggestion; type correction; /cancel = discard: ")
            except (EOFError, KeyboardInterrupt):
                return True, None
            accepted = select_transcript(transcript.text, suggestion, choice)
            if accepted is not None:
                self.reply_language = transcript.language
            return True, accepted
        else:
            return False, None
        return True, None

    def speak(self, reply):
        if self.speech_enabled:
            language = self.reply_language or getattr(self.mind, "language", "en")
            if not speak_local(reply, language):
                print("Local spoken reply unavailable for this language; text remains available.")
        self.reply_language = None

def main():
    parser = argparse.ArgumentParser(description="MIA local speech setup")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="Explicitly download multilingual Whisper weights")
    mode.add_argument("--check", action="store_true", help="Check local voice readiness without recording or downloading")
    parser.add_argument("--model", choices=QA_MODEL_NAMES, default=MODEL_NAME,
                        help="Whisper model to prepare or check for local evaluation")
    parser.add_argument("--headless", action="store_true", help="Skip physical audio initialization in synthetic CI checks")
    args = parser.parse_args()
    if args.check:
        try:
            if not args.headless:
                import sounddevice
            import scipy.signal
            from faster_whisper import WhisperModel
        except Exception as exc:
            print("Voice dependencies unavailable:", type(exc).__name__)
            raise SystemExit(2)
        try:
            LocalSpeech(args.model).load(download=False)
        except Exception:
            raise SystemExit(3)
        print("Local voice system ready.")
    elif args.prepare:
        LocalSpeech(args.model).load(download=True)
        print("Speech model prepared. Normal recording uses the local cache only.")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
