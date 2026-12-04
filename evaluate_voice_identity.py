"""Repeatable offline WAV comparisons for MIA's voice identity.

Run with Python from the prepared neural voice environment. This evaluator uses
fixed, synthetic text and does not make changes to user voice settings.
"""
import argparse
from contextlib import redirect_stdout
from dataclasses import dataclass
import hashlib
import io
import json
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
from time import perf_counter, process_time
import wave

import mia_neural_voice as voice


@dataclass(frozen=True)
class Audition:
    name: str
    language: str
    phrases: tuple[tuple[str, str], ...]

    @property
    def text(self):
        return " ".join(text for _, text in self.phrases)


AUDITIONS = (
    Audition("spanish-conversation", "es", (("es", "Epa, ¿cómo estás? ¿Qué más? ¿Todo bien?"),)),
    Audition("spanish-cheerful-fitness", "es", (("es", "¡Qué chévere, pana! Estoy lista para entrenar. Vamos a empezar."),)),
    Audition("spanish-explanation", "es", (("es", "Bueno, vamos a resolver eso. Gracias. Si te duele la cabeza, empieza por descansar y tomar agua."),)),
    Audition("english-conversation", "en", (("en", "Good morning. How are you feeling today? I'm ready whenever you are."),)),
    Audition("english-explanation", "en", (("en", "Let's figure this out together. Take a breath. We can work through the next step at your pace."),)),
    Audition("english-safety-instructions", "en", (("en", "Do not send 14 messages to Gabriela before Friday. We can work through the next step together."),)),
    Audition("spanglish-fitness", "es", voice.REGIONAL_MIXED_PHRASES),
)
CONFIGS = ("dora-original", "claude-original", "dora-regional-preview", "claude-phoneme-preview",
           "dora-regional-trial", "claude-regional-trial")
CONFIG_DETAILS = {
    "dora-original": "Kokoro ef_dora. eSpeak es for Spanish and mixed text, en-us for English. Speed 1.0.",
    "claude-original": "Piper Mexican Spanish with eSpeak es-419. English routes to original Dora in MIA.",
    "dora-regional-preview": "Kokoro ef_dora. eSpeak es-419 for Spanish segments and en-us for English segments. Speed 1.0.",
    "claude-phoneme-preview": "Piper Mexican Spanish speaker. eSpeak es-419 and en-us by annotated segment. "
                             "Length scale 1.08. Direct nonempty phoneme groups with 180 ms pauses and 5 ms fades.",
    "dora-regional-trial": "Production trial using Dora Kokoro vector, Latin American Spanish, distinct US-English phoneme projection and slightly brisker cadence.",
    "claude-regional-trial": "Production trial using Claude throughout, with preserved English onsets, Spanish-influenced rhotics and a low-noise sentence render.",
}


def pcm_wave(samples, rate):
    import numpy as np
    audio = io.BytesIO()
    with wave.open(audio, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return audio.getvalue()


def dora_preview(sample, engines):
    if "Dora" not in engines:
        from kokoro_onnx import Kokoro
        engines["Dora"] = Kokoro(str(voice.BASE / "kokoro-v1.0.onnx"), str(voice.BASE / "voices-v1.0.bin"))
    engine = engines["Dora"]
    source = " ".join(
        engine.tokenizer.phonemize(text, lang="es-419" if language == "es" else "en-us")
        for language, text in sample.phrases
    )
    audio, rate = engine.create(source, voice="ef_dora", speed=1.0, is_phonemes=True)
    return pcm_wave(audio, rate), source


def claude_phonemes(sample, engine):
    original_voice = engine.config.espeak_voice
    groups = []
    try:
        for language, text in sample.phrases:
            engine.config.espeak_voice = "en-us" if language == "en" else original_voice
            groups.extend(phonemes for phonemes in engine.phonemize(text) if phonemes)
    finally:
        engine.config.espeak_voice = original_voice
    unknown = {phoneme for group in groups for phoneme in group} - engine.config.phoneme_id_map.keys()
    if unknown:
        raise ValueError(f"Unmapped Piper phonemes in {sample.name}: {sorted(unknown)}")
    if not groups:
        raise ValueError(f"No Piper phonemes in {sample.name}")
    return groups


def claude_preview_wave(chunks, rate):
    import numpy as np

    silence = np.zeros(round(rate * 0.18), dtype=np.float32)
    parts = []
    for audio in chunks:
        if not audio.size:
            raise ValueError("Empty Piper speech chunk")
        peak = np.max(np.abs(audio))
        if not np.isfinite(peak):
            raise ValueError("Non-finite Piper speech waveform")
        # Match Piper's per-sentence normalization. Fade briefly at each edge
        # before joining sentences or language segments with quiet PCM.
        audio = audio / peak if peak >= 1e-8 else np.zeros_like(audio)
        fade_frames = min(len(audio) // 2, round(rate * 0.005))
        if fade_frames:
            ramp = np.linspace(0.0, 1.0, fade_frames, dtype=np.float32)
            audio[:fade_frames] *= ramp
            audio[-fade_frames:] *= ramp[::-1]
        if parts:
            parts.append(silence)
        parts.append(audio)
    return pcm_wave(np.concatenate(parts), rate)


def claude_preview(sample, engines):
    from piper import PiperVoice, SynthesisConfig
    if "Claude" not in engines:
        engines["Claude"] = PiperVoice.load(str(voice.BASE / "es_MX-claude-high.onnx"))
    engine = engines["Claude"]
    groups = claude_phonemes(sample, engine)
    settings = SynthesisConfig(length_scale=1.08)
    # Piper 1.3.0's [[IPA]] input can append an empty sentence. Send each
    # original phoneme group to the model once and skip blank synthesis.
    chunks = (engine.phoneme_ids_to_audio(engine.phonemes_to_ids(group), settings) for group in groups)
    return claude_preview_wave(chunks, engine.config.sample_rate), " ".join("".join(group) for group in groups)


def render(config, sample, engines):
    if config.endswith("-regional-trial"):
        name = config.split("-",1)[0].capitalize()
        language = "mixed" if len(sample.phrases) > 1 else sample.language
        audio = voice.synthesize(sample.text,name,language,engines,regional=True)
        return audio, " ".join(voice.regional_phonemes(engines[name],name,sample.text,language))
    if config == "dora-regional-preview":
        return dora_preview(sample, engines)
    if config == "claude-phoneme-preview":
        return claude_preview(sample, engines)
    selected = "Dora" if config == "dora-original" else "Claude"
    engine = voice.selected_engine(selected, sample.language)
    if engine == "Claude":
        # This bank is an existing single-speaker Mexican Spanish model.
        audio = voice.synthesize(sample.text, engine, sample.language, engines)
        return audio, " ".join("".join(line) for line in engines[engine].phonemize(sample.text))
    audio = voice.synthesize(sample.text, engine, sample.language, engines)
    phonemizer = "es" if sample.language == "es" else "en-us"
    return audio, engines[engine].tokenizer.phonemize(sample.text, lang=phonemizer)


def inspect_wave(audio):
    with wave.open(io.BytesIO(audio), "rb") as wav:
        rate = wav.getframerate()
        seconds = wav.getnframes() / rate
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or not 0.5 < seconds < 90:
            raise ValueError("Invalid audition WAV")
    if not any(viseme for _, viseme in voice.wave_visemes(audio)):
        raise ValueError("No speech mouth cue detected")
    return rate, seconds


def peak_rss_mib():
    if sys.platform != "linux":
        return None
    import resource
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def worker(config, output, models, runs):
    voice.BASE = models
    sys.addaudithook(voice.prohibit_network)
    report = []
    for sample in AUDITIONS:
        timings = []
        engines = {}
        for attempt in range(runs + 1):
            start = perf_counter()
            start_cpu = process_time()
            with redirect_stdout(sys.stderr):
                audio, pronunciation = render(config, sample, engines)
            timings.append((perf_counter() - start, process_time() - start_cpu))
            if attempt == 0:
                rate, seconds = inspect_wave(audio)
                path = output / f"{config}-{sample.name}.wav"
                path.write_bytes(audio)
                sha = hashlib.sha256(audio).hexdigest()
        report.append({
            "configuration": config,
            "sample": sample.name,
            "language": "mixed" if len(sample.phrases) > 1 else sample.language,
            "text": sample.text,
            "espeak_phonemes": pronunciation,
            "wav": path.name,
            "sha256": sha,
            "sample_rate_hz": rate,
            "audio_seconds": round(seconds, 3),
            "cold_synthesis_ms": round(timings[0][0] * 1000, 1),
            "warm_median_synthesis_ms": round(median(t[0] for t in timings[1:]) * 1000, 1),
            "warm_median_cpu_ms": round(median(t[1] for t in timings[1:]) * 1000, 1),
            "worker_peak_rss_mib": peak_rss_mib(),
        })
    print(json.dumps(report, ensure_ascii=True))


def evaluate(output, models, runs, configurations=CONFIGS):
    from importlib.metadata import version
    output.mkdir(parents=True, exist_ok=False)
    for name in voice.ASSET_INTEGRITY:
        if not voice.asset_matches(models / name, name):
            raise ValueError(f"Missing or corrupt MIA voice asset: {name}")
    configs = {}
    for config in configurations:
        result = subprocess.run(
            [sys.executable, __file__, str(output), "--models", str(models),
             "--runs", str(runs), "--worker", config],
            capture_output=True, text=True, check=False,
        )
        if result.returncode:
            raise RuntimeError(f"{config} worker failed: {result.stderr.strip()}")
        configs[config] = json.loads(result.stdout)
    report = {
        "host": {"os": platform.system(), "architecture": platform.machine(), "python": platform.python_version(),
                 "logical_cpus_in_affinity": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None},
        "engines": {key: version(key) for key in ("kokoro-onnx", "piper-tts", "onnxruntime", "espeakng-loader")},
        "assets": voice.ASSET_INTEGRITY,
        "configurations": {config:CONFIG_DETAILS[config] for config in configurations},
        "warm_runs_per_sample": runs,
        "timing_scope": "Offline synthesis through WAV creation. Cold timing uses new engine objects within a worker. "
                        "Only the first sample per worker includes Python library import time. "
                        "Peak RSS is cumulative per worker. Timing excludes audio playback and device measurements.",
        "results": configs,
    }
    (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--models", type=Path, default=voice.BASE)
    parser.add_argument("--runs", type=int, choices=range(1, 11), default=2)
    parser.add_argument("--configuration", choices=CONFIGS, action="append",
                        help="Render only the selected configuration. Can be repeated.")
    parser.add_argument("--worker", choices=CONFIGS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.output, args.models, args.runs)
    else:
        evaluate(args.output, args.models, args.runs, args.configuration or CONFIGS)


if __name__ == "__main__":
    main()
