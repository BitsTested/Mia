"""Windowed application setup, update and recovery."""
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

from mia_dependency_download import InstallCancelled, check_cancel
from mia_installation import installation_status, prepare, record_lifecycle
from mia_release import Release, install_release
from mia_maintenance import rollback_update
from mia_update import desktop_lock


def progress_window(title, operation):
    """Run a setup step on a worker. Leave recovery decisions to the caller."""
    root = tk.Tk()
    root.title("Project Mia — " + title)
    root.geometry("520x220")
    root.resizable(False, False)
    events = queue.Queue()
    cancel = threading.Event()
    committing = threading.Event()
    state_lock = threading.Lock()
    answer = []
    panel = ttk.Frame(root, padding=20)
    panel.pack(fill="both", expand=True)
    message = tk.StringVar(value="Preparing installation…")
    ttk.Label(panel, text=title, font=("Segoe UI", 17, "bold")).pack(anchor="w")
    ttk.Label(panel, textvariable=message, wraplength=475).pack(fill="x", pady=12)
    bar = ttk.Progressbar(panel, mode="indeterminate")
    bar.pack(fill="x")
    bar.start(12)

    def request_cancel():
        with state_lock:
            if not committing.is_set():
                cancel.set()
                message.set("Cancelling after the active operation reaches a safe point…")
                button.state(["disabled"])

    def progress(stage, received=None, size=None):
        events.put(("progress", (stage, received, size)))

    def commit():
        with state_lock:
            check_cancel(cancel)
            committing.set()
        progress("Installing and verifying the application")

    button = ttk.Button(panel, text="Cancel", command=request_cancel)
    button.pack(anchor="e", pady=12)
    root.protocol("WM_DELETE_WINDOW", request_cancel)

    def work():
        try:
            events.put(("done", (operation(progress, cancel, commit), None)))
        except Exception as error:
            events.put(("done", (None, error)))

    def poll():
        while True:
            try:
                kind, value = events.get_nowait()
            except queue.Empty:
                root.after(80, poll)
                return
            if kind == "done":
                answer.append(value)
                root.destroy()
                return
            stage, received, size = value
            if cancel.is_set():
                continue
            if committing.is_set():
                button.state(["disabled"])
            message.set(stage if size is None else f"{stage} — {received / 1024**2:.1f} of {size / 1024**2:.1f} MiB")
            if size is not None and bar.cget("mode") != "determinate":
                bar.stop()
                bar.configure(mode="determinate")
            if size is not None:
                bar.configure(maximum=size, value=received)
            elif bar.cget("mode") != "indeterminate":
                bar.configure(mode="indeterminate")
                bar.start(12)

    worker = threading.Thread(target=work)
    worker.start()
    root.after(80, poll)
    root.mainloop()
    worker.join()
    return answer[0]


def notify(title, detail):
    root = tk.Tk()
    root.withdraw()
    try:
        messagebox.showinfo(title, detail, parent=root)
    finally:
        root.destroy()


def reopen(directory, interpreter=None):
    subprocess.Popen([str(interpreter or sys.executable), str(directory / "mia_desktop.pyw")], cwd=directory)


def prepare_review_engine(directory, python):
    """Run consented engine setup before starting the normal 45-second desktop check."""
    if os.environ.pop("MIA_096_RC_STAGE","") != "1":
        return
    work = os.environ.get("MIA_CONTROLLED_WORK")
    if not work or (Path(work).resolve() / "app" != Path(directory).resolve()
                    or Path(work).resolve() / "home" != Path.home().resolve()):
        raise RuntimeError("Native review requires an isolated rehearsal directory.")
    # Setup runs inside the verified speech environment. No import from cwd
    # until the parent has checked the installation and scoped review root.
    code = ("import sys; sys.path.insert(0,sys.argv[1]); "
            "from mia_rc_host import prepare_review; prepare_review()")
    try:
        subprocess.run([str(python), "-I", "-B", "-c", code, str(directory)],
                       cwd=directory, timeout=420, check=True)
    except subprocess.SubprocessError as exc:
        raise RuntimeError("The isolated native engine setup was cancelled or failed verification.") from exc


def reopen_checked(directory):
    _, state = installation_status(directory)
    if state is None:
        reopen(directory)
        return
    from mia_start import environment_python, installation_voice_dir
    python = environment_python(installation_voice_dir(Path.home(),state["speech"])).with_name("pythonw.exe")
    prepare_review_engine(directory, python)
    with tempfile.TemporaryDirectory(prefix="mia-restart-") as tmp:
        ready = Path(tmp) / "ready"
        child = subprocess.Popen([str(python), str(directory / "mia_desktop.pyw")], cwd=directory,
                                 env=dict(os.environ,MIA_RESTART_ACK=str(ready)))
        deadline = time.monotonic() + 45
        while child.poll() is None and time.monotonic() < deadline:
            if ready.is_file():
                return
            time.sleep(.15)
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        raise RuntimeError("The updated application did not confirm that its profile screen and managed runtime were ready.")


def main():
    restore = sys.argv[1:] == ["rollback"]
    directory = Path(__file__).resolve().parent
    release = None if restore else Release(*sys.argv[1:])

    def operation(progress, cancel, commit):
        with desktop_lock():
            if restore:
                commit()
                return rollback_update(directory)
            changed = install_release(directory, release,
                prepare=lambda app, sha: prepare(app, sha, progress, cancel),
                progress=progress, before_commit=commit)
        if changed:
            progress("Restarting MIA and verifying readiness")
            try:
                reopen_checked(directory)
            except (OSError, RuntimeError, ValueError) as error:
                with desktop_lock():
                    if not rollback_update(directory):
                        raise RuntimeError("Restart failed and no previous version was available.") from error
                record_lifecycle("rolled_back",release.sha)
                raise RuntimeError(f"{error} The previous working version was restored.") from error
        return changed

    changed, error = progress_window("Restoring MIA" if restore else "Updating MIA", operation)
    if error is not None:
        status = "cancelled" if isinstance(error, InstallCancelled) else "failed"
        record_lifecycle(status, release.sha if release else None)
        notify("MIA update", f"{error}\n\nMIA will reopen the existing installation.")
    else:
        record_lifecycle("rolled_back" if restore and changed else "installed" if changed else "unchanged",
                         release.sha if release else None)
    if changed and not restore:
        return
    try:
        reopen(directory)
    except OSError as error:
        notify("MIA update", f"MIA could not reopen automatically. Start MIA from the desktop shortcut.\n\n{error}")


if __name__ == "__main__":
    main()
