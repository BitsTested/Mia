"""Matched offline speech timings for accepted-text fixtures. No audio device or model inference."""
import argparse
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
from pathlib import Path
import os
import resource
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter, process_time
from types import SimpleNamespace
from unittest.mock import patch
import wave

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mia_desktop_session import DesktopSession
import mia_neural_voice as voice

CASES = (
    ("Dora", "en", "The tree blocks the sunlight and casts a shadow on the ground beside the little path. "
                   "The shadow moves as the sun crosses the sky."),
    ("Dora", "es", "El árbol bloquea la luz del sol y proyecta su sombra sobre el camino que lleva al río. "
                   "La sombra cambia de lugar durante el día."),
    ("Dora", "en", "A straw looks bent in a glass of water because light changes speed as it enters the water. "
                   "This change also affects the direction of the light."),
    ("Claude", "es", "La sombra cambia de lugar durante el día."),
)


def measure(session, name, language, text):
    if session.preferences()["voice"] != name:
        session.choose_voice(name, False, lambda _: None, regional=True)
    session.audio_cache.clear()
    session.voice_timings.clear()
    clips, cues = [], []
    def collect(event):
        if "wave_visemes" in event:
            cues.append(event["wave_visemes"])
    session.viseme_sink = collect

    renderer = session.voice_renderer
    cold = not renderer.is_verified_warm(name)

    def child_usage():
        proc = Path("/proc")/str(renderer.process.pid)
        ticks = (proc/"stat").read_text().split()
        rss = next(row for row in (proc/"status").read_text().splitlines() if row.startswith("VmHWM:"))
        return (int(ticks[13])+int(ticks[14]))/os.sysconf("SC_CLK_TCK"), int(rss.split()[1])

    before = 0. if cold else child_usage()[0]
    original = renderer.render

    def render(part, engine, locale, **options):
        if engine != name or locale != language or options.get("regional") is not True:
            raise AssertionError("Unexpected voice route")
        result = original(part, engine, locale, **options)
        with wave.open(BytesIO(result.stdout), "rb") as wav:
            clips.append(dict(text=part, duration_s=wav.getnframes()/wav.getframerate(),
                              wav_sha256=sha256(result.stdout).hexdigest()))
        return result

    ready, played = [], []
    def play(data, stop):
        played.append(sha256(data).hexdigest())
        return True

    reply = dict(text=text, speak=True, model_status="responded", language=language,
                 replayable=True, inference_failure=None)
    with patch.object(voice, "linux_player", return_value="simulated"), \
            patch.object(session.voice_renderer, "render", side_effect=render), \
            patch.object(voice, "play_audio", side_effect=play):
        start, cpu = perf_counter(), process_time()
        result = session.say(reply, on_ready=lambda: ready.append(perf_counter()-start))
        elapsed, used = perf_counter()-start, process_time()-cpu
    used_child, rss = child_usage()
    if (not result or not ready or not all(cues) or len(cues) != len(clips)
            or played != [c["wav_sha256"] for c in clips]
            or "".join(c["text"] for c in clips) != text):
        raise AssertionError("Incomplete speech")
    return dict(voice=name, language=language, cold=cold, first_ready_s=ready[0],
                all_ready_s=elapsed, worker_cpu_s=used_child-before, worker_peak_rss_kib=rss,
                parent_cpu_s=used, parent_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                cues=[len(group) for group in cues], clips=clips, first_audible_s=None)


def run(voices):
    sys.addaudithook(voice.prohibit_network)
    for name in voice.ASSETS:
        if not all(voice.asset_matches(voices/file, file) for file, _ in voice.ASSETS[name]):
            raise ValueError("Voice assets failed validation")
    paths = (Path(__file__), ROOT/"mia_desktop_session.py", ROOT/"mia_neural_voice.py")
    print(json.dumps(dict(sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in paths},
                          python=sys.version, packages={p: version(p) for p in
                          ("kokoro-onnx", "piper-tts", "onnxruntime", "numpy")}, threads=2,
                          limits={f: (Path("/sys/fs/cgroup")/f).read_text().strip()
                                  for f in ("cpu.max", "memory.max")})), flush=True)
    with TemporaryDirectory() as temp, patch.dict(os.environ, HOME=temp):
        # Simulate an installed voice environment only inside a disposable home.
        voice.BASE = Path(temp)/".mia"/"neural-voice"
        voice.env_python().parent.mkdir(parents=True)
        voice.env_python().symlink_to(sys.executable)
        for name, files in voice.ASSETS.items():
            for file, _ in files:
                (voice.BASE/file).symlink_to((voices/file).resolve())
            (voice.BASE/(name+".ready")).touch()
        session = DesktopSession(Path(temp)/"test.db", model=SimpleNamespace(native_rc=True), review_first=True)
        session.speech_stop = Event()
        try:
            for case in CASES:
                print(json.dumps(measure(session, *case), ensure_ascii=False), flush=True)
        finally:
            session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("voices", type=Path)
    run(**vars(parser.parse_args()))
