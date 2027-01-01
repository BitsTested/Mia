"""Controlled 0.9.8 desktop integration. No process, network or profile work on import."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


def model_for(paths, *, app=None):
    from mia_rc_native import NativeModel
    from mia_rc_migrate import verify
    def check(binary, gguf):
        if binary != paths.binary or gguf != paths.model:
            raise ValueError("The selected engine or model path changed.")
        verify(paths, cancel=model)
        if app is not None:
            from mia_rc_migrate import preserve_rollback_selection
            preserve_rollback_selection(app, Path.home(), paths)
    model = NativeModel(paths.binary, paths.model, verify=check)
    return model


def validate(paths, cancel, progress):
    """Before committing, exercise an isolated desktop session in the speech interpreter."""
    from mia_desktop_session import DesktopSession
    from mia_dependency_download import check_cancel
    from mia_voice import LocalSpeech
    check_cancel(cancel)
    progress("Checking memory across a temporary profile restart")
    speech = LocalSpeech()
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
                if not (result["text"] and not result["inference_failure"]
                        and session.mind.turn_outcome == "generated_unverified"
                        and session.voice_timings["neural_answer_calls"] == 1 and model.owned()
                        and model.last_metrics.get("eval_count", 0) > 0):
                    return False
            finally:
                session.close()
    finally:
        model.close()

    # Whisper can consume the narrow cold-start margin. Wait for the Qwen
    # child to exit, then require the offline recognizer before activation.
    check_cancel(cancel)
    progress("Checking the offline speech model")
    try:
        speech.load(download=False)
        check_cancel(cancel)
        return speech.model is not None
    finally:
        speech.model = None


def stage(app, progress, cancel, *, archive=None, before_commit=None):
    """Called only by the controlled installation after normal dependency setup."""
    from mia_rc_migrate import prepare
    return prepare(app,progress,cancel,lambda paths: validate(paths,cancel,progress),
                   archive=archive,allow_download=archive is None,before_commit=before_commit)


def select(app, managed, *, stage_requested=False):
    """Allow managed fallback only for an isolated, verified sidecar failure."""
    from mia_dependency_download import InstallCancelled
    from mia_rc_migrate import for_startup, NativeBundleError
    from mia_update_window import progress_window, notify
    try:
        paths = for_startup(app)
    except NativeBundleError:
        notify("MIA setup","The optional engine could not be verified. Using the verified managed engine.")
        return managed
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        raise RuntimeError("MIA could not verify the installation, engine selection or shared Qwen model. "
                           "Neither engine was started. Check the installed files before retrying.") from exc
    if paths is None and stage_requested:
        paths, error = progress_window("Checking the controlled local engine",
            lambda progress, cancel, commit: stage(app, progress, cancel, before_commit=commit))
        if isinstance(error, InstallCancelled):
            raise RuntimeError("MIA setup was cancelled. No engine was selected.") from error
        if error is not None or paths is None:
            raise RuntimeError("MIA could not complete the installation and model checks. "
                               "The previous selection was preserved. No engine was selected.") from error
    return model_for(paths, app=app) if paths is not None else managed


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


def prepare_review():
    """The validated 0.9.5 bridge invokes this only in a disposable 0.9.8 home."""
    from mia_update import desktop_lock, update_lock
    directory = Path(__file__).resolve().parent
    with desktop_lock(), update_lock(directory,"application.lock"):
        model = select(directory, None, stage_requested=True)
        if model is None:
            raise RuntimeError("No verified native selection.")
        model.close()
