"""Optional local neural speech, isolated from the core/STT environment.
All synthesis and playback take place offline. Setup is explicit and separate.
"""
import io
import hashlib
import json
from array import array
from math import sqrt
import os
from pathlib import Path
from time import perf_counter
import subprocess
import sys
import tempfile
import wave
from urllib.request import urlopen

BASE=Path.home()/".mia"/"neural-voice"
ROOT=Path(__file__).resolve().parent
VOICES=("Dora","Claude","Windows")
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

def selected_engine(voice,language):
    if voice not in VOICES or language not in ("en","es"):
        return "Windows"
    # Claude is Spanish-only. Dora's English synthesis is experimental.
    return "Dora" if voice=="Claude" and language=="en" else voice

def run(args,stdout=subprocess.DEVNULL,**kwargs):
    return subprocess.run([str(a) for a in args],creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),
                          stdout=stdout,stderr=subprocess.DEVNULL,**kwargs)

def asset_hash(path):
    # Hash current bytes. Windows timestamps may be unchanged after a same-size
    # rewrite; metadata alone cannot prove integrity.
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def asset_matches(path, name):
    try:
        stat = path.stat()
        size, expected = ASSET_INTEGRITY[name]
        return stat.st_size == size and asset_hash(path) == expected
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

def ready(voice):
    return (voice in ASSETS and env_python().is_file() and (BASE/(voice+".ready")).is_file()
            and all(asset_matches(BASE/name, name) for name,_ in ASSETS[voice]))

def synthesize(text,voice,language):
    """Generate a complete WAV in RAM; no user transcript or audio file saved."""
    buffer=io.BytesIO()
    if voice=="Dora":
        from kokoro_onnx import Kokoro
        import numpy as np
        engine=Kokoro(str(BASE/"kokoro-v1.0.onnx"),str(BASE/"voices-v1.0.bin"))
        # Use the same voice vector for English; pronunciation/accent needs audition.
        samples,rate=engine.create(text,voice="ef_dora",speed=1.0,lang="es" if language=="es" else "en-us")
        samples=np.asarray(samples)
        if not samples.size or not np.isfinite(samples).all() or float(np.max(np.abs(samples)))<.0001:
            raise ValueError("Silent or invalid synthesis.")
        with wave.open(buffer,"wb") as out:
            out.setnchannels(1); out.setsampwidth(2); out.setframerate(int(rate))
            out.writeframes((np.clip(samples,-1,1)*32767).astype("<i2").tobytes())
    elif voice=="Claude" and language=="es":
        from piper import PiperVoice
        engine=PiperVoice.load(str(BASE/"es_MX-claude-high.onnx"))
        with wave.open(buffer,"wb") as out:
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

def wave_visemes(audio):
    """Derive approximate mouth opening from 60 ms windows of actual PCM."""
    with wave.open(io.BytesIO(audio), "rb") as wav:
        if wav.getsampwidth() != 2 or not 1 <= wav.getnchannels() <= 2:
            raise ValueError("Unsupported speech PCM.")
        rate = wav.getframerate()
        window = max(1, round(rate * 0.06))
        positions = []
        for position in range(0, wav.getnframes(), window):
            samples = array("h")
            samples.frombytes(wav.readframes(window))
            if sys.byteorder != "little":
                samples.byteswap()
            rms = sqrt(sum(sample * sample for sample in samples) / len(samples))
            viseme = 0 if rms < 280 else 5 if rms < 1600 else 1
            start = round(position * 1000 / rate)
            if not positions or positions[-1][1] != viseme:
                positions.append((start, viseme))
        return positions

def render_audio(text, engine, language):
    return run([env_python(),ROOT/"mia_neural_voice.py","render",engine,language],
               input=json.dumps({"text":text},ensure_ascii=True).encode("ascii"),
               stdout=subprocess.PIPE,timeout=max(300,len(text)*2+120))

def speak_neural(text,voice,language,emit=None,diagnostic=None,timings=None,on_ready=None,cache=None):
    """True=played fully, None=not started/fallback safe, False=playback uncertain.
    Never repeat speech after an uncertain playback failure.
    """
    engine=selected_engine(voice,language)
    report = diagnostic or (lambda _message: None)
    key = (text,engine,language)
    cached = cache is not None and cache.get("key") == key
    if timings is not None:
        timings["neural_audio_cache_hit"] = bool(cached)
    if sys.platform!="win32" or (not cached and not ready(engine)):
        report(f"{engine} installation or Windows playback support is unavailable.")
        return None
    if cached:
        audio, cues = cache["audio"], cache["cues"]
        if timings is not None:
            timings[f"{engine}_synthesis_ms"] = 0.0
    else:
        started = perf_counter()
        try:
            result=render_audio(text,engine,language)
        except OSError:
            report(f"{engine} could not start the installed synthesis engine.")
            return None
        except subprocess.TimeoutExpired:
            report(f"{engine} synthesis timed out before playback.")
            return None
        finally:
            if timings is not None:
                timings[f"{engine}_synthesis_ms"] = round((perf_counter() - started) * 1000, 3)
        if result.returncode != 0:
            report(f"{engine} synthesis failed before playback.")
            return None
        try:
            audio = result.stdout
            cues = wave_visemes(audio)
            if not cues:
                raise ValueError("Empty speech audio.")
        except (EOFError, ValueError, wave.Error):
            report(f"{engine} synthesis returned invalid audio.")
            return None
    # Notify the UI only after the complete WAV and mouth cues are ready.
    if on_ready is not None:
        on_ready()
    started = perf_counter()
    try:
        if emit is not None:
            emit({"wave_visemes": cues})
        play_audio(audio)
    except (OSError, RuntimeError):
        report(f"{engine} waveform was synthesized. Windows audio playback failed.")
        return False
    finally:
        if timings is not None:
            timings[f"{engine}_playback_ms"] = round((perf_counter() - started) * 1000, 3)
    if cache is not None:
        cache.clear()
        cache.update(key=key,audio=audio,cues=cues)
    return True

def play_audio(audio):
    """Synchronous in-memory WAV playback, compatible with Python 3.10–3.13."""
    import winsound
    # SND_SYNC is zero/default; the named constant only exists in Python 3.14+.
    winsound.PlaySound(audio,winsound.SND_MEMORY|winsound.SND_NODEFAULT)

def prohibit_network(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex"):
        raise RuntimeError("Neural synthesis runs offline.")

def main():
    try:
        action,voice=sys.argv[1:3]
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
        audio=synthesize(text,voice,language)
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
