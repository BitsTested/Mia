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
             "twenty","hundred","thousand","veinte","cien","mil","minus","menos",
             "thirty","forty","fifty","sixty","seventy","eighty","ninety","million","billion","point","half","quarter","plus",
             "first","second","third","fourth","double","twice","once",
             "veintiuno","veintiuna","veintiún","veintidos","veintidós","veintitres","veintitrés",
             "veinticuatro","veinticinco","veintiseis","veintiséis","veintisiete","veintiocho","veintinueve",
             "treinta","cuarenta","cincuenta","sesenta","setenta","ochenta","noventa","ciento","doscientos","doscientas",
             "trescientos","trescientas","cuatrocientos","cuatrocientas","quinientos","quinientas","seiscientos","seiscientas",
             "setecientos","setecientas","ochocientos","ochocientas","novecientos","novecientas","millón","millon","millones",
             "coma","punto","medio","media","mitad","doble","más","mas","tampoco","ninguno","nadie","nada"}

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


def transcript_words(text):
    return re.findall(r"\w+(?:[.,]\d+|['-]\w+)*", text.replace("’", "'").casefold())

def sensitive_words(sequence):
    return any(word in PROTECTED_WORDS or word.endswith("n't") or any(char.isdigit() for char in word)
               or any(part in PROTECTED_WORDS for part in word.split("-"))
               for word in sequence)

def repairable_uncertain_words(text, uncertain):
    """Skip neural repair if no uncertain word is eligible to change."""
    present = set(transcript_words(text))
    return tuple(dict.fromkeys(word for span in uncertain for word in transcript_words(span)
                 if word in present and word not in DIALECT_WORDS and not sensitive_words([word])))


def safe_transcript_suggestion(original, candidate, uncertain):
    """Permit a model to change recognized uncertain spans only."""
    if not isinstance(candidate, str) or not candidate.strip() or candidate.lstrip().startswith("/"):
        return False
    if len(candidate) > 4000 or "\n" in candidate or "\x00" in candidate:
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

def summarize_segments(segments, info):
    chunks, uncertain = [], []
    for segment in segments:
        if getattr(segment, "no_speech_prob", 0) > 0.6 and getattr(segment, "avg_logprob", 0) < -1:
            continue
        chunks.append(segment.text.strip())
        for word in getattr(segment, "words", None) or []:
            if word.probability < WORD_THRESHOLD:
                uncertain.append(word.word.strip())
    return Transcript(" ".join(chunks).strip(), info.language,
                      float(info.language_probability), tuple(uncertain[:20]))

def supported_language_candidate(info):
    """Return an acoustically plausible supported language, not a guessed one."""
    import math
    scores={}
    for code,probability in (getattr(info,"all_language_probs",None) or ()):
        p=float(probability)
        if math.isfinite(p) and 0<=p<=1:
            scores[code]=max(scores.get(code,0),p)
    if not scores:
        return None
    ranked=sorted(((code,scores.get(code,0)) for code in ("en","es")),
                  key=lambda item:item[1],reverse=True)
    code,p=ranked[0]
    # Require nontrivial absolute evidence and a margin over the other
    # supported language; reject confident unsupported-language speech.
    if p<0.12 or p<max(scores.values())*0.45 or p-ranked[1][1]<0.04:
        return None
    return code,p


def decode_quality(segments, transcript):
    """Uncalibrated acoustic hypothesis ranking; not a confidence guarantee."""
    if not transcript.text:
        return 0.0
    import math
    words=[float(word.probability) for seg in segments
           if not (getattr(seg,"no_speech_prob",0)>0.6 and getattr(seg,"avg_logprob",0)<-1)
           for word in (getattr(seg,"words",None) or [])
           if math.isfinite(float(word.probability))]
    if not words:
        return 0.0
    # Penalize low word probability and silence likelihood, never use
    # expected vocabulary, text language or reference transcript.
    mean=sum(words)/len(words)
    low=sum(p<WORD_THRESHOLD for p in words)/len(words)
    return max(0.0,min(1.0,mean-0.15*low))


def interior_pause(audio):
    """Return one conservative acoustic boundary, with speech on both sides."""
    import numpy as np
    frame=320
    n=len(audio)//frame
    if n<100:
        return None
    rms=np.sqrt(np.mean(audio[:n*frame].reshape(n,frame)**2,axis=1))
    peak=float(np.percentile(rms,90))
    if peak<MIN_RMS:
        return None
    quiet=rms<max(0.001,peak*0.06)
    runs=[]
    start=None
    for i,value in enumerate(quiet):
        if value and start is None:
            start=i
        elif not value and start is not None:
            if i-start>=10 and start>=40 and n-i>=40:
                runs.append((i-start,start,i))
            start=None
    if not runs:
        return None
    _,a,b=max(runs)
    return ((a+b)//2)*frame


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

class LocalSpeech:
    def __init__(self, model_name=MODEL_NAME, *, experimental_adaptive=False):
        if model_name not in QA_MODEL_NAMES:
            raise ValueError("Choose a supported multilingual Whisper model.")
        self.model_name = model_name
        # Higher-cost decoding is evaluation-only until paired acoustic
        # evidence and owner hardware review justify a new default.
        self.experimental_adaptive = bool(experimental_adaptive)
        self.model = None
        self.device = None

    def load(self, download=False):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(self.model_name, device="cpu", compute_type="int8",
                                  cpu_threads=4, download_root=str(MODEL_CACHE),
                                  local_files_only=not download)
        return self.model

    def microphones(self):
        import sounddevice as sd
        return [(i, d["name"]) for i, d in enumerate(sd.query_devices())
                if d["max_input_channels"] > 0]

    def record(self, seconds=8, progress=None, stop=None):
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
        chunks=capture_input(stream,rate,seconds,report,stop=stop)
        if not chunks:
            raise ValueError("Recording ended before speech was captured. Try again.")
        audio=np.concatenate([chunk.reshape(-1) for chunk in chunks])
        if not np.isfinite(audio).all() or float(np.sqrt(np.mean(audio ** 2))) < MIN_RMS:
            raise ValueError("No usable speech detected; check microphone volume.")
        # Modest peak-limited gain for quiet speech; never amplify rejected silence.
        rms = float(np.sqrt(np.mean(audio ** 2)))
        peak = float(np.max(np.abs(audio)))
        audio = audio * min(4.0, max(1.0, 0.035/max(rms,1e-9)), 0.95/max(peak,1e-9))
        if rate != 16000:
            # Resample in memory, never write raw audio to disk.
            from scipy.signal import resample_poly
            from math import gcd
            factor = gcd(rate, 16000)
            audio = resample_poly(audio, 16000 // factor, rate // factor).astype(np.float32)
        return audio

    def _decode(self, audio, language, *, vad=True, multilingual=None, beam=5):
        segments, info = self.model.transcribe(audio, task="transcribe",
            language=None if language == "auto" else language, beam_size=beam,
            vad_filter=vad, vad_parameters={"speech_pad_ms":400,"min_silence_duration_ms":500},
            word_timestamps=True, condition_on_previous_text=False,
            multilingual=(language == "auto" if multilingual is None else multilingual))
        segments=list(segments)
        transcript=summarize_segments(segments,info)
        return transcript,info,decode_quality(segments,transcript)

    def transcribe(self, audio, language="auto"):
        if self.model is None:
            self.load(download=False)
        self.last_recognition={"decodes":0,"route":"baseline"}
        def decode(*args,**kwargs):
            self.last_recognition["decodes"]+=1
            return self._decode(*args,**kwargs)
        # Retain the exact baseline call as the first hypothesis, including
        # the explicitly selected language and no supplied vocabulary.
        original,info,score=decode(audio,language)
        # Real in-memory 16 kHz PCM only. File/path and compatibility callers
        # retain baseline decoding. No additional model, cloud, or raw storage.
        if not (getattr(audio,"ndim",None)==1 and getattr(audio,"dtype",None) is not None):
            return original
        import numpy as np
        if len(audio)==0 or len(audio)>MAX_SECONDS*16000 or not np.isfinite(audio).all():
            return original
        duration=len(audio)/16000
        if float(np.sqrt(np.mean(audio**2)))<MIN_RMS:
            return Transcript("",original.language,0.0)
        result=original
        # Automatic language selection is intended for English and Spanish.
        # If the acoustic detector chooses another language, use its ranked
        # probabilities rather than the previous conversation's language.
        # Abstain when neither supported language has credible evidence.
        if language=="auto" and original.language not in ("en","es") and duration<=6:
            choice=supported_language_candidate(info)
            if choice:
                selected,probability=choice
                retry,_,retry_score=decode(audio,selected,vad=False,multilingual=False)
                if retry.text and retry_score>=0.45:
                    self.last_recognition["route"]="supported_language_recovery"
                    return Transcript(retry.text,selected,probability,
                                      tuple(dict.fromkeys(retry.uncertain+tuple(transcript_words(retry.text))))[:20])
            return original
        if not self.experimental_adaptive:
            return original
        # On short/low-quality auto speech, force only the model's own
        # supported detected language, bypass VAD that may clip short words.
        # Never supply expected phrases, choose by acoustic scores only.
        if language=="auto" and original.language in ("en","es") and duration<=6 and (
                not original.text or score<0.72 or original.language_probability<0.75):
            retry,_,retry_score=decode(audio,original.language,vad=False,multilingual=False)
            if retry.text and retry_score>score+0.035:
                result=Transcript(retry.text,original.language,original.language_probability,
                                  retry.uncertain)
                score=retry_score
                self.last_recognition["route"]="short_language_candidate"
        # A clear interior pause can separate languages. Keep the whole-clip
        # baseline unless each independently decoded region has supported,
        # different language evidence and usable speech. At most two extra
        # sequential decodes, with the same resident model.
        if language=="auto" and duration<=12 and duration>=2.0:
            split=interior_pause(audio)
            if split is not None and self.last_recognition["decodes"]<=2:
                left,l_info,l_score=decode(audio[:split],"auto")
                right,r_info,r_score=decode(audio[split:],"auto")
                if (left.text and right.text and left.language in ("en","es") and right.language in ("en","es")
                        and left.language!=right.language and min(left.language_probability,right.language_probability)>=0.60
                        and min(l_score,r_score)>=0.45 and (l_score+r_score)/2>=score-0.04):
                    result=Transcript(left.text+" "+right.text,left.language,
                                      min(left.language_probability,right.language_probability),
                                      tuple((left.uncertain+right.uncertain)[:20]))
                    self.last_recognition["route"]="bilingual_pause_regions"
        # Keep uncertainty visible; candidates are real ASR text, not a
        # correction of numbers, polarity, words or operator meaning.
        return result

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
    $voice = if ($female.Count -gt 0) { $female[0] } else { $voices[0] }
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
