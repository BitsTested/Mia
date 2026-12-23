"""Controlled 0.9.6 desktop integration. No process, network or profile work on import."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


def model_for(paths):
    from mia_rc_native import NativeModel
    from mia_rc_migrate import verify
    return NativeModel(paths.binary, paths.model, verify=lambda binary, gguf: verify(paths))


def validate(paths, cancel, progress):
    """Before committing, exercise an isolated desktop session in the speech interpreter."""
    from mia_desktop_session import DesktopSession
    from mia_dependency_download import check_cancel
    from mia_voice import LocalSpeech
    check_cancel(cancel)
    progress("Checking the offline speech model and a temporary profile")
    speech = LocalSpeech()
    speech.load(download=False)
    check_cancel(cancel)
    model = model_for(paths)
    model.cancel_event = cancel
    model.answer_cancelled = cancel.is_set
    try:
        with TemporaryDirectory(prefix="mia-rc-check-") as root:
            db = Path(root)/"mind.sqlite3"
            session = DesktopSession(db, model=model, speech=speech, review_first=True)
            try:
                session.respond("Remember that my test folder is amber.", progress)
            finally:
                session.close()
            session = DesktopSession(db, model=model, speech=speech, review_first=True)
            try:
                if "amber" not in session.respond("/memory",progress)["text"].lower():
                    return False
                progress("Checking one offline reply using the verified Qwen model")
                result = session.respond("Hi, how are you doing?", progress)
                check_cancel(cancel)
                return bool(result["text"] and not result["inference_failure"]
                            and session.mind.turn_outcome=="generated_unverified"
                            and session.voice_timings["neural_answer_calls"]==1 and model.owned()
                            and model.last_metrics.get("eval_count",0)>0)
            finally:
                session.close()
    finally:
        model.close()


def stage(app, progress, cancel, *, archive=None, before_commit=None):
    """Called only by the controlled installation after normal dependency setup."""
    from mia_rc_migrate import prepare
    return prepare(app,progress,cancel,lambda paths: validate(paths,cancel,progress),
                   archive=archive,allow_download=archive is None,before_commit=before_commit)


def select(app, managed, *, stage_requested=False):
    """Only an existing, verified selection can change ordinary offline startup."""
    from mia_rc_migrate import active
    from mia_update_window import progress_window, notify
    try:
        paths=active(app)
        if paths is None and stage_requested:
            paths,error=progress_window("Checking the controlled local engine",
                lambda progress,cancel,commit: stage(app,progress,cancel,before_commit=commit))
            if error is not None:
                raise RuntimeError("Could not complete the native engine check.") from error
        return model_for(paths) if paths is not None else managed
    except (OSError,RuntimeError,ValueError,sqlite3.Error):
        notify("MIA setup","The optional engine could not be verified. Using the previous managed engine.")
        return managed


def snapshot(model):
    from mia_awareness import device_status
    from mia_runtime import installed_ram_bytes
    from mia_runtime_probe import PINNED_DIGEST
    memory=device_status(include_commit=True)
    report=model.diagnostics()
    running=bool(report.get("owned"))
    return dict(engine="llama.cpp-b13171",runtime_verified_owned=running,requested_vulkan=False,
                available_ram_bytes=memory.get("available_ram_bytes"),
                os_visible_ram_bytes=memory.get("ram_bytes"),installed_ram_bytes=installed_ram_bytes(),
                available_commit_bytes=memory.get("available_commit_bytes"),
                external_power=memory.get("external_power"),battery_percent=memory.get("battery_percent"),
                model_digest=PINNED_DIGEST if running else None,runner_generation=report.get("starts"),
                runner_threads=4,runner_batch=512,kv_cache_type="f16",
                resident_models_count=int(running),backend="cpu" if running else None,
                allocation={"placement":"cpu" if running else "not_loaded","context_length":2048},
                native_requests=report.get("requests"),native_startup_s=report.get("startup_s"))
