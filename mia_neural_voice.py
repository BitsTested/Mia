"""Optional local neural speech, isolated from the core/STT environment.
All synthesis and playback take place offline. Setup is explicit and separate.
"""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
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

def env_python():
    return BASE/"venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")

def selected_engine(voice,language):
    if voice not in VOICES or language not in ("en","es"):
        return "Windows"
    # Claude is Spanish-only. Dora's English synthesis is experimental.
    return "Dora" if voice=="Claude" and language=="en" else voice

def run(args,**kwargs):
    return subprocess.run([str(a) for a in args],creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**kwargs)

def download(name,url):
    target=BASE/name
    if target.is_file() and target.stat().st_size:
        return
    partial=target.with_suffix(target.suffix+".partial")
    try:
        total=0
        with urlopen(url,timeout=60) as response,partial.open("wb") as out:
            if not response.geturl().startswith("https://"):
                raise ValueError("Voice download must use HTTPS.")
            while True:
                data=response.read(1024*1024)
                if not data:
                    break
                total+=len(data)
                if total>600*1024*1024:
                    raise ValueError("Voice file too large.")
                out.write(data)
        if not total:
            raise ValueError("Empty voice file.")
        os.replace(partial,target)
    finally:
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
    return voice in ASSETS and env_python().is_file() and (BASE/(voice+".ready")).is_file() and all((BASE/name).is_file() for name,_ in ASSETS[voice])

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

def speak_neural(text,voice,language):
    """True=played fully, None=not started/fallback safe, False=playback uncertain.
    Never repeat speech after an uncertain playback failure.
    """
    engine=selected_engine(voice,language)
    if sys.platform!="win32" or not ready(engine):
        return None
    try:
        result=run([env_python(),ROOT/"mia_neural_voice.py","speak",engine,language],
            input=json.dumps({"text":text},ensure_ascii=True),text=True,
            timeout=max(300,len(text)*2+120))
    except OSError:
        return None
    except subprocess.TimeoutExpired:
        return False
    return True if result.returncode==0 else None if result.returncode==3 else False

def play_audio(audio):
    """Synchronous in-memory WAV playback, compatible with Python 3.10–3.13."""
    import winsound
    # SND_SYNC is zero/default; the named constant only exists in Python 3.14+.
    winsound.PlaySound(audio,winsound.SND_MEMORY|winsound.SND_NODEFAULT)


def main():
    try:
        action,voice=sys.argv[1:3]
        if action=="probe":
            synthesize("Hola, soy Mia. Estoy lista para conversar.",voice,"es")
            if voice=="Dora":
                synthesize("Hello, I am Mia. I am ready to talk.",voice,"en")
            return 0
        if action!="speak":
            return 3
        language=sys.argv[3]
        payload=json.loads(sys.stdin.read())
        text=payload["text"]
        if not isinstance(text,str) or not 1<=len(text)<=8000:
            return 3
        audio=synthesize(text,voice,language)
    except Exception as exc:
        print("Speech synthesis failed: "+type(exc).__name__,file=sys.stderr)
        return 3
    try:
        play_audio(audio)
        return 0
    except Exception as exc:
        print("Windows audio playback failed: "+type(exc).__name__,file=sys.stderr)
        return 4

if __name__=="__main__":
    raise SystemExit(main())
