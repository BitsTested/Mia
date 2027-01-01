"""Matched longer voice conversations. Real desktop session, synthetic audio and silent sink."""
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace

SESSIONS = (
    (
        ("en-us", "Hi, how are you doing?", 145),
        ("en-us", "I'm packing lunch for a day at the park and I won't have a cooler. Any simple ideas?", 157),
        ("en-us", "I don't eat meat. Which of those would you choose for me?", 174),
        ("en-us", "New topic. I borrowed my neighbor's bicycle and she borrowed my folding chairs. What do I have to return?", 165),
        ("en-us", "She's already brought the chairs back. What do I still owe her?", 175),
        ("en-us", "She thinks the park may close for repairs, but no one has checked. Can you write a short message for my friends?", 155),
    ),
    (
        ("es-419", "Hola, ¿cómo estás hoy?", 146),
        ("es-419", "Mi prima cumple años el sábado. Le encanta bailar y no le gustan las fiestas grandes. ¿Qué me sugieres?", 153),
        ("es-419", "Perdón, es el domingo. ¿Puedes escribirle una invitación corta para ese día?", 165),
        ("en-us", "Could you put that invitation in English for me?", 160),
        ("en-us", "Different question. I have three jars of buttons with nine in each. If I use four buttons to fix a coat, how many are left?", 162),
        ("en-us", "Sorry, I only used two buttons. How many do I have now?", 167),
    ),
)


def emit(**fields):
    print(json.dumps(fields, ensure_ascii=False, allow_nan=False), flush=True)


def check(root, source, arm, home):
    """Revisit the four long explicit reviews and two clear controls in the actual application."""
    os.chdir(source)
    sys.path[:0] = [str(source), str(Path(__file__).resolve().parents[2])]
    from qa.experience.speech_probe import signals, review, asr, digest, offline
    import mia_voice as v
    import mia_desktop_session as desktop
    assert all(Path(m.__file__).resolve().parent == source for m in (v, desktop))
    sys.addaudithook(offline)
    base = next(root.glob("models*/snapshots/"+asr.PIN))
    assert digest(base/"model.bin") == asr.SHA
    speech = v.LocalSpeech()
    speech.model_name = str(base)
    speech.load(download=False)
    with closing(desktop.DesktopSession(home/"review.sqlite3", speech=speech, review_first=True,
                 model=SimpleNamespace(native_rc=True, answer_calls=0))) as session:
        for row,pcm in signals(root):
            if row["id"] in (1,14,15,21,30,34,37,"silence","noise"):
                mode = "auto" if row["id"] == 34 else row["locale"][:2]
                started = perf_counter()
                try:
                    result = review(session, pcm, row["ref"], mode)
                except ValueError as exc:
                    if (not str(exc).startswith("Speech was too uncertain.") or session.pending is not None
                            or session.model.answer_calls or session.pipeline_timings["repair_attempts"]):
                        raise
                    result = dict(mode=mode, listen_ms=round((perf_counter()-started)*1000,3),
                                  recognition_failed=True, pending_review=False, draft="", original="",
                                  language=None, retry=True, errors=len(asr.words(row["ref"])), failure=str(exc))
                    session.discard()
                emit(stage="review", arm=arm, source=os.environ["APP_CHECKPOINT"],
                     voice_source_sha256=digest(Path(v.__file__)), sha256=sha256(pcm.tobytes()).hexdigest(),
                     asr_sha256=asr.SHA, threads=v.recognition_cpu_threads(), **row, **result)


def run(root, source, block, arm, home):
    # Run from a clean checkout of each revision. Both use its original desktop
    # and the same hash-checked timing taps, confirmation and playback sink.
    os.chdir(source)
    sys.path.insert(0, str(source))
    from qa.rc096 import spoken_groups as lab
    from qa.foundation.models import resident
    from qa.architecture.backend_pair import GGUF
    from mia_voice import recognition_cpu_threads
    sys.addaudithook(lab.local)
    voice = lab.voice
    assert voice.BASE == home/".mia"/"neural-voice"
    voice.env_python().parent.mkdir(parents=True)
    voice.env_python().symlink_to(sys.executable)
    for engine, assets in voice.ASSETS.items():
        for name, _ in assets:
            assert voice.asset_matches(root/name, name)
            (voice.BASE/name).symlink_to(root/name)
        (voice.BASE/(engine+".ready")).touch()
    base = next(root.glob("models*/snapshots/"+lab.PIN))
    binary = root/"llama-b13171/llama-server"
    weights = root/("sha256-"+GGUF)
    assert lab.sha(binary) == lab.DIGEST[lab.NATIVE] and lab.sha(weights) == GGUF
    assert lab.digest(base/"model.bin") == lab.SHA
    application = sha256()
    for path in sorted([*source.glob("mia_*.py"), source/"mia_desktop.pyw"]):
        application.update(path.name.encode()+b"\0"+sha256(path.read_bytes()).digest())
    clips = [(ref, lab.synth(ref, locale, rate), locale, rate)
             for locale, ref, rate in SESSIONS[block]]
    threads = recognition_cpu_threads()
    start = perf_counter()
    speech = lab.LocalSpeech()
    speech.model = lab.WhisperModel(str(base), device="cpu", compute_type="int8",
                                   cpu_threads=threads, local_files_only=True)
    asr_s = perf_counter()-start
    model = lab.NativeModel(binary, weights)
    failed = False
    try:
        if model.ensure_ready() != "ready":
            raise RuntimeError(model.diagnostics())
        header = resident(model)
        session = lab.DesktopSession(home/"synthetic.sqlite3", model=model, speech=speech, review_first=True)
        try:
            mode = "en" if block == 0 else "es"
            session.configure(mode, True, None)
            emit(stage="setup", arm=arm, block=block, head=os.getenv("GITHUB_SHA"),
                 job=os.getenv("GITHUB_RUN_ID"), source=os.environ["APP_CHECKPOINT"],
                 application_sha256=application.hexdigest(), instrument_sha256=lab.sha(Path(lab.__file__)),
                 gguf_sha256=GGUF, asr_sha256=lab.SHA, server_sha256=lab.DIGEST[lab.NATIVE],
                 config=model.diagnostics(), template=header, recognition_threads=threads,
                 asr_init_s=asr_s, fixture="synthetic, confirmed reference text, no physical playback",
                 cpu=next(l for l in Path("/proc/cpuinfo").read_text().splitlines() if "model name" in l),
                 dependencies={p: version(p) for p in ("faster-whisper","ctranslate2","numpy","scipy",
                               "kokoro-onnx","piper-tts","onnxruntime","espeakng-loader")})
            for i, (reference, pcm, locale, rate) in enumerate(clips, 1):
                if block == 1 and i == 4:
                    # An intentional switch to bilingual recognition. The
                    # accent and voice preference stay the same in every arm.
                    mode = "auto"
                    session.configure(mode, True, None)
                row = dict(id=i, reference=reference, engine="Dora", recognition_mode=mode, locale=locale, rate=rate,
                           synthetic_pcm_s=len(pcm)/16000, pcm_sha256=sha256(pcm.tobytes()).hexdigest(),
                           first_visible_s=None, first_audible_s=None, playback_complete_s=None)
                try:
                    lab.turn(session, reference, pcm, row["engine"], row)
                except Exception as exc:
                    row.update(failure=type(exc).__name__, error=str(exc))
                    session.discard()
                diag = model.diagnostics()
                row.update(server_peak_rss_kib=lab.rss_kib(model.proc),
                           driver_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                           server_requests=diag["requests"], server_starts=diag["starts"],
                           server_owned=diag["owned"])
                emit(stage="turn", **row)
                failed |= bool(row["failure"] or not row.get("mouth_cues") or row.get("calls") != 1
                               or not diag["owned"] or diag["starts"] != 1 or diag["requests"] != i)
        finally:
            session.close()
    finally:
        model.close()
    if failed or model.owned():
        raise RuntimeError("Incomplete speech pipeline or server shutdown")


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    with TemporaryDirectory(dir=root) as tmp:
        os.environ["HOME"] = tmp
        source = Path(sys.argv[2]).resolve()
        if sys.argv[3] == "check":
            check(root, source, sys.argv[4], Path(tmp))
        else:
            run(root, source, int(sys.argv[3]), sys.argv[4], Path(tmp))
