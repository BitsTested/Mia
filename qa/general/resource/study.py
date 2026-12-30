"""Counterbalanced speech sessions with one real native runner in each service."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, process_time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SESSIONS = (
    (
        ("en-us", "The garden gate stays shut until the ranger approves. The café is open. Write a brief notice for visitors.", 158),
        ("en-us", "Sorry, only the park manager can approve reopening. Can you update that notice?", 162),
        ("en-us", "One more thing. I'm painting a tiny moon on a kite. Could you suggest a name for it?", 151),
        ("en-us", "Back to the gate. Who has the final say, and can we use it now?", 156),
    ),
    (
        ("es-419", "La sala de mapas sigue cerrada hasta que dé permiso la directora. La cafetería está abierta. Redacta un aviso breve.", 155),
        ("es-419", "Perdón, quien autoriza la reapertura es el bibliotecario. ¿Puedes corregir el aviso?", 157),
        ("es-419", "Otra cosa, estoy haciendo un barco de papel con estrellas. ¿Qué nombre le pondrías?", 163),
        ("en-us", "Back to the map room. Can we go in now, and who can let us in?", 159),
    ),
)


def emit(**fields):
    print(json.dumps(fields, allow_nan=False), flush=True)


def sprite():
    """Real verified art and scheduler in a separate Tk process on Xvfb."""
    import tkinter as tk
    sys.path.insert(0, os.getcwd())
    from mia_sprite import WalkingSprite

    root = tk.Tk()
    label = tk.Label(root)
    label.pack()
    walk = WalkingSprite(root, label)
    walk.resize(640)
    walk.timing_phase = "study"
    assert walk.art.walk_1ef7_clips and walk.start("right")
    start, cpu = monotonic(), process_time()
    gaps = []

    def pulse(previous):
        now = monotonic()
        gaps.append((now - previous) * 1000)
        walk.note_ui_poll()
        root.after(25, pulse, now)

    root.after(25, pulse, start)
    root.tk.createfilehandler(sys.stdin, tk.READABLE, lambda *_: root.quit())
    print("walking", flush=True)
    root.mainloop()
    assert walk.activity_ticks > 0 and gaps and walk.cycle.active
    emit(frames=walk.activity_ticks, elapsed_s=monotonic() - start, cpu_s=process_time() - cpu,
         timer_gap_max_ms=max(gaps), trailing=walk.timing_summary())
    walk.stop()
    root.destroy()


@contextmanager
def activity(arm):
    if arm == "quiet":
        yield
        return
    assert arm == "walk"
    proc = subprocess.Popen(["/usr/bin/python3", "-IB", __file__, "sprite"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        if not select.select([proc.stdout], [], [], 25)[0] or proc.stdout.readline().strip() != "walking":
            raise RuntimeError("Tk activity unavailable")
        yield
        out, _ = proc.communicate("end\n", timeout=10)
        if proc.returncode:
            raise RuntimeError("Lost Tk activity")
        emit(stage="animation", **json.loads(out))
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)


def exercise(root, source, block, arm, home, meter):
    sys.path[:0] = [str(source), str(source / "qa/1ef7")]
    from qa.rc096 import spoken_groups as lab
    from qa.experience import speech_pipeline as pipeline
    from qa.architecture.backend_pair import GGUF
    from mia_desktop_session import DesktopSession

    assert Path(sys.modules[DesktopSession.__module__].__file__).parent == source
    admissions = []

    class BoundedModel(lab.NativeModel):
        def _memory_ok(self, resident):
            # Keep both native reads unaltered. Require a further GiB for
            # synthesis and the same room inside every bounded ancestor.
            allowed = super()._memory_ok(resident)
            sample = meter.gate(1.8 if resident else 4.6)
            admissions.append(dict(**sample, resident=resident, accepted=allowed,
                                   app_bytes=self._stats["headroom_bytes"]))
            return allowed

    turn = lab.turn

    def observe(session, reference, pcm, engine, row):
        phases = row["phases"] = {}

        def measure(method, stage):
            def call(*args, **kwargs):
                if stage == "inference":
                    assert session.pending is not None and args[0] == reference
                    row["submitted"] = args[0]
                phase = phases[stage] = {"start": meter.gate(1.8)}
                try:
                    return method(*args, **kwargs)
                finally:
                    phase["end"] = meter.read()
            return call

        with patch.object(session, "listen", measure(session.listen, "asr")), \
                patch.object(session, "confirm", measure(session.confirm, "inference")), \
                patch.object(lab, "prepare_speech", measure(lab.prepare_speech, "speech")):
            turn(session, reference, pcm, engine, row)
        row["done_reason"] = session.model.last_metrics.get("done_reason")
        row["app_headroom_bytes"] = session.model.diagnostics()["headroom_bytes"]

    # Give each group its own charged GGUF pages, even on a warm host.
    # The ordinary pipeline hashes the copy and all pinned assets before use.
    model_copy = root / ("sha256-" + GGUF)
    meter.gate(7.0)
    if shutil.disk_usage(root).free < (root / "q3.gguf").stat().st_size + (1 << 30):
        raise OSError("Insufficient scratch storage for private weights")
    with model_copy.open("xb") as dest, (root / "q3.gguf").open("rb") as original:
        shutil.copyfileobj(original, dest, length=1024 ** 2)
    try:
        meter.gate(4.6)
        with activity(arm), patch.object(pipeline, "SESSIONS", SESSIONS), \
                patch.object(lab, "NativeModel", BoundedModel), patch.object(lab, "turn", observe):
            meter.gate(4.6)
            pipeline.run(root, source, block, arm, home)
    finally:
        model_copy.unlink()
        emit(stage="admission", checks=admissions)


def run(root, block, arm):
    sys.path.insert(0, str(HERE))
    from meter import Meter

    source = Path.cwd()
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == os.environ["APP_CHECKPOINT"]
    assert os.environ["GITHUB_ACTIONS"] == "true"
    meter = Meter()
    emit(stage="limits", **meter.limits, start=meter.gate(7.0),
         instrument=sha256(Path(__file__).read_bytes()).hexdigest())
    meter.poller.start()
    try:
        if arm == "preflight":
            from time import sleep
            with activity("walk"):
                sleep(1)
            return
        with TemporaryDirectory(dir=root) as tmp:
            os.environ["HOME"] = tmp
            exercise(root, source, block, arm, Path(tmp), meter)
    finally:
        emit(stage="meter", **meter.finish())


if __name__ == "__main__":
    if sys.argv[1:] == ["sprite"]:
        sprite()
    elif sys.argv[2:] == ["preflight"]:
        run(Path(sys.argv[1]).resolve(), None, "preflight")
    else:
        run(Path(sys.argv[1]).resolve(), int(sys.argv[2]), sys.argv[3])
