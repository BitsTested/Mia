"""Measure visible text and audible-output readiness in the real Tk worker and window."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import tkinter as tk
from unittest.mock import patch
import wave


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--voices", type=Path, required=True)
    parser.add_argument("--port", type=int, default=11597)
    parser.add_argument("--walk-during-reply", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from evaluate_desktop import Speech, ui, wait
    from mia_character import DIRECTIONS
    from mia_acceleration import installed_digest
    from mia_desktop_session import DesktopSession
    from mia_mind import LocalModel
    from mia_runtime import _local_json
    from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
    import mia_neural_voice as voice

    assert installed_digest(_local_json("tags", args.port)) == PINNED_DIGEST
    voice.BASE = args.voices
    assert all(voice.asset_matches(args.voices / name, name) for name, _ in voice.ASSETS["Claude"])
    report = {"scope": "Tk on hosted software display, actual Ollama CPU and Claude synthesis",
              "audio_boundary": "PCM and mouth cues prepared, no audio device output in this fixture",
              "first_audible_ms": None, "rows": []}
    with TemporaryDirectory() as folder:
        session = None
        voice_engine = None

        def factory():
            nonlocal session, voice_engine
            model = LocalModel(PINNED_TAG, api_port=args.port, cpu_threads=2, gpu_layers=0,
                               ordinary_prompt=True, stream=True)
            session = DesktopSession(Path(folder) / "native-fixture.sqlite3", model=model, speech=Speech())

            def prepare_without_device(reply, on_ready=None):
                nonlocal voice_engine
                started = perf_counter()
                if voice_engine is None:
                    voice_engine = {"Claude": voice.load_engine("Claude")}
                wav = voice.synthesize(reply["text"], "Claude", "es", voice_engine, regional=True)
                visemes = voice.wave_visemes(wav)
                report["synthesis_and_visemes_ms"] = round((perf_counter() - started) * 1000, 3)
                assert wav and visemes
                if on_ready:
                    on_ready()
                if args.walk_during_reply:
                    args.output.with_suffix(".wav").write_bytes(wav)
                    # The real renderer sees the synthesized cue schedule.
                    # Simulate the audio clock because the host has no speaker.
                    session.viseme_sink({"wave_visemes": visemes})
                    with wave.open(BytesIO(wav), "rb") as pcm:
                        duration = pcm.getnframes() / pcm.getframerate()
                    report["simulated_playback_seconds"] = round(duration, 3)
                    session.speech_stop.wait(duration)
                return not session.speech_stop.is_set()

            session.say = prepare_without_device
            session.configure("es", False, None)
            return session

        worker = ui.Worker
        with patch.object(ui, "Worker", side_effect=lambda: worker(factory)):
            root = tk.Tk()
            app = ui.App(root, check_on_start=False)
            try:
                root.geometry("1280x720")
                wait(root, lambda: not app.busy)
                app.profile.set(next(name for name, key in app.profile_names.items() if key == "owner"))
                app.choose_profile()
                wait(root, lambda: app.profile_selected and not app.busy)
                for speak, question in (
                    (False, "Hola MIA, ¿cómo te va?"),
                    (True, "¿Por qué tiembla una hoja cuando sopla el viento?"),
                ):
                    app.spoken.set(speak)
                    app.save_settings()
                    wait(root, lambda: not app.busy)
                    app.entry.insert(0, question)
                    started = perf_counter()
                    app.send_button.invoke()
                    if speak and args.walk_during_reply:
                        walking = []
                        for direction in DIRECTIONS:
                            if not app.busy or app.avatar.timing_phase != "inference":
                                break
                            app.avatar.stop()
                            assert app.avatar.start(direction)
                            first = app.avatar.cycle.phase
                            frames = app.avatar.cycle.lengths[direction]
                            observed = []

                            def cycle_observed():
                                if app.avatar.cycle.active and app.avatar.cycle.direction == direction:
                                    phase = app.avatar.cycle.phase
                                    if not observed or observed[-1] != phase:
                                        observed.append(phase)
                                return len(observed) >= frames + 1 or app.avatar.timing_phase != "inference"

                            wait(root, cycle_observed, seconds=7)
                            expected = [(first+i) % frames for i in range(frames + 1)]
                            walking.append({"direction": direction, "observed": observed,
                                            "expected": expected, "every_phase_and_seam": observed == expected})
                        report["walking_during_inference"] = walking
                    mouth_poses = []

                    def reply_finished():
                        if speak and app.portrait.active:
                            pose = app.portrait.pose
                            if not mouth_poses or mouth_poses[-1] != pose:
                                mouth_poses.append(pose)
                        return not app.busy

                    wait(root, reply_finished, seconds=245)
                    assert app.last_visible_text_seconds is not None
                    report["rows"].append({
                        "prompt": question, "speech_prepared": speak,
                        "answer": app.chat.get("1.0", "end").rsplit("MIA\n", 1)[-1].strip(),
                        "full_window_turn_ms": round((perf_counter() - started) * 1000, 3),
                        "first_visible_ms": round(app.last_visible_text_seconds * 1000, 3),
                        "pipeline": dict(session.pipeline_timings), "inference": dict(session.model.last_metrics),
                    })
                    if args.walk_during_reply:
                        report["native_timing"] = app.avatar.timing_summary()
                        if speak:
                            report["observed_native_mouth_poses"] = mouth_poses
                    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
                    args.output.write_text(output, encoding="utf-8")
            finally:
                app.worker.submit("close")
                app.worker.thread.join(timeout=5)
                root.destroy()


if __name__ == "__main__":
    main()
