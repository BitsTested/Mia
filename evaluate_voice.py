"""Real offline Whisper tests with synthetic audio and no personal data."""
import argparse
import json
import re
import subprocess
import sys
import wave
import numpy as np
from math import gcd
from scipy.signal import resample_poly
import tempfile
from pathlib import Path
from time import perf_counter
from mia_voice import LocalSpeech, MODEL_NAME, QA_MODEL_NAMES
from mia_context import terms


def reject_network(event, _args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname"):
        raise RuntimeError("Network is disabled for offline transcription QA.")


def sample(path, voice, sentence):
    subprocess.run(["espeak-ng", "-v", voice, "-s", "140", "-w", str(path), sentence], check=True)
    with wave.open(str(path), "rb") as wav:
        assert wav.getnchannels() == 1 and wav.getsampwidth() == 2
        rate = wav.getframerate()
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32) / 32768
    factor = gcd(rate, 16000)
    return resample_poly(samples, 16000 // factor, rate // factor).astype(np.float32)


def main(model_name=MODEL_NAME):
    sys.addaudithook(reject_network)
    speech = LocalSpeech(model_name)
    started = perf_counter()
    speech.load(download=False)
    print(json.dumps({"whisper_model":model_name,"whisper_load_ms":round((perf_counter() - started) * 1000,3)}),flush=True)
    expected = {"blue", "garden", "flower"}
    english = "The blue garden has three flowers."
    spanish = "El jardín azul tiene tres flores."
    results = []
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "synthetic.wav"
        en = sample(path, "en-us", english)
        es = sample(path, "es", spanish)
        def check(name, audio, language, sentence, expected_language, keywords, minimum, *, exploratory=False, extra=None):
            start = perf_counter()
            transcript = speech.transcribe(audio, language)
            latency = (perf_counter() - start) * 1000
            matched = keywords & terms(transcript.text)
            output = transcript.text.casefold()
            echoed = [name for name in ("project mia","tideglass","ollama","codex","rog ally","meta quest") if name in output]
            passed = (expected_language in (None, transcript.language) and len(matched) >= minimum
                      and not echoed and (extra is None or extra(output)))
            result = {"case":name,"language":transcript.language,"expected":sentence,
                      "transcript":transcript.text,"matched":sorted(matched),"uncertain":list(transcript.uncertain),
                      "latency_ms":round(latency,3),"audio_seconds":round(len(audio)/16000,3),
                      "prompt_echoes":echoed,
                      "exploratory":exploratory,"pass":passed}
            results.append(result)
            print(json.dumps(result, ensure_ascii=False), flush=True)

        check("clean_english",en,"en",english,"en",expected,2)
        check("clean_spanish",es,"es",spanish,"es",expected,2)
        check("quiet_english",en * .18,"auto",english,"en",expected,2)
        noise = np.random.default_rng(42).normal(0,.013,len(es)).astype(np.float32)
        check("spanish_background_noise",es+noise,"auto",spanish,"es",expected,2)
        interrupted = np.concatenate((sample(path,"en-us","The blue garden"),
                                      np.zeros(9000,dtype=np.float32),
                                      sample(path,"en-us","has three flowers.")))
        check("interrupted_english",interrupted,"auto",english,"en",expected,2)
        check("short_spanish",sample(path,"es","Hola, buenos días."),"auto","Hola, buenos días.","es",{"hola","buenos","dias"},2)
        longer = "Please do not send twelve messages. Save the summary for Thursday morning."
        check("longer_british_english",sample(path,"en-gb",longer),"auto",longer,"en",{"send","messages","summary"},2,
              extra=lambda text: "not" in text and ("12" in text or "twelve" in text))
        mixed = np.concatenate((sample(path,"en-us","Please open the window."),
                                np.zeros(4000,dtype=np.float32),
                                sample(path,"es","Y después cierra la puerta.")))
        check("mixed_language",mixed,"auto","Please open the window. Y después cierra la puerta.",
              None,{"window","puerta","cierra"},3,exploratory=True)
        # Exploratory dialect/Spanglish baseline: synthetic voices cannot establish
        # real Philadelphia or Venezuelan accent accuracy; retain raw results.
        philly = "That jawn is nice, but you are drawlin."
        check("philly_colloquial_synthetic",sample(path,"en-us",philly),"auto",philly,"en",{"jawn","drawlin"},2,exploratory=True)
        venezuelan = "Epa pana, eso está chévere."
        check("venezuelan_vocab_synthetic",sample(path,"es",venezuelan),"auto",venezuelan,"es",{"epa","pana","chevere"},3,exploratory=True)
        code_switch = np.concatenate((sample(path,"es","Epa pana, no quiero"),
                                      np.zeros(1600,dtype=np.float32),
                                      sample(path,"en-us","that jawn.")))
        check("regional_code_switch_synthetic",code_switch,"auto","Epa pana, no quiero that jawn.",
              None,{"pana","quiero","jawn"},3,exploratory=True,
              extra=lambda text: bool(re.search(r"\bno\b",text)))
    return 0 if all(r["pass"] for r in results if not r["exploratory"]) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=QA_MODEL_NAMES, default=MODEL_NAME)
    args = parser.parse_args()
    raise SystemExit(main(args.model))
