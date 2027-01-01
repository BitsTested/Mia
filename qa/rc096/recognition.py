"""Offline paired recognition probe. No confirmation, answering or TTS."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TMPDIR", "/tmp")
os.environ["HF_HUB_OFFLINE"] = "1"
from mia_desktop_session import DesktopSession
from mia_voice import LocalSpeech
from qa.cognitive.pipeline import PIN, SHA, WhisperModel, local, np, synth
from asr import errors, words


class OneBeam(LocalSpeech):
    """Diagnostic arm. Intercept only beam width at the installed model boundary."""

    @staticmethod
    def _segments(backend, audio, language, *, deterministic):
        def transcribe(pcm, **kwargs):
            if kwargs["beam_size"] != 5:
                raise AssertionError("Unexpected baseline width")
            kwargs["beam_size"] = 1
            return backend.transcribe(pcm, **kwargs)
        return LocalSpeech._segments(SimpleNamespace(transcribe=transcribe), audio, language,
                                     deterministic=deterministic)


class NoInference:
    calls = 0

    def answer(self, *args, **kwargs):
        self.calls += 1
        raise AssertionError("Inference before confirmation")

    repair_transcript = answer


def cases():
    rng = np.random.default_rng(1731)
    for lang, greeting, filler, name, negative, count, noisy, mixed in (
        ("en-us", "Good evening, how is it going?", "Hi, um, how are things today?",
         "Please ask Marisol to bring the blue folder.", "Do not save my note about the lantern.",
         "Set aside thirteen jars and thirty lids.", "Which shelf holds the spare flashlight?",
         "Please read this."),
        ("es-419", "Buenas tardes, ¿cómo te va?", "Hola, eh, ¿qué tal todo?",
         "Por favor dile a Nicolás que traiga la carpeta verde.", "No guardes mi nota sobre la linterna.",
         "Separa catorce frascos y cuarenta tapas.", "¿Dónde dejaste las llaves del taller?",
         "Abre mi libreta."),
    ):
        clean = synth(greeting, lang, 155)
        yield lang, "greeting", greeting, clean
        yield lang, "clipped", greeting, clean[3200:].copy()
        for kind, text in (("hesitation", filler), ("name", name), ("negation", negative), ("quantity", count)):
            yield lang, kind, text, synth(text, lang, 155)
        pcm = synth(noisy, lang, 155)
        noise = rng.standard_normal(len(pcm))
        scale = np.sqrt(np.mean(pcm**2)/np.mean(noise**2)) * 10**(-8/20)
        yield lang, "noise", noisy, np.clip(pcm + scale*noise, -1, 1).astype("f")
        other, suffix = ("es-419", "Luego espera.") if lang == "en-us" else ("en-us", "Then wait.")
        joined = np.concatenate((synth(mixed, lang, 155), np.zeros(9600, "f"), synth(suffix, other, 155)))
        yield lang + "/" + other, "mixed", mixed + " " + suffix, joined
    yield "-", "silence", "", np.zeros(32000, "f")
    yield "-", "noise_only", "", rng.normal(0, .015, 32000).astype("f")


def review(session, reference, pcm):
    session.speech.record = lambda *args, **kwargs: pcm
    start = perf_counter()
    try:
        draft = session.listen(lambda _: None)
        elapsed = perf_counter()-start
        if session.pending is None or session.pipeline_timings["repair_policy"] != "review_first":
            raise AssertionError("Missing review gate")
        row = dict(original=draft["original"], suggestion=draft["suggestion"], language=draft["language"],
                   retry=draft["recognition_retry"], mixed=session.pending[0].mixed, unavailable=None)
    except ValueError as exc:
        elapsed = perf_counter()-start
        row = dict(unavailable=str(exc), suggestion="")
    if session.model.calls or session.pipeline_timings["repair_attempts"] or session.mind.session_turns:
        raise AssertionError("Draft entered conversation or inference")
    row.update(seconds=elapsed, errors=errors(words(reference), words(row["suggestion"])),
               timings=session.pipeline_timings.copy())
    session.discard()
    if session.pending is not None:
        raise AssertionError("Discarded recording remains active")
    return row


def run(cache, output):
    sys.addaudithook(local)
    base = next(cache.glob("models*/snapshots/" + PIN))
    if sha256((base/"model.bin").read_bytes()).hexdigest() != SHA:
        raise ValueError("Unverified ASR asset")
    bank = list(cases())
    runtime = {name: version(name) for name in ("faster-whisper", "ctranslate2", "espeakng-loader",
                                                "onnxruntime", "numpy", "scipy")}
    files = [ROOT/p for p in ("mia_desktop_session.py", "mia_voice.py", "qa/cognitive/pipeline.py", "qa/1ef7/asr.py")]
    hashes = {p.name: sha256(p.read_bytes()).hexdigest() for p in [*files, Path(__file__)]}
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    start = perf_counter()
    model = WhisperModel(str(base), device="cpu", compute_type="int8", cpu_threads=1, local_files_only=True)
    load = perf_counter()-start
    with ExitStack() as stack:
        out = stack.enter_context(output.open("x", encoding="utf-8"))
        print(json.dumps(dict(commit=commit, sources=hashes, versions=runtime, load_s=load, pin=PIN,
                              asr_sha256=SHA, python=sys.version)), file=out, flush=True)
        sessions = {}
        for width, speech in ((5, LocalSpeech()), (1, OneBeam())):
            home = stack.enter_context(TemporaryDirectory())
            speech.model = model
            session = DesktopSession(Path(home)/"qa.db", model=NoInference(), speech=speech, review_first=True)
            stack.callback(session.close)
            session.configure("auto", False, None)
            sessions[width] = session
        for i, (language, kind, reference, pcm) in enumerate(bank, 1):
            fingerprint = sha256(pcm.tobytes()).hexdigest()
            for pos, width in enumerate((5, 1) if i % 2 else (1, 5)):
                row = review(sessions[width], reference, pcm)
                if sha256(pcm.tobytes()).hexdigest() != fingerprint:
                    raise AssertionError("Waveform changed between arms")
                row.update(id=i, group=kind, source=language, width=width, position=pos,
                           pcm_sha256=fingerprint, pcm_s=len(pcm)/16000, reference=reference,
                           words=len(words(reference)))
                print(json.dumps(row, ensure_ascii=False, allow_nan=False), file=out, flush=True)
                print(i, width, kind, row["errors"], round(row["seconds"], 3), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    run(**vars(parser.parse_args()))
