"""Synthetic fixed-task hardware panel. No free-form chat, account or update path."""
from contextlib import closing
import io
import os
from pathlib import Path
from queue import Empty, Queue
import re
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import perf_counter as now
import tkinter as tk
from tkinter import simpledialog
import wave

from meters import Report, memory, gpu_headroom, process_sample
from mia_acceleration import memory_headroom, Z2_A, GIB
from mia_awareness import host_identity
from mia_desktop_session import DesktopSession
from mia_installation import model_path, GGUF
from mia_neural_voice import prepare_neural, play_audio
from mia_rc_host import model_for
from mia_rc_migrate import NativePaths, SERVER
from mia_sprite import WalkingSprite
from mia_voice import LocalSpeech, _microphone_16k
from vulkan import observe

STIMULI = {"english": ("en", "Hi, how are you doing?"),
           "spanish": ("es", "Hola, ¿cómo estás?")}
PROMPTS = (STIMULI["english"][1], "I, how are you doing?", "What makes a rainbow?",
           "Can you put that more simply?", STIMULI["spanish"][1],
           "¿Qué hace que flote un barco?")
SPEAKER = "Here is the sound check. The sky is blue and the clouds are white."


def cpu(report, stop, send, resume):
    # Enumerate separately before CPU launch. Never infer placement from discovery.
    devices, amd = observe()
    reading = memory()
    report.add("hardware", **reading, after_resume=resume, logical_threads=os.cpu_count(),
               ally_z2a=host_identity().get("device") == Z2_A, vulkan_devices=devices,
               integrated_amd_devices=amd, minimum_gpu_headroom=gpu_headroom(reading),
               gpu_admitted=False)
    home = Path.home()
    paths = NativePaths(home/"bin"/SERVER, model_path(home, "isolated")/"blobs"/("sha256-"+GGUF),
                        home/"unused")
    with closing(model_for(paths)) as model, TemporaryDirectory(dir=home) as profile:
        model.cancel_event = stop
        model.answer_cancelled = stop.is_set
        send("status", "Checking CPU memory and starting the model…")
        started = now()
        state = model.ensure_ready()
        # Public startup status deliberately groups several failure reasons.
        denied = model.diagnostics()["failure"] == "memory_exhausted"
        report.add("engine", seconds=now()-started, engine_ready=state == "ready",
                   memory_denied=denied, **memory())
        if denied:
            raise MemoryError
        if state != "ready" or not model.owned():
            raise RuntimeError("Startup failed")
        child = model.proc
        args = child.args
        settings = {name: int(args[args.index(flag)+1]) for name, flag in
                    (("gpu_requested", "-ngl"), ("threads", "-t"), ("context", "-c"))}
        if (settings != dict(gpu_requested=0, threads=4, context=2048) or "--offline" not in args
                or any(paths.binary.parent.glob("*vulkan*.dll"))):
            raise RuntimeError("Unexpected engine configuration")
        db = Path(profile)/"sample.sqlite3"
        with closing(DesktopSession(db, model=model, review_first=True)) as session:
            session.configure("auto", False, None)
            for index, prompt in enumerate(PROMPTS, 1):
                if stop.is_set():
                    return
                send("status", f"CPU check {index} of {len(PROMPTS)}…")
                initial_cpu = process_sample(child)["runner_cpu_s"]
                before = model.diagnostics()["requests"]
                started = now()
                answer = session.respond(prompt, lambda *_: None)
                elapsed = now()-started
                diag = model.diagnostics()
                owned = model.proc is child and model.owned()
                sample = process_sample(child) if owned else {}
                m = model.last_metrics
                count = diag["requests"] - before
                success = bool(owned and diag["starts"] == count == 1 and answer["text"]
                               and not answer["inference_failure"] and not m.get("output_rejection")
                               and m.get("eval_count", 0) > 0)
                decode_s = m.get("eval_duration", 0)/1e9
                # model_for rechecks the complete pinned CPU bundle and model before launch.
                # Verify effective module paths, CPU work and generation separately from -ngl.
                final_cpu = sample.get("runner_cpu_s")
                delta = None if None in (initial_cpu, final_cpu) else final_cpu-initial_cpu
                cpu_only = bool(success and sample.get("mapped_from_bundle")
                                and sample.get("cpu_backend_loaded") and not sample["gpu_backend_loaded"]
                                and delta is not None and delta > 0)
                report.add("turn", **settings, **memory(), **sample, index=index, seconds=elapsed,
                           cpu_only_evidence=cpu_only, turn_cpu_s=delta,
                           first_internal_s=m.get("http_first_text_seconds"),
                           decode_tokens=m.get("eval_count"), input_tokens=m.get("prompt_eval_count"),
                           cached_tokens=m.get("cache_n"), decode_s=decode_s,
                           decode_tps=m["eval_count"]/decode_s if decode_s else None, owned=owned,
                           starts=diag["starts"], requests=count, success=success)
                if not success:
                    raise RuntimeError("CPU inference did not complete")


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def audio(report, stop, send, action, synthetic):
    # Recognition, inference and synthesis never run together.
    if (memory_headroom(memory()) or 0) < 2 * GIB:
        raise MemoryError
    playback = action == "playback"
    language, phrase = ("en", SPEAKER) if playback else STIMULI[action]
    synthesis = None
    if playback or synthetic:
        start = now()
        prepared = prepare_neural(phrase, "Dora", language, regional=True, cancelled=stop.is_set)
        ready = now()
        synthesis = ready-start
        if stop.is_set():
            return
        clip = prepared["audio"]
        if playback:
            if not synthetic:
                send("ready", ready)
                played = play_audio(clip, stop)
                send("complete", None)
            else:
                played = None
            report.add(action, synthesis_s=synthesis, seconds=now()-ready if played else None,
                       synthetic=synthetic, success=played, **memory())
            return
        import numpy as np
        with wave.open(io.BytesIO(clip)) as wav:
            if wav.getsampwidth() != 2 or wav.getnchannels() != 1:
                raise ValueError("Unexpected recording format")
            pcm = np.frombuffer(wav.readframes(wav.getnframes()), "<i2").astype("float32")/32768
            recording = _microphone_16k(pcm, wav.getframerate())
    speech = LocalSpeech()
    start = now()
    speech.load(download=False)
    loaded = now()
    if stop.is_set():
        return
    if not synthetic:
        recording = speech.record(4, lambda note: send("status", note+"   "+phrase), stop)
    start_decode = now()
    if stop.is_set():
        return
    transcript = speech.transcribe(recording, language)
    report.add(action, synthetic=synthetic, exact=normalize(transcript.text) == normalize(phrase),
               selected_language_match=transcript.language == language,
               capture_s=None if synthetic else start_decode-loaded, recognition_s=now()-start_decode,
               load_s=loaded-start, synthesis_s=synthesis, **memory())
    if not synthetic and not stop.is_set():
        send("review", (phrase, transcript.text))


def run(folder, source, hosted, launch_start, panel_start, first_launch, storage):
    report = Report(source, hosted)
    out = folder/"reports"
    window = tk.Tk()
    window.title("MIA 0.9.6  •  Isolated hardware check")
    status = tk.StringVar(value="Fixed checks only. Close regular MIA first.")
    tk.Label(window, textvariable=status, wraplength=540).pack(pady=6)
    picture = tk.Label(window)
    picture.pack()
    sprite = WalkingSprite(window, picture)
    controls = tk.Frame(window)
    controls.pack(padx=8, pady=8)
    stop, messages = Event(), Queue()
    running = closing_panel = failed = False
    active = None
    began = stopped = wave_ready = None
    jobs = ("cpu", "resume", "english", "spanish", "playback")
    labels = ("Run CPU check", "Run after waking", "Mic • Hi, how are you doing?",
              "Mic • Hola, ¿cómo estás?", "Test speaker")
    route = iter(("cpu", "english", "spanish", "playback") if first_launch else ("cpu",))
    buttons = []

    def work(action):
        ok = denied = False
        def send(kind, data):
            messages.put((kind, data))
        try:
            if action in ("cpu", "resume"):
                cpu(report, stop, send, action == "resume")
            else:
                audio(report, stop, send, action, hosted)
            ok = True
        except Exception as error:
            denied = isinstance(error, MemoryError)
            if hosted:
                import traceback
                traceback.print_exc()
        finally:
            send("finish", (ok, denied))

    def begin(action):
        nonlocal running, active, began, stopped
        if running or closing_panel:
            return
        running, active, began, stopped = True, action, now(), None
        stop.clear()
        for button in buttons:
            button.configure(state="disabled")
        status.set("Preparing " + labels[jobs.index(action)] + "…")
        sprite.timing_phase = action
        sprite.frame_timings.clear()
        sprite.ui_timings.clear()
        drawing = now()
        if sprite.start("right"):
            report.add("frame", action=jobs.index(action), first_draw_s=now()-drawing)
        Thread(target=work, args=(action,)).start()

    def cancel():
        nonlocal stopped
        if running and not stop.is_set():
            stopped = now()
            stop.set()
            status.set("Stopping safely…")

    def close():
        nonlocal closing_panel
        closing_panel = True
        if running:
            cancel()
        else:
            window.destroy()

    def heard():
        nonlocal wave_ready
        if wave_ready and not stop.is_set():
            mark = now()
            report.add("heard", from_play_request_s=mark-began, from_wave_ready_s=mark-wave_ready)
            wave_ready = None
            audible.configure(state="disabled")

    def save():
        try:
            report.save(out)
            status.set("Saved a local report in the reports folder. Nothing was sent.")
        except OSError:
            status.set("Could not create the report. Check available space.")

    def finish(ok, denied):
        nonlocal running, failed, wave_ready
        end = now()
        wave_ready = None
        audible.configure(state="disabled")
        sprite.stop()
        timings = sprite.timing_summary()
        ui = timings["ui_poll_interval_ms"].get(active, {})
        report.add("result", action=jobs.index(active), success=ok and not stop.is_set(),
                   seconds=end-began, memory_denied=denied, stopped=stop.is_set(),
                   stopped_s=end-stopped if stopped else None, max_poll_ms=ui.get("max"),
                   p95_poll_ms=ui.get("p95"), approved_sprites=timings["walking_style"]=="approved")
        for frame in timings["walking_intervals"]:
            samples = frame["actual_ms"]
            report.add("frame", action=jobs.index(active), frames=samples["count"],
                       max_frame_ms=samples["max"], p95_frame_ms=samples["p95"],
                       late_frames=frame["late_by_20_ms"])
        running = False
        failed |= not ok
        for button in buttons:
            button.configure(state="normal")
        status.set("Stopped." if stop.is_set() else
                   "Memory reserve too low. No forced allocation. Export the report." if denied else
                   "Check complete." if ok else "Check incomplete. Export the report.")
        if closing_panel:
            window.destroy()
        elif hosted:
            window.after(100, advance)

    def advance():
        action = next(route, None)
        if action:
            begin(action)
        else:
            report.save(out)
            window.destroy()

    def poll():
        nonlocal wave_ready
        sprite.note_ui_poll()
        try:
            while True:
                key, value = messages.get_nowait()
                if key == "finish":
                    finish(*value)
                    if closing_panel:
                        return
                elif stop.is_set():
                    continue
                elif key == "status":
                    status.set(value)
                elif key == "ready":
                    wave_ready = value
                    audible.configure(state="normal")
                    status.set("Press Heard now when you first hear the voice.")
                elif key == "complete":
                    wave_ready = None
                    audible.configure(state="disabled")
                elif key == "review":
                    phrase, raw = value
                    # Inspect locally. No recording or transcript goes to Qwen or the report.
                    edit = simpledialog.askstring("Review only", "Expected “"+phrase+
                        "”\nEdit locally, then OK to confirm or Cancel to discard.", initialvalue=raw)
                    report.add(active, success=normalize(edit) == normalize(phrase) if edit else None)
        except Empty:
            pass
        window.after(35, poll)

    for index, (action, label) in enumerate(zip(jobs, labels)):
        button = tk.Button(controls, text=label, command=lambda job=action: begin(job))
        button.grid(row=index//2, column=index%2, sticky="ew", ipady=6)
        buttons.append(button)
    audible = tk.Button(controls, text="Heard now", command=heard, state="disabled")
    audible.grid(row=2, column=1, sticky="ew", ipady=6)
    tk.Button(controls, text="Stop", command=cancel).grid(row=3, column=0, sticky="ew", ipady=6)
    export = tk.Button(controls, text="Export report", command=save)
    export.grid(row=3, column=1, sticky="ew", ipady=6)
    buttons.append(export)
    window.protocol("WM_DELETE_WINDOW", close)
    window.bind("<Escape>", lambda _: cancel())
    def first_frame():
        report.add("panel", seconds=now()-panel_start, total_launch_s=now()-launch_start,
                   first_launch=first_launch, storage_bytes=storage, viewable=bool(window.winfo_viewable()),
                   offline_policy=True, **memory())
        poll()
        if hosted:
            window.after(100, advance)
    window.wait_visibility()
    window.after_idle(first_frame)
    window.mainloop()
    if failed and hosted:
        raise RuntimeError("One or more checks failed")
