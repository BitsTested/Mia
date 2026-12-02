"""Synthetic speech smoke test; no real microphone or personal database used."""
import json
import re
import subprocess
import wave
import numpy as np
from math import gcd
from scipy.signal import resample_poly
import tempfile
from pathlib import Path
from mia_voice import LocalSpeech
from mia_context import terms

def main():
    speech = LocalSpeech()
    speech.load(download=False)
    cases = [
        ("en", "en-us", "The blue garden has three flowers.", {"blue", "garden", "flower"}),
        ("es", "es", "El jardín azul tiene tres flores.", {"blue", "garden", "flower"}),
    ]
    results = []
    with tempfile.TemporaryDirectory() as d:
        for language, voice, sentence, expected in cases:
            path = Path(d) / (language + ".wav")
            subprocess.run(["espeak-ng", "-v", voice, "-s", "140", "-w", str(path), sentence], check=True)
            with wave.open(str(path), "rb") as wav:
                assert wav.getnchannels() == 1 and wav.getsampwidth() == 2
                rate = wav.getframerate()
                samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32) / 32768
            factor = gcd(rate, 16000)
            audio = resample_poly(samples, 16000 // factor, rate // factor).astype(np.float32)
            transcript = speech.transcribe(audio, language)
            matched = expected & terms(transcript.text)
            result = {"language":language, "expected":sentence, "transcript":transcript.text,
                      "matched":sorted(matched), "uncertain":list(transcript.uncertain),
                      "pass":transcript.language == language and len(matched) >= 2}
            results.append(result)
            print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if all(r["pass"] for r in results) else 1

if __name__ == "__main__":
    raise SystemExit(main())
