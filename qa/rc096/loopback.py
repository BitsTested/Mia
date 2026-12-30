"""Neural voice to desktop ASR screen with synthetic phrases, no playback or confirmation."""
import argparse
from hashlib import file_digest, sha256
from importlib.metadata import version
import io
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import wave

from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from qa.rc096.recognition import (DesktopSession, LocalSpeech, NoInference, WhisperModel,
                                  PIN, SHA, local, np, review, words)
import mia_neural_voice as voice


# Set before recording. Score the ordered target phrases separately from WER.
# Digit equivalents are accepted only in these checks. No edits to the draft.
BANK = {
    "en": (
        ("greeting", "Good morning, is the library open?", {"question": "library open"}),
        ("names", "Lucia called Mateo after lunch.", {"roles": "lucia called mateo"}),
        ("negation", "Do not erase the green label.",
         {"prohibition": "(?:do not|don t) erase", "object": "green label"}),
        ("quantity", "Send sixteen postcards and sixty envelopes.",
         {"counts": "(?:16|sixteen) postcards and (?:60|sixty) envelopes"}),
        ("combined", "Please tell Bruno not to buy seven tickets.",
         {"recipient": "bruno", "prohibition": "not to buy", "count": "(?:7|seven) tickets"}),
    ),
    "es": (
        ("greeting", "Buenos días, ¿está abierta la biblioteca?", {"question": "abierta la biblioteca"}),
        ("names", "Gabriela llamó a Tomás al mediodía.", {"roles": "gabriela llamo a tomas"}),
        ("negation", "No borres la etiqueta verde.",
         {"prohibition": "no borres", "object": "etiqueta verde"}),
        ("quantity", "Manda dieciséis postales y sesenta sobres.",
         {"counts": "(?:16|dieciseis) postales y (?:60|sesenta) sobres"}),
        ("combined", "Dile a Bruno que no compre siete entradas.",
         {"recipient": "bruno", "prohibition": "no compre", "count": "(?:7|siete) entradas"}),
    ),
}


def recognize(session, engine, locale, reference, checks, loaded):
    start = perf_counter()
    data = voice.synthesize(reference, engine, locale, engines=loaded, regional=True)
    rendered = perf_counter()
    with wave.open(io.BytesIO(data), "rb") as source:
        if source.getnchannels() != 1 or source.getsampwidth() != 2:
            raise ValueError("Expected mono 16-bit WAV")
        rate = source.getframerate()
        audio = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype("f") / 32768
    pcm = resample_poly(audio, 16000, rate).astype("f")
    prepared = perf_counter()
    row = review(session, reference, pcm)
    heard = " ".join(words(row["suggestion"]))
    saved = {name: bool(re.search(r"\b(?:" + pattern + r")\b", heard)) for name, pattern in checks.items()}
    row.update(voice=engine, locale=locale, reference=reference, words=len(words(reference)), checks=saved,
               fields_intact=all(saved.values()), source_rate=rate, duration_s=len(pcm)/16000,
               synthesis_s=rendered-start, preparation_s=prepared-rendered,
               wav_sha256=sha256(data).hexdigest(), pcm_sha256=sha256(pcm.tobytes()).hexdigest())
    return row


def run(cache, assets, output):
    sys.addaudithook(local)
    base = next(cache.glob("models*/snapshots/" + PIN))
    with (base/"model.bin").open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != SHA:
            raise ValueError("Unverified ASR")
    voice.BASE = assets
    verified = {}
    for engine in ("Dora", "Claude"):
        for name, _ in voice.ASSETS[engine]:
            if not voice.asset_matches(assets/name, name):
                raise ValueError(f"Unverified voice asset {name}")
            verified[name] = voice.ASSET_INTEGRITY[name][1]
    files = [ROOT/f for f in ("mia_desktop_session.py", "mia_voice.py", "mia_neural_voice.py",
                              "mia_venezuelan_accent.py", "qa/rc096/recognition.py",
                              "qa/cognitive/pipeline.py", "qa/1ef7/asr.py")]
    sources = {f.name: sha256(f.read_bytes()).hexdigest() for f in [*files, Path(__file__)]}
    packages = {p: version(p) for p in ("numpy", "scipy", "faster-whisper", "ctranslate2", "onnxruntime",
                                        "kokoro-onnx", "piper-tts", "espeakng-loader")}
    speech = LocalSpeech()
    start = perf_counter()
    speech.model = WhisperModel(str(base), device="cpu", compute_type="int8", cpu_threads=1,
                                local_files_only=True)
    asr_load = perf_counter()-start
    with TemporaryDirectory() as tmp, output.open("x", encoding="utf-8") as out:
        session = DesktopSession(Path(tmp)/"loopback.db", model=NoInference(), speech=speech, review_first=True)
        try:
            session.configure("auto", False, None)
            print(json.dumps(dict(sources=sources, versions=packages, asr_sha256=SHA, asr_load_s=asr_load,
                                  pin=PIN, voices=verified, regional=True, python=sys.version)), file=out, flush=True)
            loaded = {}
            for engine, locale in (("Dora", "en"), ("Dora", "es"), ("Claude", "es")):
                cold = engine not in loaded
                start = perf_counter()
                if cold:
                    loaded.clear()
                    loaded[engine] = voice.load_engine(engine, threads=1)
                load_time = perf_counter()-start
                for i, (group, text, checks) in enumerate(BANK[locale]):
                    row = recognize(session, engine, locale, text, checks, loaded)
                    row.update(group=group, voice_load_s=load_time if cold and i == 0 else None)
                    print(json.dumps(row, ensure_ascii=False, allow_nan=False), file=out, flush=True)
                    print(engine, locale, group, row["errors"], row["fields_intact"], flush=True)
        finally:
            session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("cache", "assets", "output"):
        parser.add_argument(key, type=Path)
    run(**vars(parser.parse_args()))
