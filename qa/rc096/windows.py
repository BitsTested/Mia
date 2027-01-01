"""GitHub-hosted Windows only. No shortcuts, microphone, playback or live installation."""
from contextlib import closing
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep

ROOT = Path(__file__).resolve().parents[2]
DEVELOPMENT = "refs/heads/mia/097-development"
RECOVERY = "refs/heads/mia/098-development"
PRACTICAL = os.getenv("GITHUB_REF") in (DEVELOPMENT,RECOVERY)
QUALIFICATION = (DEVELOPMENT, RECOVERY, "refs/heads/mia/096-final-qualification", "refs/heads/mia/096-conversation-final-recovery", "refs/heads/mia/096-experience-recovery", "refs/heads/mia/096-overnight-recovery", "refs/heads/mia/096-cognitive-generalization", "refs/heads/mia/096-owner-recovery")
SOAK_REFS = ("refs/heads/mia/096-foundation-rebuild", *QUALIFICATION)
LAB = os.getenv("GITHUB_REF") in QUALIFICATION and os.getenv("MIA_096_WINDOW_LAB") == "1"


def report(phase, **values):
    folder = Path(os.environ["RUNNER_TEMP"]) / "rc-windows"
    folder.mkdir(exist_ok=True)
    path = folder / (phase + ".json")
    record = dict(checkpoint=os.environ["GITHUB_SHA"], phase=phase, **values)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def progress(label, *counts):
    if not counts or counts[0] == counts[1]:
        print(label, flush=True)


def prepare(work):
    """Use canonical Git bytes. All new Git objects and indexes stay in scratch."""
    sys.path.insert(0, str(ROOT))
    from tools.build_application_archive import build
    from mia_maintenance import safe_extract, verify_git_tree
    from mia_dependency_download import verify_download
    import mia_update as update
    from mia_installation import prepare as provision, installation_status
    from mia_start import environment_python, installation_voice_dir

    objects = work / "objects"
    objects.mkdir()
    os.environ.update(GIT_OBJECT_DIRECTORY=str(objects), GIT_OPTIONAL_LOCKS="0",
                      GIT_ALTERNATE_OBJECT_DIRECTORIES=str(ROOT / ".git" / "objects"))
    source = os.environ["GITHUB_SHA"]
    # A probe-only fix must retest the original archive. Projection IDs
    # include their source parent even when every application byte matches.
    history = subprocess.check_output(
        ["git", "rev-list", "--first-parent", "--max-count=4", source], cwd=ROOT, text=True)
    for prior in history.splitlines()[1:]:
        changed = subprocess.check_output(
            ["git", "diff", "--name-only", "--no-renames", prior, source], cwd=ROOT, text=True)
        if not all(path.startswith(("qa/", ".github/", "docs/roadmaps/"))
                   for path in changed.splitlines()):
            break
        source = prior
    if os.getenv("GITHUB_REF")==RECOVERY:
        pin = (ROOT/"qa/recovery098/freeze.txt").read_text().strip()
        assert source == pin, (source,pin)
    package = build(source, work / "package")
    for key in ("GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        del os.environ[key]
    revision = package["projection_commit"]
    archive = work / "package" / "application.zip"
    verify_download(archive, package["archive_bytes"], package["archive_sha256"], Event())
    stage = work / "stage"
    stage.mkdir()
    modes = safe_extract(archive, stage, revision)
    verify_git_tree(stage, modes, package["projection_tree"])
    manifest = update.source_manifest(stage, revision)
    assert set(modes) == set(manifest["files"])
    assert {"mia_rc_migrate.py", "mia_rc_native.py", "mia_rc_host.py"} <= set(modes)
    provision(stage, revision, progress, Event())
    update.write_json(stage / update.MANIFEST, manifest, stage)
    (stage / update.COMMIT_MARKER).write_text(revision + "\n", encoding="ascii")
    app = work / "app"
    stage.rename(app)
    checkpoint, receipt = installation_status(app)
    assert checkpoint == revision and receipt and receipt["model_mode"] == "isolated"
    python = environment_python(installation_voice_dir(Path.home(), receipt["speech"]))
    assert python.is_file()
    report("prepared", application_source=source, commit=revision, tree=package["projection_tree"],
           archive_sha256=package["archive_sha256"], files=len(modes), receipt=receipt)
    return python


def migrate(app):
    from mia_desktop_session import DesktopSession
    from mia_update_window import prepare_review_engine
    from mia_rc_migrate import active, ARCHIVE_SHA256, BUNDLE_SHA256
    assert active(app) is None
    with closing(DesktopSession()) as session:
        session.configure("en", False, None)
        session.respond("/remember The sample binder is turquoise.", progress)
        assert "turquoise" in session.respond("/memory", progress)["text"]
    started = monotonic()
    os.environ.update(MIA_CONTROLLED_WORK=str(app.parent), MIA_096_RC_STAGE="1")
    prepare_review_engine(app, Path(sys.executable).with_name("pythonw.exe"))
    assert "MIA_096_RC_STAGE" not in os.environ
    paths = active(app)
    assert paths is not None
    with closing(sqlite3.connect((paths.backup / "mind.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM memories WHERE text LIKE '%turquoise%'").fetchone() == (1,)
    report("activated", seconds=monotonic() - started, archive_sha256=ARCHIVE_SHA256,
           runtime_inventory_sha256=BUNDLE_SHA256, verified_backup=True, speech_loaded=True)


def until(worker, event, timeout=120, *, allow_preview=False):
    deadline = monotonic() + timeout
    seen = {}
    while True:
        key, value = worker.events.get(timeout=max(.01, deadline - monotonic()))
        if key=="reply_partial" and allow_preview:
            continue
        if key in ("error", "fatal", "closed", "speech_failed", "playback_ready", "reply_partial"):
            raise RuntimeError(f"Unexpected worker event {key}: {value}")
        if key == "reply" and "reply" in seen:
            raise AssertionError("Duplicate worker reply")
        seen[key] = value
        if key == event:
            return seen
        if monotonic() > deadline:
            raise TimeoutError(event)


def interrupt(worker, model):
    before = model.diagnostics()["requests"]
    worker.submit("respond", "Write a detailed story about a lighthouse keeper and a rainy morning.")
    until(worker, "inference_started")
    # RC previews are intentionally withheld. Wait for actual transport text.
    deadline = monotonic() + 65
    while model.dispatch.get("transport_stage") != "streaming":
        if monotonic() > deadline or model.last_transport_failure:
            raise TimeoutError("No stream content to interrupt")
        sleep(.01)
    started = monotonic()
    worker.cancel_response()
    assert "reply" not in until(worker, "idle", 15)
    assert model.last_transport_failure == "cancelled" and model.owned()
    assert model.diagnostics()["requests"] == before + 1
    return monotonic() - started


def sustain(worker, model):
    """Disposable hosted worker. Preserve all results before testing the stability gates."""
    import ctypes
    from ctypes import wintypes
    class Memory(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                    ("peak", ctypes.c_size_t), ("working", ctypes.c_size_t),
                    ("other", ctypes.c_size_t * 6)]
    read = ctypes.WinDLL("psapi").GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD]
    read.restype = wintypes.BOOL
    prompts = json.loads((ROOT/"qa/foundation/soak.json").read_text(encoding="utf8"))
    assert len(set(prompts)) == len(prompts) == 30
    rows = []
    for prompt in prompts:
        requests = model.diagnostics()["requests"]
        start = monotonic()
        worker.submit("respond", prompt)
        result = until(worker, "idle")["reply"]
        elapsed = monotonic()-start
        state = model.diagnostics()
        child = model.proc
        mem = Memory()
        mem.size = ctypes.sizeof(mem)
        sample = child and child.poll() is None and read(int(child._handle), ctypes.byref(mem), mem.size)
        count = state["requests"] - requests
        metrics = model.last_metrics if count else {}
        rows.append(dict(prompt=prompt, answer=result["text"], failure=result["inference_failure"],
                         seconds=elapsed, starts=state["starts"], requests=count,
                         rss_bytes=mem.working if sample else None, peak_bytes=mem.peak if sample else None,
                         metrics={k:metrics.get(k) for k in ("eval_count","prompt_eval_count","cache_n",
                             "http_first_text_seconds","output_rejection","done_reason")}))
        report("soak", turns=rows)
    return all(r["starts"]==1 and r["requests"]==1 and r["rss_bytes"] and r["seconds"]<60
               and not r["failure"] and not r["metrics"]["output_rejection"] and r["metrics"]["eval_count"]
               for r in rows)


def practical(worker, model, phase):
    """Only fixed synthetic data. Keep local lookups separate from timed neural turns."""
    checks = [
        ("¿Cómo me llamo?", "es", "Vera León"),
        ("What is my favorite color?", "en", "blue"),
        ("What is my name?", "en", "Vera León"),
        ("¿Cuál es mi color favorito?", "es", "azul"),
    ]
    if phase == "restart":
        checks.extend([
            ("Who are you?", "en", "MIA"),
            ("How old is your character?", "en", "35"),
            ("Where was Project MIA created?", "en", "Jeanes"),
            ("Who created you?", "en", "Heinberg"),
            ("What do you remember about me?", "en", "Vera León"),
            ("What did we discuss previously?", "en", None),
            ("What day is it today?", "en", None),
            ("What time is it?", "en", None),
            ("What is the next holiday?", "en", None),
            ("What city did I configure?", "en", "Maracaibo"),
            ("¿Cómo te llamas?", "es", "MIA"),
            ("¿De dónde eres?", "es", "venez"),
            ("¿Qué recuerdas de mí?", "es", "Vera León"),
            ("¿Qué fecha es hoy?", "es", None),
        ])
    rows = []
    for prompt, language, expected in checks:
        before = model.diagnostics()["requests"]
        start = monotonic()
        worker.submit("respond", prompt)
        result = until(worker, "idle")["reply"]
        seconds = monotonic() - start
        count = model.diagnostics()["requests"] - before
        answer = result["text"]
        ok = bool(answer and result["language"] == language and not result["inference_failure"]
                  and count in (0, 1) and (not expected or expected.casefold() in answer.casefold()))
        rows.append(dict(prompt=prompt, answer=answer, language=result["language"],
                         failure=result["inference_failure"], seconds=seconds, requests=count,
                         first_text_s=model.last_metrics.get("http_first_text_seconds") if count else None,
                         expected_fragment=expected, expected_language=language, passed=ok))
        report("practical-" + phase, turns=rows)
    return all(row["passed"] for row in rows)


def exercise(app, phase):
    from mia_rc_host import select, snapshot
    from mia_rc_migrate import active
    loader = SourceFileLoader("installed_desktop", str(app / "mia_desktop.pyw"))
    desktop = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(desktop)
    paths = active(app)
    assert paths is not None
    model = select(app, None)
    assert model and model.native_rc is True
    started = monotonic()
    worker = desktop.Worker(runtime=model)
    evidence = dict(turns=[])

    def ask(prompt, *, neural=False):
        count = model.diagnostics()["requests"]
        started = monotonic()
        worker.submit("respond", prompt)
        result = until(worker, "idle")["reply"]
        assert result["text"] and not result["speak"] and not result["inference_failure"]
        assert model.diagnostics()["requests"] == count + int(neural)
        if neural:
            metrics = model.last_metrics
            evidence["last_check"] = dict(prompt=prompt, answer=result["text"], status=result["model_status"],
                rejection=metrics.get("output_rejection"), decoded=metrics.get("eval_count"), owned=model.owned())
            assert (result["model_status"] == "responded" and model.owned()
                    and metrics["eval_count"] > 0 and not metrics["output_rejection"])
            evidence["turns"].append(dict(prompt=prompt, answer=result["text"],
                seconds=monotonic()-started, first_text_s=metrics["http_first_text_seconds"],
                tokens=metrics["eval_count"], runtime=snapshot(model)))
        return result["text"]

    try:
        startup = until(worker, "ready")
        evidence["worker_ready_s"] = monotonic() - started
        assert startup["runtime"] == "ready" and not startup["ready"]["preferences"]["spoken"]
        if PRACTICAL:
            assert startup["ready"]["preferences"]["language"] == ("en" if phase == "worker" else "auto")
        worker.submit("configure", "auto" if PRACTICAL else "en", False, None)
        until(worker, "idle")
        assert "turquoise" in ask("/memory")
        if phase == "worker":
            ask("/remember The sample notebook is maroon.")
            if PRACTICAL:
                ask("Remember that my name is Vera León.")
                ask("Recuerda que mi color favorito es azul.")
                ask("/location Maracaibo")
            worker.submit("create_profile", "Fixture")
            settings = until(worker, "profile")["profile"]["preferences"]
            assert not settings["spoken"]
            if PRACTICAL:
                assert settings["language"] == "auto"
            other = ask("/memory")
            assert "turquoise" not in other and "maroon" not in other
            if PRACTICAL:
                assert "Vera León" not in other and "azul" not in other
            worker.submit("switch_profile", "owner")
            until(worker, "profile")
            assert "maroon" in ask("/memory")
            ask("What causes leaves to change color in autumn?", neural=True)
            evidence["cancel_seconds"] = interrupt(worker, model)
            ask("What makes the sky look blue?", neural=True)
            assert model.diagnostics()["starts"] == 1 and model.owned()
            owned = model.proc
            owned.kill()
            owned.wait(timeout=10)
            assert not model.owned()
            ask("How do bees help a garden?", neural=True)
            assert model.proc is not owned and model.diagnostics()["starts"] == 2
            evidence.update(profile_isolation=True, recovered_owned_process=True)
        else:
            assert "maroon" in ask("/memory")
            ask("What can I see through a telescope at night?", neural=True)
            evidence.update(persisted_after_restart=True, offline_python_guard=True, offline_asr_load=True)
            if os.getenv("GITHUB_REF") in SOAK_REFS:
                evidence["soak_passed"] = sustain(worker, model)
        if PRACTICAL:
            evidence["practical_passed"] = practical(worker, model, phase)
    finally:
        child = model.proc
        worker.submit("close")
        worker.thread.join(20)
        evidence["shutdown"] = not worker.thread.is_alive() and (child is None or child.poll() is not None)
        report(phase, **evidence)
        assert evidence["shutdown"]


def window(app):
    """Drive the installed Tk controls and record display timing on the hosted desktop."""
    import ctypes
    import tkinter as tk
    import mia_animation_084
    import mia_walk_1ef7
    from mia_rc_host import select, snapshot
    loader = SourceFileLoader("window_desktop", str(app / "mia_desktop.pyw"))
    desktop = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(desktop)
    model = select(app, None)
    assert model and model.native_rc
    root = tk.Tk()
    errors = []
    def failed(kind, error, trace):
        errors.append(error.with_traceback(trace))
        root.quit()
    root.report_callback_exception = failed
    ui = desktop.App(root, check_on_start=False, runtime=model)
    prompt = "Why do stars twinkle at night?"
    evidence = dict(prompt=prompt, timer_interval_ms=20, streaming_ticks=0)
    ticks, frames = [], set()
    child = None
    handle = None
    step = "choose"
    deadline = monotonic() + 200

    def tick():
        nonlocal step, child, handle
        now = monotonic()
        if now >= deadline:
            raise TimeoutError("Tk phase timed out at " + step)
        if step == "choose" and not ui.busy:
            handle = ctypes.c_void_p(root.winfo_id())
            assert root.winfo_viewable() and ctypes.windll.user32.IsWindow(handle)
            assert ctypes.windll.user32.IsWindowVisible(handle)
            assert ui.runtime_state == "ready" and model.owned()
            child = model.proc
            assert not ui.profile_selected and ui.profile_names["Owner"] == "owner"
            ui.profile_box.set("Owner")
            ui.profile_box.event_generate("<<ComboboxSelected>>")
            step = "send"
        elif step == "send" and ui.profile_selected and not ui.busy:
            assert ui.active_id == "owner" and not ui.spoken.get()
            if PRACTICAL:
                assert ui.language.get() == "auto"
                evidence["microphone_setting"] = ui.language.get()
            art = ui.avatar.art
            assert ui.avatar.available and ui.avatar.wardrobe.outfit == "gym"
            assert art.reconciled_084_data == mia_animation_084.ASSET.read_bytes()
            assert art.walk_1ef7_data == mia_walk_1ef7.ASSET.read_bytes()
            assert ui.entry.winfo_viewable() and ui.send_button.winfo_viewable()
            ui.entry.insert(0, prompt)
            ticks.append(monotonic())
            ui.send_button.invoke()
            assert ui.busy and ui.current_job == "respond"
            step = "reply"
        elif step == "reply":
            ticks.append(now)
            if ui.busy:
                if model.dispatch.get("transport_stage") == "streaming" and not model.last_metrics:
                    evidence["streaming_ticks"] += 1
                if ui.avatar.cycle.active:
                    frames.add(ui.avatar.cycle.current())
            else:
                root.update_idletasks()
                assert model.owned() and model.proc is child and model.diagnostics()["requests"] == 1
                assert not model.last_transport_failure and not model.last_metrics["output_rejection"]
                assert model.last_metrics["eval_count"] > 0 and ui.replay_reply
                answer = ui.replay_reply["text"]
                assert answer and ui.chat.winfo_viewable() and ui.portrait_label.winfo_viewable()
                assert ui.portrait.image and ui.portrait.image.height() > 0
                assert prompt in ui.chat.get("1.0", "end")
                start, end = ui.chat.tag_ranges("assistant")
                assert ui.chat.get(start, end).rstrip("\n") == answer
                assert ui.chat.bbox(f"{end} - 2 chars") is not None
                gaps = sorted((b-a)*1000 for a, b in zip(ticks, ticks[1:]))
                assert evidence["streaming_ticks"] > 0 and ui.last_visible_text_seconds is not None
                evidence.update(hwnd_visible=True, owner_selected=True, approved_sprites=True,
                    answer=answer, first_visible_s=ui.last_visible_text_seconds,
                    reply_s=now-ticks[0], timer_ticks=len(gaps), max_gap_ms=max(gaps),
                    median_gap_ms=gaps[len(gaps)//2], distinct_motion_frames=len(frames),
                    runtime=snapshot(model))
                step = "closing"
                ui.close()
        root.after(20, tick)

    try:
        root.after(20, tick)
        root.mainloop()
        if errors:
            raise errors[0]
        assert step == "closing" and ui.closing
        ui.worker.thread.join(10)
        assert not ui.worker.thread.is_alive() and child.poll() is not None
        assert not ctypes.windll.user32.IsWindow(handle)
        evidence["graceful_exit"] = True
    finally:
        if ui.worker.thread.is_alive():
            ui.worker.submit("close")
            ui.worker.thread.join(20)
        report("window", step=step, **evidence)


def restore(app):
    from mia_desktop_session import DesktopSession
    from mia_installation import installation_status, model_path, check_runtime
    from mia_rc_migrate import active, rollback
    from tools.install_managed_ollama import verify_candidate
    paths = active(app)
    assert paths and rollback(app) and active(app) is None
    assert paths.binary.is_file() and paths.model.is_file() and paths.backup.is_dir()
    _, receipt = installation_status(app)
    check_runtime(verify_candidate(Path.home()), model_path(Path.home(), receipt["model_mode"]), Event())
    with closing(DesktopSession()) as session:
        memory = session.respond("/memory", progress)["text"]
        assert "maroon" in memory and "turquoise" in memory and not session.preferences()["spoken"]
        if PRACTICAL:
            assert "Vera León" in memory and "azul" in memory and session.preferences()["language"] == "auto"
    from mia_installation import PORT
    from mia_runtime import LocalRuntime
    from mia_rc_host import select
    managed = LocalRuntime(port=PORT, managed_cache=model_path(Path.home(),receipt["model_mode"]))
    assert select(app,managed) is managed
    loader = SourceFileLoader("restored_desktop", str(app / "mia_desktop.pyw"))
    desktop = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(desktop)
    worker = desktop.Worker(runtime=managed)
    try:
        assert until(worker,"ready")["runtime"] == "ready"
        worker.submit("respond","/memory")
        restored = until(worker,"idle")["reply"]["text"]
        assert "maroon" in restored and "turquoise" in restored
        worker.submit("respond","How does a rainbow form?")
        result = until(worker,"idle",allow_preview=True)["reply"]
        assert result["model_status"]=="responded" and not result["inference_failure"] and result["text"]
    finally:
        worker.submit("close")
        worker.thread.join(25)
        assert not worker.thread.is_alive()
    report("rollback", prior_owned_engine_checked=True, memory_retained=True, settings_retained=True,
           restored_answer=result["text"])


def main():
    if (sys.platform != "win32" or sys.version_info[:2] != (3, 12) or not __debug__
            or os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.getenv("GITHUB_REPOSITORY") != "BitsTested/Mia"
            or os.getenv("GITHUB_REF") not in ("refs/heads/mia/096-rc-recovery", *SOAK_REFS)):
        raise RuntimeError("Disposable Windows CI only")
    base = Path(os.environ["RUNNER_TEMP"]).resolve()
    if len(sys.argv) == 1:
        with TemporaryDirectory(dir=base, prefix="rc096-") as root:
            work = Path(root)
            home = work / "home"
            local = home / "AppData" / "Local"
            local.mkdir(parents=True)
            os.environ.update(USERPROFILE=str(home), HOME=str(home), LOCALAPPDATA=str(local),
                APPDATA=str(home / "AppData" / "Roaming"), HF_HOME=str(home / "hf"),
                OLLAMA_MODELS=str(home / ".mia" / "runtime" / "pinned-models"),
                TEMP=root, TMP=root, PYTHONPYCACHEPREFIX=str(work / "cache"))
            report("status", running="prepare")
            python = prepare(work)
            optional = ("lab-voice", "lab-default", "lab-preload") if LAB else ()
            failed = []
            for phase in ("migrate", "worker", "restart", "window", *optional, "rollback"):
                report("status", running=phase)
                timeout = 2400 if phase == "restart" and os.getenv("GITHUB_REF") in SOAK_REFS else 540
                try:
                    subprocess.run([python, "-I", "-B", Path(__file__).resolve(), phase],
                                   cwd=work / "app", check=True, timeout=timeout)
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                    if phase not in optional:
                        raise
                    failed.append(phase)
                    report("lab-failures", failed=failed)
            # Report any endurance gate only after exercising the rollback path.
            if os.getenv("GITHUB_REF") in SOAK_REFS:
                restarted = json.loads((base/"rc-windows/restart.json").read_text(encoding="utf8"))
                assert restarted["soak_passed"], "See every Windows worker turn in soak.json"
            if LAB:
                assert not failed, failed
                samples = []
                for mode in ("default", "preload"):
                    record = json.loads((base/f"rc-windows/lab-{mode}.json").read_text(encoding="utf8"))
                    assert record["closed"] and len(record["trials"]) == 2
                    assert record["loaded_at_start"] and record["evicted_for_control"] == (mode == "default")
                    assert record["trials"][0]["sheet_cached"] == (mode == "preload")
                    samples.append((record["source_sha256"], [r["first_frame_sha256"] for r in record["trials"]]))
                assert samples[0] == samples[1], "Approved asset or initial rendered frames differed"
                report("lab-compare", same_asset_and_first_frames=True)
            if PRACTICAL:
                initial = json.loads((base/"rc-windows/worker.json").read_text(encoding="utf8"))
                assert initial["practical_passed"] and restarted["practical_passed"], "See practical-*.json"
            report("status", passed=True)
        return
    app = Path.cwd()
    assert app.name == "app" and app.parent.parent.resolve() == base
    assert app.parent.name.startswith("rc096-") and Path.home() == app.parent / "home"
    sys.path.insert(0, str(app))
    from mia_update import desktop_lock, update_lock
    from mia_installation import installation_status
    from mia_start import installation_voice_dir
    _, receipt = installation_status(app)
    assert Path(sys.prefix).resolve() == installation_voice_dir(Path.home(), receipt["speech"]).resolve()
    phase, = sys.argv[1:]
    if phase == "migrate":
        migrate(app)
        return
    with desktop_lock(), update_lock(app, "application.lock"):
        if phase == "restart" or LAB and phase in ("lab-default", "lab-preload"):
            def local_only(event, args):
                if event == "socket.connect" and isinstance(args[1], tuple) and args[1][0] not in ("127.0.0.1", "::1"):
                    raise PermissionError("External socket in offline restart test")
            sys.addaudithook(local_only)
            os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
        if phase == "restart":
            from mia_voice import LocalSpeech
            speech = LocalSpeech()
            speech.load(download=False)
            assert speech.model is not None
            speech.model = None
        if phase in ("worker", "restart"):
            exercise(app, phase)
        elif phase == "window":
            window(app)
        elif LAB and phase == "lab-voice":
            from mia_neural_voice import prepare as prepare_voice, ready
            prepare_voice("Dora", progress)
            assert ready("Dora")
            report("lab-voice", dora_verified=True)
            if os.getenv("GITHUB_REF")==RECOVERY:
                sys.path.append(str(ROOT/"qa/recovery098"))
                from windows_pair import compare
                compare(app, report)
        elif LAB and phase in ("lab-default", "lab-preload"):
            loader = SourceFileLoader("window_lab", str(ROOT / "qa/foundation/window_load.py"))
            lab = module_from_spec(spec_from_loader(loader.name, loader))
            loader.exec_module(lab)
            lab.run(app, phase.removeprefix("lab-"), report)
        elif phase == "rollback":
            restore(app)
        else:
            raise ValueError("Unexpected CI phase")


if __name__ == "__main__":
    main()
