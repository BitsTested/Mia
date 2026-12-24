"""Linux offline desktop test with injected PCM, simulated confirmation and silent playback."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import resource
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter
from unittest.mock import patch
import wave

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TMPDIR", "/tmp")
os.environ["HF_HUB_OFFLINE"] = "1"
from mia_desktop_session import DesktopSession
from mia_rc_native import NativeModel, _Frames
from mia_stream_speech import _ABBREVIATIONS, _BOUNDARY
from mia_voice import LocalSpeech
import mia_neural_voice as voice
from qa.architecture.native_desktop import DIGEST, NATIVE, verify, sha
# Reuse the earlier six exact inputs, PCM generator, pins and word-level scoring.
from qa.cognitive.pipeline import synth, PIN, SHA, WhisperModel, local
from asr import errors, words
from qa.rc096.spoken import CASES, digest


def rss_kib(child):
    if child is None or child.poll() is not None:
        return None
    status = Path(f"/proc/{child.pid}/status").read_text().splitlines()
    return next(int(line.split()[1]) for line in status if line.startswith("VmHWM:"))


def prepare_speech(session, response, engine, row, start, answered):
    """Exercise the resident child, SHA checks, cues and actual desktop speech choice."""
    renderer = session.voice_renderer
    row.update(voice_cold=not renderer.is_verified_warm(engine))
    original = renderer.render
    ready, cues, rendered, delivered = [], [], [], []

    def collect(event):
        if "wave_visemes" in event:
            cues.append(len(event["wave_visemes"]))

    def render(text, name, locale, **options):
        result = original(text, name, locale, **options)
        rendered.append(dict(text=text, voice=name, language=locale, regional=options.get("regional", False),
                             wav_sha256=sha256(result.stdout).hexdigest(), returncode=result.returncode))
        return result

    def play(data, stop):
        # Return immediately after observing the complete clip, with no audio output.
        timestamp = perf_counter()-start
        with wave.open(io.BytesIO(data), "rb") as wav:
            delivered.append(dict(ready_s=timestamp, wav_sha256=sha256(data).hexdigest(),
                                  duration_s=wav.getnframes()/wav.getframerate()))
        return True

    session.speech_stop = Event()
    session.voice_timings["audio_pipeline"] = "sequential"
    session.viseme_sink = collect
    with patch.object(voice, "linux_player", return_value="simulated"), \
            patch.object(renderer, "render", side_effect=render), \
            patch.object(voice, "play_audio", side_effect=play), \
            patch("mia_lipsync.speak_with_visemes", return_value=False):
        result = session.say(response, on_ready=lambda: ready.append(perf_counter()-start))

    row.update(audio_pipeline=session.voice_timings["audio_pipeline"], rendered=rendered,
               delivered=delivered, mouth_cues=sum(cues), cues_per_clip=cues, notice=session.voice_notice,
               first_ready_s=ready[0] if ready else None,
               waveform_ready_s=delivered[-1]["ready_s"] if delivered else None,
               waveform_duration_s=sum(part["duration_s"] for part in delivered),
               text_to_first_ready_s=ready[0]-(answered-start) if ready else None,
               text_to_full_ready_s=delivered[-1]["ready_s"]-(answered-start) if delivered else None,
               synthesis_ms=session.voice_timings.get(engine+"_synthesis_ms"),
               cues_ms=session.voice_timings.get(engine+"_viseme_ms"),
               worker_peak_rss_kib=rss_kib(renderer.process))
    if (not result or len(ready) != 1 or not cues or not all(cues) or len(cues) != len(delivered)
            or "".join(part["text"] for part in rendered) != response["text"]
            or [part["wav_sha256"] for part in rendered] != [part["wav_sha256"] for part in delivered]
            or any(part["returncode"] or not part["regional"] or part["voice"] != engine
                   or part["language"] != response["language"] for part in rendered)):
        row["failure"] = "incomplete or unexpected voice route"


def turn(session, reference, audio, engine, row):
    if session.preferences()["voice"] != engine or not session.preferences()["regional_voice"]:
        session.choose_voice(engine, False, lambda _: None, regional=True)
    session.voice_timings.clear()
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
    # Passive transport taps. A sentence boundary here cannot authorize playback.
    connect, read = session.model._connect, _Frames.readline
    generated = ""
    row.update(capture_end_s=0.0, dispatch_s=None, first_generated_s=None,
               first_sentence_s=None, first_sentence_boundary=None)

    def dispatch(request, timeout):
        if row["dispatch_s"] is None:
            row["dispatch_s"] = perf_counter()-start
        return connect(request, timeout)

    def tap(reader, size):
        nonlocal generated
        data = read(reader, size)
        if data and row["first_sentence_s"] is None:
            now = perf_counter()-start
            frame = json.loads(data)
            piece = frame["message"]["content"]
            if piece.strip() and row["first_generated_s"] is None:
                row["first_generated_s"] = now
            generated += piece
            for boundary in _BOUNDARY.finditer(generated):
                if boundary["punct"] == ".":
                    word = re.search(r"[\w.]+$", generated[:boundary.start()])
                    if (not word or len(word[0]) == 1 or "." in word[0]
                            or word[0].casefold() in _ABBREVIATIONS):
                        continue
                row.update(first_sentence_s=now, first_sentence_boundary="punctuation+space")
                break
            if (row["first_sentence_s"] is None and frame["done"] and frame["done_reason"] == "stop"
                    and generated.rstrip().endswith((".", "!", "?"))):
                row.update(first_sentence_s=now, first_sentence_boundary="terminal punctuation at EOS")
        return data

    with patch.object(session.model, "_connect", dispatch), patch.object(_Frames, "readline", tap):
        submitted = perf_counter()
        row["confirmation_s"] = submitted-start
        response = session.confirm(reference, lambda _: None)
        answered = perf_counter()
    calls = session.model.answer_calls - attempts
    metrics = session.model.last_metrics if calls else {}
    row.update(answer=response["text"], language=response["language"], calls=calls,
               turn=session.mind.turn_outcome, failure=response["inference_failure"],
               prompt_tokens=metrics.get("prompt_eval_count"), decode_tokens=metrics.get("eval_count"),
               model_first_text_s=metrics.get("http_first_text_seconds"), complete_text_s=answered-start,
               confirmation_to_text_s=answered-submitted, pipeline=session.pipeline_timings.copy())
    # Same decision as the desktop worker after confirm() and before play_reply().
    rejected = bool(session.model.last_metrics.get("output_rejection")
                    and session.voice_timings.get("neural_answer_calls", 0))
    response["replayable"] = not (reference.strip().startswith("/") or rejected
                                  or response.get("inference_failure"))
    row.update(replayable=response["replayable"], rejected=rejected)
    if not response["speak"] or not response["replayable"]:
        row["failure"] = response["inference_failure"] or "suppressed"
        return
    prepare_speech(session, response, engine, row, start, answered)
    if row["first_ready_s"] is not None:
        row["confirmation_to_first_ready_s"] = row["first_ready_s"] - row["confirmation_s"]


def run(binary, store, whisper, voices, output, *, diagnostic_pair=False):
    sys.addaudithook(local)
    base = next(whisper.glob("models*/snapshots/" + PIN))
    if digest(base/"model.bin") != SHA or sha(binary) != DIGEST[NATIVE]:
        raise ValueError("Unexpected ASR or native server digest")
    for engine in ("Claude", "Dora"):
        for name, _ in voice.ASSETS[engine]:
            if not voice.asset_matches(voices/name, name):
                raise ValueError(f"Unverified voice asset {name}")
    model = NativeModel(binary, verify(store))
    startup = {}
    files = sorted([*ROOT.glob("mia_*.py"), ROOT/"mia_desktop.pyw"])
    application = sha256()
    for path in files:
        application.update(path.name.encode() + b"\0" + sha256(path.read_bytes()).digest())
    manifest = {f.name: digest(f) for f in [*files, Path(__file__), ROOT/"qa/rc096/spoken.py"]}
    checkpoint = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    subprocess.run(["git", "diff", "--quiet", checkpoint, "--", *(p.name for p in files)],
                   cwd=ROOT, check=True)
    limits = {key: (Path("/sys/fs/cgroup")/key).read_text().strip()
              for key in ("cpu.max", "memory.max") if (Path("/sys/fs/cgroup")/key).is_file()}
    packages = {p: version(p) for p in ("faster-whisper", "ctranslate2", "numpy", "scipy",
                                        "kokoro-onnx", "piper-tts", "onnxruntime", "espeakng-loader")}
    clips = [(ref, synth(ref, language, 145), engine) for language, ref, engine in CASES]
    historical = ROOT/"docs/roadmaps/evidence/096-rc/spoken-final.jsonl"
    previous = [json.loads(line) for line in historical.read_text(encoding="utf-8").splitlines()[1:]]
    if ([(ref, sha256(pcm.tobytes()).hexdigest(), engine) for ref, pcm, engine in clips]
            != [(row["reference"], row["pcm_sha256"], row["engine"]) for row in previous]):
        raise ValueError("Synthetic speech inputs differ from the frozen comparison")
    if diagnostic_pair:
        clips = clips[:2]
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
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), output.open("x", encoding="utf-8") as out:
            # Model files were verified above. The desktop verifies them again on first use.
            voice.BASE = Path(home)/".mia"/"neural-voice"
            voice.env_python().parent.mkdir(parents=True)
            voice.env_python().symlink_to(sys.executable)
            for name, assets in voice.ASSETS.items():
                for filename, _ in assets:
                    (voice.BASE/filename).symlink_to((voices/filename).resolve())
                (voice.BASE/(name+".ready")).touch()
            session = DesktopSession(Path(home)/"speech.sqlite3", model=model, speech=speech, review_first=True)
            try:
                session.configure("auto", True, None)
                print(json.dumps(dict(source_sha256=manifest, application_sha256=application.hexdigest(),
                                      checkpoint=checkpoint, versions=packages, asr_sha256=SHA,
                                      fixture="synthetic PCM, simulated confirmation and silent playback",
                                      prior_sha256=digest(historical), voice_threads=2, recognition_threads=1,
                                      gguf_sha256=model.gguf.name, server_sha256=DIGEST[NATIVE],
                                      python=sys.version, startup=startup, limits=limits)), file=out, flush=True)
                for i, (reference, audio, engine) in enumerate(clips, 1):
                    row = dict(id=i, reference=reference, synthetic_pcm_s=len(audio)/16000,
                               pcm_sha256=sha256(audio.tobytes()).hexdigest(), engine=engine,
                               first_audible_s=None, first_visible_s=None, playback_complete_s=None)
                    try:
                        turn(session, reference, audio, engine, row)
                    except Exception as exc:
                        row.update(failure=type(exc).__name__, error=str(exc))
                        session.discard()
                    row["server_peak_rss_kib"] = rss_kib(model.proc)
                    row["driver_maxrss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                    status = model.diagnostics()
                    row.update(server_requests=status["requests"], server_starts=status["starts"],
                               server_owned=status["owned"])
                    failed |= bool(row["failure"] or not row.get("mouth_cues")
                                   or not status["owned"] or status["starts"] != 1
                                   or row.get("calls") != 1 or status["requests"] != i)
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
