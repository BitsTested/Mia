"""Optional local neural speech, isolated from the core/STT environment.
All synthesis and playback take place offline. Setup is explicit and separate.
"""
import io
import hashlib
import json
from array import array
from math import sqrt
import os
import re
from pathlib import Path
from time import perf_counter
import subprocess
import shutil
import struct
import queue
import threading
from contextlib import redirect_stdout
import sys
import tempfile
import wave
from urllib.request import urlopen

BASE=Path.home()/".mia"/"neural-voice"
ROOT=Path(__file__).resolve().parent
VOICES=("Dora","Claude","Windows")
CLAUDE_ENGLISH_PREVIEW = "claude-english-preview"
CLAUDE_ENGLISH_PREVIEW_TEXT = "Good morning. How are you feeling today? I'm ready whenever you are."
CLAUDE_PREVIEW_PHONES = str.maketrans({"ɹ":"ɾ", "ɚ":"eɾ", "ɝ":"eɾ", "θ":"t", "ð":"d", "ɛ":"e", "v":"β"})
DORA_REGIONAL_ENGLISH_PHONES = str.maketrans({
    "ɹ":"ɾ", "ɚ":"eɾ", "ɝ":"eɾ", "θ":"t", "ð":"d", "æ":"a", "ʌ":"ɐ",
})
CLAUDE_REGIONAL_ENGLISH_PHONES = str.maketrans({"ɚ":"eɾ", "ɝ":"eɾ", "θ":"t", "ð":"d", "v":"β"})
DORA_REGIONAL_SPEED = {"en":1.03, "es":1.04, "mixed":1.03}
REGIONAL_MIXED_PHRASES = (("es", "Epa,"), ("en", "I'm ready."), ("es", "Vamos a empezar."))
REGIONAL_MIXED_TEXT = " ".join(text for _, text in REGIONAL_MIXED_PHRASES)
# Keep primary stress and the English R in the fixed short switch, where the
# regular English projection sometimes obscured "I'm ready" in QA.
CLAUDE_MIXED_ENGLISH_IPA = "ˈaɪm ɹˈɛdi."
REGIONAL_PREVIEW_TEXT = {
    "en": CLAUDE_ENGLISH_PREVIEW_TEXT,
    "es": "Epa, ¿cómo estás? ¡Qué chévere, pana! Estoy lista para entrenar. Vamos a empezar.",
    "mixed": REGIONAL_MIXED_TEXT,
}
KOKORO="https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
PIPER="https://huggingface.co/rhasspy/piper-voices/resolve/0c9c5d340496a47205a799eb046aab69334a88e9/es/es_MX/claude/high/"
ASSETS={"Dora":(("kokoro-v1.0.onnx",KOKORO+"kokoro-v1.0.onnx"),("voices-v1.0.bin",KOKORO+"voices-v1.0.bin")),
        "Claude":(("es_MX-claude-high.onnx",PIPER+"es_MX-claude-high.onnx"),("es_MX-claude-high.onnx.json",PIPER+"es_MX-claude-high.onnx.json"))}
PACKAGES={"Dora":"kokoro-onnx==0.6.1","Claude":"piper-tts==1.3.0"}
VOICE_PACK_VERSION = "2026.12.02.1"
# Verified against the offline synthesis inventory from GitHub Actions 46987761887.
ASSET_INTEGRITY = {
    "kokoro-v1.0.onnx": (325505369, "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a"),
    "voices-v1.0.bin": (28214398, "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"),
    "es_MX-claude-high.onnx": (63122309, "3ef40a71ea63852cd8ab7e6fa7d2ecdcfa67a0b47c9c48e3f10e02ee02083ea0"),
    "es_MX-claude-high.onnx.json": (4963, "1afc81f703c0e4cb3b4d7c0dca096b8b54a98806807f0170cf5eb5557723c12d"),
}

def env_python():
    return BASE/"venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")

def selected_engine(voice,language,*,regional=False):
    if regional and voice in ASSETS and language in ("en","es","mixed"):
        return voice
    if voice not in VOICES or language not in ("en","es"):
        return "Windows"
    # Claude is Spanish-only. Dora's English synthesis is experimental.
    return "Dora" if voice=="Claude" and language=="en" else voice

def validate_preview(text, voice, language, preview):
    if preview is not None and (preview, voice, language, text) != (
        CLAUDE_ENGLISH_PREVIEW, "Claude", "en", CLAUDE_ENGLISH_PREVIEW_TEXT
    ):
        raise ValueError("Claude English preview supports only the fixed audition phrase.")

def validate_voice_request(text, voice, language, preview, regional):
    validate_preview(text, voice, language, preview)
    if language not in ("en","es","mixed") or type(regional) is not bool:
        raise ValueError("Invalid voice language or speech mode.")
    if regional and (voice not in ASSETS or preview is not None):
        raise ValueError("Invalid regional speech request.")
    if language == "mixed" and (not regional or text != REGIONAL_MIXED_TEXT):
        raise ValueError("Mixed-language synthesis requires the annotated audition text.")

def run(args,stdout=subprocess.DEVNULL,**kwargs):
    return subprocess.run([str(a) for a in args],creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),
                          stdout=stdout,stderr=subprocess.DEVNULL,**kwargs)

def run_cancellable(args, payload, timeout, cancelled, *, stdout=subprocess.DEVNULL):
    """Communicate with one MIA-owned child and reap it on interruption."""
    if cancelled():
        return None
    command = [str(arg) for arg in args]
    with subprocess.Popen(command,stdin=subprocess.PIPE,stdout=stdout,stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as child:
        deadline = perf_counter() + timeout
        communicated = False
        try:
            while not cancelled():
                remaining = deadline - perf_counter()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command,timeout)
                try:
                    output, _ = child.communicate(input=payload,timeout=min(remaining,.05))
                except subprocess.TimeoutExpired:
                    payload = None
                    continue
                communicated = True
                return subprocess.CompletedProcess(command,child.returncode,stdout=output)
            return None
        finally:
            if not communicated:
                if child.poll() is None:
                    child.kill()
                child.communicate()

def asset_hash(path, *, cancelled=None):
    # Hash current bytes. Windows timestamps may be unchanged after a same-size
    # rewrite; metadata alone cannot prove integrity.
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while cancelled is None or not cancelled():
            chunk = source.read(1024 * 1024)
            if not chunk:
                return digest.hexdigest()
            digest.update(chunk)
    return None

def asset_matches(path, name, *, cancelled=None):
    try:
        stat = path.stat()
        size, expected = ASSET_INTEGRITY[name]
        return stat.st_size == size and asset_hash(path,cancelled=cancelled) == expected
    except OSError:
        return False

def download(name,url):
    target=BASE/name
    if asset_matches(target, name):
        return
    max_size, _ = ASSET_INTEGRITY[name]
    partial = None
    try:
        total=0
        with urlopen(url,timeout=60) as response, tempfile.NamedTemporaryFile(dir=BASE, suffix=".partial", delete=False) as out:
            partial = Path(out.name)
            if not response.geturl().startswith("https://"):
                raise ValueError("Voice download must use HTTPS.")
            while True:
                data=response.read(1024*1024)
                if not data:
                    break
                total+=len(data)
                if total > max_size:
                    raise ValueError(f"Voice asset exceeded its manifest size: {name}")
                out.write(data)
        if not asset_matches(partial, name):
            raise ValueError(f"Voice asset failed its integrity check: {name}")
        os.replace(partial,target)
    finally:
        if partial is not None:
            partial.unlink(missing_ok=True)

def prepare(voice,progress):
    """Run only after explicit setup consent. Does not transmit conversation."""
    if voice not in ASSETS:
        raise ValueError("Choose Dora or Claude.")
    BASE.mkdir(parents=True,exist_ok=True)
    marker=BASE/(voice+".ready")
    marker.unlink(missing_ok=True)
    python=env_python()
    if not python.is_file():
        base=Path(getattr(sys,"_base_executable",sys.executable))
        if base.name.lower()=="pythonw.exe":
            base=base.with_name("python.exe")
        progress("Creating isolated neural voice environment...")
        if run([base,"-m","venv",BASE/"venv"],timeout=180).returncode:
            raise RuntimeError("Voice environment setup failed.")
    progress("Installing "+voice+" speech engine...")
    if run([python,"-m","pip","install","--disable-pip-version-check",PACKAGES[voice]],timeout=900).returncode:
        raise RuntimeError("Voice package installation failed.")
    for name,url in ASSETS[voice]:
        progress("Preparing "+name+"...")
        download(name,url)
    progress("Checking local "+voice+" synthesis...")
    if run([python,ROOT/"mia_neural_voice.py","probe",voice],timeout=180).returncode:
        raise RuntimeError("Local voice synthesis check failed. Existing voice is unchanged.")
    marker.write_text("verified synthesis\n",encoding="ascii")
    return voice

def ready(voice, *, cancelled=None):
    return (voice in ASSETS and env_python().is_file() and (BASE/(voice+".ready")).is_file()
            and all(asset_matches(BASE/name,name,cancelled=cancelled) for name,_ in ASSETS[voice]))

def regional_english_phones(phones, voice, supported=None):
    # eSpeak sometimes emits a stressed central vowel without the R in
    # words such as "work". Keep the rhotic target for both trial voices.
    phones = phones.replace("ɜːɹ", "eɾ").replace("ɜː", "eɾ")
    from mia_venezuelan_accent import venezuelan_english_phones
    if voice == "Dora":
        phones = phones.translate(DORA_REGIONAL_ENGLISH_PHONES)
    else:
        # Preserve Claude's clear English onset; her distinct identity remains.
        phones = re.sub(r"(?<=\S)ɹ", "ɾ", phones)
        phones = phones.translate(CLAUDE_REGIONAL_ENGLISH_PHONES)
    return venezuelan_english_phones(phones, supported)


def claude_preview_phonemes(engine, text, *, regional=False):
    original = engine.config.espeak_voice
    try:
        engine.config.espeak_voice = "en-us"
        groups = ["".join(group) for group in engine.phonemize(text) if group]
    finally:
        engine.config.espeak_voice = original
    if regional:
        groups = [regional_english_phones(group,"Claude",engine.config.phoneme_id_map) for group in groups]
    else:
        groups = [group.translate(CLAUDE_PREVIEW_PHONES) for group in groups]
    if not groups or any(phone not in engine.config.phoneme_id_map for group in groups for phone in group):
        raise ValueError("Unsupported phonemes in Claude English synthesis.")
    return groups

def write_claude_english_preview(engine, text, out):
    if engine.config.sample_rate != 22050 or engine.config.espeak_voice != "es-419":
        raise ValueError("Claude English preview requires the prepared Mexican Spanish voice.")
    write_claude_wave(engine, claude_preview_phonemes(engine, text), out, accented_english=True)

def write_claude_wave(engine, groups, out, *, accented_english, regional=False):
    import numpy as np
    from piper import SynthesisConfig

    rate = engine.config.sample_rate
    settings = (SynthesisConfig(length_scale=1.08, noise_scale=0.10, noise_w_scale=0.10) if accented_english else
                SynthesisConfig(length_scale=1.0, noise_scale=0.28, noise_w_scale=0.34))
    if regional:
        settings = (SynthesisConfig(length_scale=1.05, noise_scale=0.035, noise_w_scale=0.06)
                    if accented_english else
                    SynthesisConfig(length_scale=1.02, noise_scale=0.23, noise_w_scale=0.29))
    pause = 0.14 if regional else 0.16
    silence = np.zeros(round(rate * pause), dtype=np.float32)
    parts = []
    for group in groups:
        if any(phone not in engine.config.phoneme_id_map for phone in group):
            raise ValueError("Claude has no model mapping for a phoneme in this sentence.")
        phoneme_ids = engine.phonemes_to_ids(list(group))
        audio = engine.phoneme_ids_to_audio(phoneme_ids, settings)
        if not audio.size or not np.isfinite(audio).all():
            raise ValueError("Invalid Claude preview sentence waveform.")
        fade_frames = min(round(rate * 0.01), len(audio) // 2)
        if fade_frames:
            ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, fade_frames))
            audio[:fade_frames] *= ramp
            audio[-fade_frames:] *= ramp[::-1]
        if parts:
            parts.append(silence)
        parts.append(audio)
    audio = np.concatenate(parts)
    peak = np.max(np.abs(audio))
    if peak < 0.001:
        raise ValueError("Silent Claude preview waveform.")
    pcm = np.rint(0.8 * 32767 * audio / peak).astype("<i2")
    out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
    out.writeframes(pcm.tobytes())

def regional_phonemes(engine, voice, text, language):
    # Only the controlled mixed-language sample has trusted phrase boundaries.
    # Never guess the pronunciation language of an arbitrary name or word.
    phrases = REGIONAL_MIXED_PHRASES if language == "mixed" else ((language, text),)
    groups = []
    for locale, phrase in phrases:
        if voice == "Dora":
            phones = engine.tokenizer.phonemize(phrase, lang="es-419" if locale == "es" else "en-us")
            from mia_venezuelan_accent import venezuelan_spanish_phones
            # Kokoro drops phones outside its vocabulary. Check it before replacing a sound.
            supported = getattr(engine.tokenizer, "vocab", None)
            groups.append(regional_english_phones(phones,"Dora",supported) if locale == "en" else venezuelan_spanish_phones(phones,supported))
        elif locale == "en" and language == "mixed":
            from mia_venezuelan_accent import venezuelan_english_phones
            supported = getattr(getattr(engine, "config", None), "phoneme_id_map", None)
            groups.append(venezuelan_english_phones(CLAUDE_MIXED_ENGLISH_IPA,supported))
        elif locale == "en":
            groups.extend(claude_preview_phonemes(engine, phrase, regional=True))
        else:
            from mia_venezuelan_accent import venezuelan_spanish_phones
            supported = getattr(getattr(engine, "config", None), "phoneme_id_map", {})
            groups.extend(venezuelan_spanish_phones("".join(group), supported)
                          for group in engine.phonemize(phrase) if group)
    if not groups or not any(group.strip() for group in groups):
        raise ValueError("No speech phonemes found.")
    return groups


def load_engine(voice, *, threads=2):
    """Use a bounded CPU pool for the app's one resident synthesis worker."""
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    path = BASE / ASSETS[voice][0][0]
    session = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
    if voice == "Dora":
        from kokoro_onnx import Kokoro
        return Kokoro.from_session(session,str(BASE/"voices-v1.0.bin"))
    from piper import PiperVoice
    from piper.config import PiperConfig
    config=PiperConfig.from_dict(json.loads(path.with_suffix(".onnx.json").read_text(encoding="utf-8")))
    return PiperVoice(session=session,config=config)

def synthesize(text,voice,language,engines=None,*,preview=None,regional=False):
    """Generate a complete WAV in RAM; no user transcript or audio file saved."""
    validate_voice_request(text, voice, language, preview, regional)
    buffer=io.BytesIO()
    engines={} if engines is None else engines
    if voice=="Dora":
        import numpy as np
        if voice not in engines:
            engines.clear()
            engines[voice]=load_engine(voice)
        engine=engines[voice]
        if regional:
            phones = " ".join(regional_phonemes(engine, voice, text, language))
            samples,rate=engine.create(phones,voice="ef_dora",speed=DORA_REGIONAL_SPEED[language],is_phonemes=True)
        else:
            samples,rate=engine.create(text,voice="ef_dora",speed=1.0,lang="es" if language=="es" else "en-us")
        samples=np.asarray(samples)
        if not samples.size or not np.isfinite(samples).all() or float(np.max(np.abs(samples)))<.0001:
            raise ValueError("Silent or invalid synthesis.")
        with wave.open(buffer,"wb") as out:
            out.setnchannels(1); out.setsampwidth(2); out.setframerate(int(rate))
            out.writeframes((np.clip(samples,-1,1)*32767).astype("<i2").tobytes())
    elif voice=="Claude" and (language=="es" or preview is not None or regional):
        if voice not in engines:
            engines.clear()
            engines[voice]=load_engine(voice)
        engine=engines[voice]
        with wave.open(buffer,"wb") as out:
            if preview is not None:
                write_claude_english_preview(engine, text, out)
            elif regional:
                groups = regional_phonemes(engine, voice, text, language)
                write_claude_wave(engine, groups, out, accented_english=language!="es", regional=True)
            else:
                engine.synthesize_wav(text,out)
    else:
        raise ValueError("Unsupported voice/language.")
    data=buffer.getvalue()
    with wave.open(io.BytesIO(data),"rb") as wav:
        if wav.getnframes()<100 or wav.getsampwidth()!=2:
            raise ValueError("Invalid voice audio.")
        if not any(wav.readframes(wav.getnframes())):
            raise ValueError("Silent voice audio.")
    return data

def wave_visemes(audio, *, cancelled=None):
    """Derive approximate mouth opening from 60 ms windows of actual PCM."""
    with wave.open(io.BytesIO(audio), "rb") as wav:
        if wav.getsampwidth() != 2 or not 1 <= wav.getnchannels() <= 2:
            raise ValueError("Unsupported speech PCM.")
        rate = wav.getframerate()
        window = max(1, round(rate * 0.06))
        frames = wav.getnframes()
        frame_bytes = wav.getnchannels() * 2
        positions = []
        # A microphone turn already has NumPy in the desktop process.
        # Never import it on the critical path for a typed reply. A second
        # thread may still be importing it, so require all three operations.
        np = sys.modules.get("numpy")
        vector = np is not None and all(hasattr(np, name) for name in ("frombuffer", "einsum", "int64"))
        for position in range(0, frames, window):
            if cancelled is not None and cancelled():
                return None
            count = min(window, frames - position)
            frame = wav.readframes(count)
            if len(frame) != count * frame_bytes:
                raise ValueError("Truncated speech PCM.")
            if vector:
                # Widen before squaring, including the -32768 endpoint.
                samples = np.frombuffer(frame, dtype="<i2")
                energy = int(np.einsum("i,i->", samples, samples, dtype=np.int64))
            else:
                samples = array("h")
                samples.frombytes(frame)
                if sys.byteorder != "little":
                    samples.byteswap()
                energy = sum(sample * sample for sample in samples)
            rms = sqrt(energy / len(samples))
            viseme = 0 if rms < 280 else 5 if rms < 1600 else 1
            start = round(position * 1000 / rate)
            if not positions or positions[-1][1] != viseme:
                positions.append((start, viseme))
        return positions

def render_audio(text, engine, language, *, preview=None, regional=False, cancelled=None):
    validate_voice_request(text, engine, language, preview, regional)
    payload = {"text":text}
    if preview is not None:
        payload["preview"] = preview
    if regional:
        payload["regional"] = True
    command = [env_python(),ROOT/"mia_neural_voice.py","render",engine,language]
    data = json.dumps(payload,ensure_ascii=True).encode("ascii")
    timeout = max(300,len(text)*2+120)
    if cancelled is not None:
        return run_cancellable(command,data,timeout,cancelled,stdout=subprocess.PIPE)
    return run(command,input=data,stdout=subprocess.PIPE,timeout=timeout)

MAX_WAVE_BYTES=64*1024*1024

def read_exact(stream,count):
    data=stream.read(count)
    if len(data)!=count:
        raise EOFError("Voice worker closed its pipe.")
    return data


class WarmVoiceRenderer:
    """One offline voice process per desktop session, with a bounded pipe protocol.

    Never stores conversation on disk. Terminate on failure, engine change or
    shutdown. Retain the original single-render path for setup and CLI callers.
    """
    def __init__(self):
        self.process=None
        self.engine=None
        self.reused=False
        self.verified_process=None
        self._starting=False

    def close(self):
        child,self.process=self.process,None
        self._starting=False
        self.engine=None
        self.verified_process=None
        if child is None:
            return
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=3)
        for pipe in (child.stdin,child.stdout):
            if pipe is not None:
                pipe.close()

    def is_warm(self, engine):
        return (not self._starting and self.engine == engine and self.process is not None
                and self.process.poll() is None)

    def is_verified_warm(self, engine):
        return self.is_warm(engine) and self.verified_process is self.process

    def _start(self, engine):
        self.close()
        self.process=subprocess.Popen(
            [str(env_python()),str(ROOT/"mia_neural_voice.py"),"serve",engine],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        self.engine=engine
        self._starting=True

    def verify_cold(self, engine, cancelled=None):
        """Overlap installed library imports with the first Dora asset hash.

        The waiting child receives no text and cannot load weights until the
        full byte check succeeds. Never start a second worker alongside one
        already resident, or expose this child to streaming as a warm voice.
        """
        if (engine == "Dora" and self.process is None and env_python().is_file()
                and (BASE/"Dora.ready").is_file()
                and all((BASE/name).is_file() for name, _ in ASSETS[engine])):
            try:
                self._start(engine)
            except OSError:
                return False
        ok = False
        try:
            ok = ready(engine, **({"cancelled":cancelled} if cancelled is not None else {}))
            return ok
        finally:
            if not ok and self._starting:
                self.close()

    def render(self,text,engine,language,*,preview=None,regional=False,cancelled=None,warm_only=False,
               require_verified=False):
        validate_voice_request(text, engine, language, preview, regional)
        self.reused=self.is_warm(engine)
        if ((cancelled is not None and cancelled()) or (warm_only and not self.reused)
                or (require_verified and not self.is_verified_warm(engine))):
            if self._starting:
                self.close()
            return subprocess.CompletedProcess("voice-worker",3,stdout=b"")
        if not self.reused and not (self._starting and self.engine == engine):
            self._start(engine)
        self._starting=False
        child=self.process
        outcome=queue.Queue(maxsize=1)
        def exchange():
            try:
                payload = {"text":text,"language":language}
                if preview is not None:
                    payload["preview"] = preview
                if regional:
                    payload["regional"] = True
                request=json.dumps(payload,ensure_ascii=True).encode("ascii")+b"\n"
                child.stdin.write(request)
                child.stdin.flush()
                size=struct.unpack("<I",read_exact(child.stdout,4))[0]
                if size>MAX_WAVE_BYTES:
                    raise ValueError("Voice worker returned oversized audio.")
                outcome.put(read_exact(child.stdout,size) if size else b"")
            except Exception as exc:
                outcome.put(exc)
        thread=threading.Thread(target=exchange,daemon=True)
        thread.start()
        timeout=max(300,len(text)*2+120)
        deadline=perf_counter()+timeout
        try:
            while True:
                if cancelled is not None and cancelled():
                    self.close()
                    return subprocess.CompletedProcess("voice-worker",3,stdout=b"")
                remaining=deadline-perf_counter()
                if remaining <= 0:
                    raise queue.Empty
                try:
                    data=outcome.get(timeout=remaining if cancelled is None else min(remaining,.05))
                    break
                except queue.Empty:
                    if cancelled is None:
                        raise
            if isinstance(data,Exception):
                raise OSError("Voice worker protocol failed.") from data
            if not data:
                self.close()
            return subprocess.CompletedProcess("voice-worker",0 if data else 3,stdout=data)
        except queue.Empty:
            self.close()
            raise subprocess.TimeoutExpired("voice-worker",timeout)
        except OSError:
            self.close()
            raise
        finally:
            thread.join(timeout=5)


def serve_voice(voice):
    if voice not in ASSETS:
        return 3
    sys.addaudithook(prohibit_network)
    if voice == "Dora":
        # Import only. Sessions and asset reads still happen in synthesize
        # after the desktop has checked both SHA-256 digests.
        with redirect_stdout(sys.stderr):
            import kokoro_onnx
    engines={}
    output=sys.stdout.buffer
    for line in sys.stdin.buffer:
        try:
            if len(line)>100000:
                raise ValueError("Oversized voice request.")
            payload=json.loads(line)
            text,language=payload["text"],payload["language"]
            if not isinstance(text,str) or not 1<=len(text)<=8000 or language not in ("en","es","mixed"):
                raise ValueError("Invalid voice request.")
            with redirect_stdout(sys.stderr):
                audio=synthesize(text,voice,language,engines,preview=payload.get("preview"),
                                 regional=payload.get("regional",False))
            if len(audio)>MAX_WAVE_BYTES:
                raise ValueError("Oversized waveform.")
        except Exception:
            audio=b""
        output.write(struct.pack("<I",len(audio)))
        output.write(audio)
        output.flush()
        if not audio:
            return 3
        # The parent owns the replay cache. Drop the worker's request and
        # waveform before blocking on stdin or allocating the next WAV.
        del line, payload, text, audio
    return 0


def speak_neural(text,voice,language,emit=None,diagnostic=None,timings=None,on_ready=None,cache=None,renderer=None,stop=None,*,preview=None,regional=False,rate=1.0):
    """True=played or stopped, None=not started/fallback safe, False=playback uncertain.
    Never repeat speech after an uncertain playback failure.
    """
    if stop is not None and stop.is_set():
        return True
    prepared = prepare_neural(text,voice,language,diagnostic=diagnostic,timings=timings,cache=cache,
                              renderer=renderer,preview=preview,regional=regional,
                              cancelled=stop.is_set if stop is not None else None)
    if stop is not None and stop.is_set():
        return True
    if prepared is None:
        return None
    return play_prepared(prepared,emit=emit,diagnostic=diagnostic,timings=timings,on_ready=on_ready,
                         cache=cache if preview is None else None,stop=stop,rate=rate)


def prepare_neural(text,voice,language,*,diagnostic=None,timings=None,cache=None,renderer=None,
                   preview=None,regional=False,cancelled=None,warm_only=False):
    """Prepare a WAV and its mouth cues. Overlap can require an already loaded voice."""
    if cancelled is not None and cancelled():
        return None
    validate_voice_request(text, voice, language, preview, regional)
    engine=selected_engine(voice,language,regional=regional) if preview is None else voice
    if preview is not None:
        cache = None
    report = diagnostic or (lambda _message: None)
    key = (text,engine,language,"regional") if regional else (text,engine,language)
    cached = cache is not None and cache.get("key") == key
    if timings is not None:
        timings["neural_audio_cache_hit"] = bool(cached)
    available_player = sys.platform == "win32" or (sys.platform == "linux" and linux_player() is not None)
    cancellation = {"cancelled": cancelled} if cancelled is not None else {}
    readiness_started = perf_counter()
    owned_renderer = isinstance(renderer, WarmVoiceRenderer)
    verified_warm = renderer.is_verified_warm(engine) if owned_renderer else (
        renderer is not None and renderer.is_warm(engine) if warm_only else False)
    verifier = renderer.verify_cold if owned_renderer else ready
    freshly_verified = (available_player and not (warm_only or cached or verified_warm)
                        and verifier(engine,**cancellation))
    available_voice = available_player and (verified_warm or freshly_verified or (cached and not warm_only))
    if timings is not None:
        timings[f"{engine}_readiness_check_ms"] = round((perf_counter()-readiness_started)*1000,3)
    if cancelled is not None and cancelled():
        if owned_renderer and freshly_verified and renderer._starting:
            renderer.close()
        return None
    if not available_voice:
        report(f"{engine} installation or local audio playback is unavailable.")
        return None
    if cached:
        audio, cues = cache["audio"], cache["cues"]
        if timings is not None:
            timings[f"{engine}_synthesis_ms"] = 0.0
    else:
        started = perf_counter()
        try:
            render=renderer.render if renderer is not None else render_audio
            options = {"preview":preview} if preview is not None else {"regional":True} if regional else {}
            options.update(cancellation)
            if warm_only:
                options["warm_only"] = True
            elif owned_renderer and verified_warm and renderer.process is not None:
                # A sequential retry must stay sequential. Separately guard
                # against replacing a verified child without a fresh hash.
                options["require_verified"] = True
            result=render(text,engine,language,**options)
            if timings is not None:
                timings["voice_engine_reused"]=bool(renderer is not None and renderer.reused)
        except OSError:
            report(f"{engine} could not start the installed synthesis engine.")
            return None
        except subprocess.TimeoutExpired:
            report(f"{engine} synthesis timed out before playback.")
            return None
        finally:
            if timings is not None:
                timings[f"{engine}_synthesis_ms"] = round((perf_counter() - started) * 1000, 3)
        if result is None or (cancelled is not None and cancelled()):
            return None
        if result.returncode != 0:
            report(f"{engine} synthesis failed before playback.")
            return None
        try:
            audio = result.stdout
            cues_started = perf_counter()
            cues = wave_visemes(audio,**cancellation)
            if timings is not None:
                timings[f"{engine}_viseme_ms"] = round((perf_counter()-cues_started)*1000,3)
            if cues is None:
                return None
            if not cues:
                raise ValueError("Empty speech audio.")
            if freshly_verified and owned_renderer:
                # Reuse the loaded model in this child only. A new process must
                # recheck every on-disk asset, including after cancellation.
                renderer.verified_process = renderer.process
        except (EOFError, ValueError, wave.Error):
            report(f"{engine} synthesis returned invalid audio.")
            return None
    return {"key":key,"audio":audio,"cues":cues}


def retime_prepared(prepared, rate, *, cancelled=None):
    """Return a playable clip with cues derived from the PCM that will play."""
    if prepared.get("rate",1.0) == rate:
        return prepared
    from mia_speech_rate import faster_wav
    audio = faster_wav(prepared["audio"],rate,cancelled=cancelled)
    if audio is None:
        return None
    cues = wave_visemes(audio,cancelled=cancelled)
    if cues is None:
        return None
    return dict(prepared,audio=audio,cues=cues,rate=rate)


def play_prepared(prepared,*,emit=None,diagnostic=None,timings=None,on_ready=None,cache=None,stop=None,rate=1.0):
    """Play a prepared WAV with its own viseme timeline."""
    if stop is not None and stop.is_set():
        return True
    engine=prepared["key"][1]
    # Replaying a speed-adjusted reply must preserve its exact PCM and
    # cues together. Never use another utterance or retime a retimed clip.
    saved = cache.get("adjusted") if cache is not None else None
    try:
        if (saved and saved["rate"] == rate and saved["key"] == prepared["key"]
                and cache["audio"] is prepared["audio"]):
            adjusted = saved
        else:
            adjusted = retime_prepared(prepared,rate,cancelled=stop.is_set if stop is not None else None)
    except (ValueError,wave.Error,EOFError):
        if diagnostic is not None:
            diagnostic(f"{engine} could not prepare the selected playback speed.")
        return False
    if adjusted is None:
        return True
    audio, cues = adjusted["audio"], adjusted["cues"]
    # Notify the UI only after the complete WAV and mouth cues are ready.
    if on_ready is not None:
        on_ready()
    if stop is not None and stop.is_set():
        return True
    started = perf_counter()
    try:
        if emit is not None:
            emit({"wave_visemes":cues})
        if stop is None:
            play_audio(audio)
        elif not play_audio(audio,stop):
            return True  # User stopped playback; do not replay or cache partial audio.
    except (OSError, RuntimeError):
        if diagnostic is not None:
            diagnostic(f"{engine} waveform was synthesized. Local audio playback failed.")
        return False
    finally:
        if timings is not None:
            timings[f"{engine}_playback_ms"] = round((perf_counter() - started) * 1000, 3)
    if cache is not None and (stop is None or not stop.is_set()):
        cache.clear()
        cache.update(prepared)
        # At most one additional speed, in RAM only. Larger clips
        # continue to use the original single-waveform replay path.
        if adjusted is not prepared and len(audio) <= 2 * 1024 * 1024:
            cache["adjusted"] = adjusted
    return True

def linux_player():
    return shutil.which("pw-play") or shutil.which("aplay")


def play_audio(audio, stop=None):
    """Play locally, isolating cancellable playback in a private child."""
    if stop is not None and stop.is_set():
        return False
    payload = audio
    if sys.platform == "linux":
        player = linux_player()
        if player is None:
            raise OSError("No local Linux audio player.")
        with wave.open(io.BytesIO(audio), "rb") as source:
            timeout = source.getnframes() / source.getframerate() + 10
            if Path(player).name == "pw-play":
                command = [player, "--raw", "--rate", str(source.getframerate()),
                           "--channels", str(source.getnchannels()), "--format", "s16", "-"]
                payload = source.readframes(source.getnframes())
            else:
                command = [player, "-q", "-t", "wav"]
    elif stop is not None:
        script = "import sys,winsound; winsound.PlaySound(sys.stdin.buffer.read(),winsound.SND_MEMORY|winsound.SND_NODEFAULT)"
        command = [sys.executable, "-c", script]
        with wave.open(io.BytesIO(audio), "rb") as source:
            timeout = source.getnframes() / source.getframerate() + 10
    else:
        import winsound
        winsound.PlaySound(audio, winsound.SND_MEMORY | winsound.SND_NODEFAULT)
        return True
    try:
        if stop is None:
            subprocess.run(command, input=payload, check=True, timeout=timeout,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        result = run_cancellable(command,payload,timeout,stop.is_set)
        if result is None or stop.is_set():
            return False
        if result.returncode:
            raise RuntimeError("Local playback failed.")
        return True
    except subprocess.TimeoutExpired as exc:
        if stop is None:
            raise OSError("Local playback failed.") from exc
        raise RuntimeError("Local playback timed out.") from exc
    except subprocess.SubprocessError as exc:
        raise OSError("Local playback failed.") from exc

def prohibit_network(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex"):
        raise RuntimeError("Neural synthesis runs offline.")

def main():
    try:
        action,voice=sys.argv[1:3]
        if action=="serve":
            return serve_voice(voice)
        if action=="probe":
            synthesize("Hola, soy Mia. Estoy lista para conversar.",voice,"es")
            if voice=="Dora":
                synthesize("Hello, I am Mia. I am ready to talk.",voice,"en")
            return 0
        if action not in ("render", "speak"):
            return 3
        language=sys.argv[3]
        payload=json.loads(sys.stdin.read())
        text=payload["text"]
        if not isinstance(text,str) or not 1<=len(text)<=8000:
            return 3
        sys.addaudithook(prohibit_network)
        audio=synthesize(text,voice,language,preview=payload.get("preview"),
                         regional=payload.get("regional",False))
    except Exception as exc:
        print("Speech synthesis failed: "+type(exc).__name__,file=sys.stderr)
        return 3
    if action == "render":
        sys.stdout.buffer.write(audio)
        return 0
    try:
        play_audio(audio)
        return 0
    except Exception as exc:
        print("Windows audio playback failed: "+type(exc).__name__,file=sys.stderr)
        return 4

if __name__=="__main__":
    raise SystemExit(main())
