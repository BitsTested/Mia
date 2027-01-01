"""Exercise the actual native window's walking timer and compare its two verified atlases."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import tkinter as tk
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evaluate_desktop import Model, Speech, capture, ui, wait
from mia_character import DIRECTIONS
from mia_desktop_session import DesktopSession


def run(output, images):
    os.environ["MIA_TEST_SCREENSHOTS"] = str(images)
    probes = []
    with TemporaryDirectory() as directory:
        def worker_factory():
            return DesktopSession(Path(directory) / "motion-fixture.sqlite3", Model(), Speech())

        actual_worker = ui.Worker
        with patch.object(ui, "Worker", side_effect=lambda: actual_worker(worker_factory)):
            root = tk.Tk()
            app = ui.App(root, check_on_start=False)
            try:
                root.geometry("1280x720")
                wait(root, lambda: not app.busy)
                app.show_chat()
                root.update()
                idle_until = monotonic() + 2
                while monotonic() < idle_until:
                    root.update()
                    sleep(.005)
                for approved in (True, False):
                    assert app.avatar.set_reconstructed_walk(approved)
                    style = "approved" if approved else "legacy"
                    for phase in ("idle", "transcription", "inference", "speech"):
                        # Keep the samples from this visual workload distinct
                        # from an actual microphone or audible device stream.
                        app.avatar.timing_phase = phase
                        for direction in DIRECTIONS:
                            assert app.avatar.start(direction)
                            first = app.avatar.cycle.phase
                            count = app.avatar.cycle.lengths[direction]
                            seen = []

                            def played():
                                state = app.avatar.cycle.current()
                                assert state[0] == direction
                                if not seen or seen[-1] != state[1]:
                                    seen.append(state[1])
                                return len(seen) == count * 2 + 1

                            wait(root, played, seconds=7)
                            assert seen == [(first + index) % count for index in range(count * 2 + 1)]
                            app.avatar.stop()
                            assert not app.avatar.cycle.active and app.avatar.timer is None
                            probes.append({"style": style, "phase": phase, "direction": direction,
                                           "logical_frames_per_cycle": count, "cycles_observed": 2,
                                           "every_phase_and_seam_observed": True})
                            if approved and phase == "idle":
                                app.avatar.start(direction)
                                capture(root, "approved-" + direction)
                                app.avatar.stop()
                report = app.avatar.timing_summary()
                assert len(report["walking_intervals"]) == len(probes)
                output.write_text(json.dumps({
                    "scope": "Real Tk window and timers on hosted software display, synthetic process phase markers",
                    "hardware": "No Ally, physical microphone, GPU, or audible playback",
                    "probes": probes, "timing": report,
                }, indent=2) + "\n", encoding="utf-8")
            finally:
                app.worker.submit("close")
                app.worker.thread.join(10)
                root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("images", type=Path)
    args = parser.parse_args()
    run(args.output, args.images)
