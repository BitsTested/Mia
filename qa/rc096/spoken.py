"""Offline Linux desktop speech probe. Synthetic PCM and simulated review only."""
import argparse
from hashlib import file_digest, sha256
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import wave

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TMPDIR", "/tmp")
os.environ["HF_HUB_OFFLINE"] = "1"
from mia_desktop_session import DesktopSession
from mia_rc_native import NativeModel
from mia_voice import LocalSpeech
import mia_neural_voice as voice
from qa.architecture.native_desktop import DIGEST, NATIVE, verify, sha
# Reuse the earlier PCM generator, pins and word-level scoring only.
from qa.cognitive.pipeline import synth, PIN, SHA, WhisperModel, local
from asr import errors, words


CASES = (
    ("en-us", "Hello, how are you doing?", "Dora"),
    ("en-us", "How can I keep a book dry in my bag?", "Dora"),
    ("es-419", "¿Qué hora es en mi casa?", "Dora"),
    ("en-us", "Do you know where I live?", "Dora"),
    ("en-us", "Why does a straw look bent in a glass of water?", "Dora"),
    ("es-419", "¿Por qué los objetos producen sombra?", "Claude"),
)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def turn(session, reference, audio, engine, engines, row):
    session.choose_voice(engine, False, lambda _: None, regional=True)
    session.speech.record = lambda *args, **kwargs: audio
    attempts = session.model.answer_calls
    start = perf_counter()
    try:
        review = session.listen(lambda _: None)
    except ValueError as exc:
        row.update(failure="recognition", error=str(exc), review_ready_s=perf_counter()-start)
        session.discard()
        return
    draft = perf_counter()
    row.update(original=review["original"], suggestion=review["suggestion"],
               asr_language=review["language"], recognition_retry=review["recognition_retry"],
               review_ready_s=draft-start, edited=review["suggestion"] != reference,
               word_errors=errors(words(reference), words(review["suggestion"])),
               words=len(words(reference)), confirmation="simulated reference correction")
    if (session.model.answer_calls != attempts or session.pipeline_timings["repair_attempts"]
            or session.pipeline_timings["repair_policy"] != "review_first"):
        raise AssertionError("Unexpected inference before confirmation")
    submitted = perf_counter()
    response = session.confirm(reference, lambda _: None)
    answered = perf_counter()
    calls = session.model.answer_calls - attempts
    metrics = session.model.last_metrics if calls else {}
    row.update(answer=response["text"], language=response["language"], calls=calls,
               turn=session.mind.turn_outcome, failure=response["inference_failure"],
               prompt_tokens=metrics.get("prompt_eval_count"), decode_tokens=metrics.get("eval_count"),
               model_first_text_s=metrics.get("http_first_text_seconds"), complete_text_s=answered-start,
               confirmation_to_text_s=answered-submitted, pipeline=session.pipeline_timings.copy())
    if not response["speak"]:
        row.update(failure=response["inference_failure"] or "suppressed")
        return
    if engine not in engines:
        engines.clear()
        engines[engine] = voice.load_engine(engine, threads=1)
    ready = perf_counter()
    data = voice.synthesize(response["text"], engine, response["language"], engines=engines,
                            regional=session.preferences()["regional_voice"])
    generated = perf_counter()
    cues = voice.wave_visemes(data)
    finished = perf_counter()
    with wave.open(io.BytesIO(data), "rb") as wav:
        row.update(waveform_duration_s=wav.getnframes()/wav.getframerate())
    row.update(voice_prepare_s=ready-answered, synthesis_s=generated-ready, cues_s=finished-generated,
               mouth_cues=len(cues), waveform_ready_s=finished-start, wav_sha256=sha256(data).hexdigest())


def run(binary, store, whisper, voices, output):
    sys.addaudithook(local)
    base = next(whisper.glob("models*/snapshots/" + PIN))
    if digest(base/"model.bin") != SHA or sha(binary) != DIGEST[NATIVE]:
        raise ValueError("Unexpected ASR or native server digest")
    voice.BASE = voices
    for engine in ("Claude", "Dora"):
        for name, _ in voice.ASSETS[engine]:
            if not voice.asset_matches(voices/name, name):
                raise ValueError(f"Unverified voice asset {name}")
    model = NativeModel(binary, verify(store))
    startup = {}
    manifest = {f.name: digest(f) for f in [*sorted(ROOT.glob("mia_*.py")), Path(__file__)]}
    limits = {key: (Path("/sys/fs/cgroup")/key).read_text().strip()
              for key in ("cpu.max", "memory.max") if (Path("/sys/fs/cgroup")/key).is_file()}
    packages = {p: version(p) for p in ("faster-whisper", "ctranslate2", "numpy", "scipy",
                                        "kokoro-onnx", "piper-tts", "onnxruntime", "espeakng-loader")}
    clips = [(ref, synth(ref, language, 145), engine) for language, ref, engine in CASES]
    failed = False
    try:
        started = perf_counter()
        speech = LocalSpeech()
        speech.model = WhisperModel(str(base), device="cpu", compute_type="int8", cpu_threads=1,
                                    local_files_only=True)
        startup["asr_s"] = perf_counter()-started
        if model.ensure_ready() != "ready":
            raise RuntimeError(model.diagnostics())
        startup["server_s"] = model.diagnostics()["startup_s"]
        with TemporaryDirectory() as home, output.open("x", encoding="utf-8") as out:
            session = DesktopSession(Path(home)/"speech.sqlite3", model=model, speech=speech, review_first=True)
            engines = {}
            try:
                session.configure("auto", True, None)
                print(json.dumps(dict(source_sha256=manifest, versions=packages, asr_sha256=SHA,
                                      gguf_sha256=model.gguf.name, server_sha256=DIGEST[NATIVE],
                                      python=sys.version, startup=startup, limits=limits)), file=out, flush=True)
                for i, (reference, audio, engine) in enumerate(clips, 1):
                    row = dict(id=i, reference=reference, synthetic_pcm_s=len(audio)/16000,
                               pcm_sha256=sha256(audio.tobytes()).hexdigest(), engine=engine,
                               first_audible_s=None, first_visible_s=None, playback_complete_s=None)
                    turn(session, reference, audio, engine, engines, row)
                    row["driver_maxrss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                    row["server_requests"] = model.diagnostics()["requests"]
                    failed |= bool(row["failure"] or not row.get("mouth_cues"))
                    print(json.dumps(row, ensure_ascii=False, allow_nan=False), file=out, flush=True)
                    print(i, row.get("turn"), row["failure"], row.get("waveform_ready_s"), flush=True)
            finally:
                session.close()
    finally:
        model.close()
    if failed or model.owned():
        raise RuntimeError("Incomplete speech pipeline or server shutdown")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("binary", "store", "whisper", "voices", "output"):
        parser.add_argument(key, type=Path)
    run(**vars(parser.parse_args()))
