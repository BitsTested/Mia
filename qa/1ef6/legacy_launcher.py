"""First launch after an older updater commits the minimal delivery bridge.

The review builder inserts the canonical app digest/tree and known historical
source inventories into this file. It ships as mia_desktop.pyw in the bridge.
"""
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

from mia_update import desktop_lock, load_manifest, rollback, update_lock, verify_baseline_files


DELIVERY = None  # prepended by the review builder
KNOWN = None
ASSET = None


def check_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.port not in (None, 443) or parsed.username or parsed.password
            or parsed.hostname not in ("github.com", "release-assets.githubusercontent.com",
                                      "objects.githubusercontent.com")):
        raise ValueError("The verified application download left its approved delivery hosts.")


class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(progress, cancel):
    size = DELIVERY["archive_bytes"]
    if type(size) is not int or not 0 < size <= 40 * 1024**2:
        raise ValueError("The canonical application exceeds the legacy download limit.")
    check_url(ASSET)
    result = bytearray()
    with build_opener(Redirect()).open(Request(ASSET, headers={"User-Agent": "MIA-legacy-bootstrap/1"}),
                                     timeout=15) as response:
        while len(result) < size:
            if cancel.is_set():
                raise InterruptedError("Setup was cancelled.")
            chunk = response.read(min(1024**2, size - len(result)))
            if not chunk:
                raise ConnectionError("The application download ended early.")
            result.extend(chunk)
            progress("Downloading the verified application", len(result), size)
        if response.read(1):
            raise ValueError("Application download exceeded the approved size.")
    return bytes(result)


def prepare_runner(canonical, directory):
    """Extract the byte-verified canonical package in a scratch folder."""
    if (len(canonical) != DELIVERY["archive_bytes"] or sha256(canonical).hexdigest() != DELIVERY["archive_sha256"]):
        raise ValueError("Application download failed its exact SHA-256 check.")
    root = directory / "app"
    root.mkdir()
    expected = "Mia-" + DELIVERY["projection_commit"]
    if not re.fullmatch(r"Mia-[a-f0-9]{40}", expected):
        raise ValueError("Invalid canonical application identity.")
    expanded = 0
    modes = {}
    with ZipFile(BytesIO(canonical)) as package:
        for entry in package.infolist():
            path = entry.orig_filename.split("/")
            if (entry.is_dir() or entry.orig_filename != entry.filename or path[0] != expected
                    or len(path) <= 1 or any(not re.fullmatch(r"[A-Za-z0-9._ -]+", p) or p in (".", "..") for p in path[1:])):
                raise ValueError("Invalid canonical package member.")
            expanded += entry.file_size
            if expanded > 100 * 1024**2:
                raise ValueError("Expanded application exceeded the legacy limit.")
            target = root.joinpath(*path[1:])
            modes["/".join(path[1:])] = "100755" if (entry.external_attr >> 16) & 0o111 else "100644"
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                output.write(package.read(entry))
    return root, modes


def switch_to_canonical(root, progress, cancel, commit, *, acquire=fetch, configure=None):
    """Download and stage before leaving the reversible legacy bridge."""
    with desktop_lock(), update_lock(root, "application.lock"), update_lock(root) as control:
        if load_manifest(root) is None:
            raise ValueError("The verified legacy bridge is not installed.")
        restored = False
        try:
            with tempfile.TemporaryDirectory(prefix="mia-legacy-candidate-") as directory:
                directory = Path(directory)
                data = acquire(progress, cancel)
                unpacked, modes = prepare_runner(data, directory)
                # Run trusted code outside both the old source and bridge root.
                # A small request file carries only the verified inventories.
                request = directory / "request.json"
                import json
                request.write_text(json.dumps({"release": DELIVERY,"modes": modes}), encoding="utf-8")
                if configure is None:
                    # Real preflight imports must not add managed paths to the
                    # tree it has just verified.
                    args = [sys.executable, "-B", str(unpacked / "mia_legacy_install.py"), "prepare", str(request)]
                    child = subprocess.Popen(args, cwd=unpacked, text=True, stdout=subprocess.PIPE,
                                             env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                                             stderr=subprocess.DEVNULL, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                    finished = threading.Event()
                    def forward_cancel():
                        while not finished.wait(.2):
                            if cancel.is_set():
                                request.with_suffix(".cancel").touch()
                                return
                    forwarding = threading.Thread(target=forward_cancel)
                    forwarding.start()
                    try:
                        for line in child.stdout:
                            if line.startswith("MIA_PROGRESS "):
                                progress(*json.loads(line.removeprefix("MIA_PROGRESS ")))
                        if child.wait() != 0:
                            raise RuntimeError("Required application dependencies did not pass preparation.")
                    finally:
                        finished.set()
                        forwarding.join()
                        child.stdout.close()
                else:
                    configure(unpacked, DELIVERY["projection_commit"], progress, cancel)
                commit()
                if not rollback(root,control):
                    raise RuntimeError("The exact pre-update installation could not be restored for migration.")
                restored = True
                prior = load_manifest(root)
                if prior is None:
                    verified = None
                    for baseline in KNOWN:
                        try:
                            verify_baseline_files(root,baseline)
                        except (OSError,ValueError):
                            continue
                        verified = baseline
                        break
                    if verified is None:
                        raise ValueError("The prior app could not be attributed to a supported exact source archive.")
                else:
                    verified = None
                from mia_update import apply
                if not apply(root, control, unpacked, DELIVERY["projection_commit"],
                             verified_baseline=verified)[0]:
                    raise RuntimeError("Canonical application did not commit.")
        except BaseException:
            if not restored:
                rollback(root,control)
            raise


def offer_native(ask, parent):
    """Consent belongs to this one update, never to later desktop launches."""
    if (os.name != "nt" or DELIVERY.get("version") != "0.9.6"
            or os.environ.get("MIA_096_RC_STAGE") == "1"):
        return False
    return ask("MIA 0.9.6 experimental alpha",
               "MIA can invent facts or give unsafe answers. Do not rely on it for important decisions.\n\n"
               "Download and test the verified llama.cpp CPU engine (26 MB) with your local Qwen model? "
               "This backs up profiles and keeps Ollama available. Setup may take several minutes.\n\n"
               "Choose Yes for the faster experimental engine or No to keep your current setup.",
               parent=parent, default="no")


def prepare_native(app):
    """Use the verified speech interpreter and the frozen installer's transaction."""
    from mia_installation import installation_status
    from mia_start import environment_python, installation_voice_dir
    commit, state = installation_status(app)
    if commit != DELIVERY["projection_commit"] or not state:
        raise RuntimeError("The verified application and speech setup are required.")
    python = environment_python(installation_voice_dir(Path.home(), state["speech"])).with_name("pythonw.exe")
    code = ("import sys; sys.path.insert(0,sys.argv[1]); "
            "from mia_rc_host import prepare_review; prepare_review()")
    try:
        subprocess.run([str(python), "-I", "-B", "-c", code, str(app)],
                       cwd=app, timeout=420, check=True)
    except subprocess.SubprocessError as exc:
        raise RuntimeError("Native setup was cancelled or could not be verified. "
                           "To keep the previous engine, choose No at the engine prompt on your next update.") from exc


def main():
    import tkinter as tk
    from tkinter import ttk, messagebox

    root = tk.Tk()
    root.title("Project Mia — Completing update")
    root.geometry("510x180")
    events = queue.Queue()
    cancelled = threading.Event()
    committing = threading.Event()
    guard = threading.Lock()
    message = tk.StringVar(value="Preparing the verified application…")
    ttk.Label(root, textvariable=message, wraplength=465).pack(padx=20,pady=25)

    def request_cancel():
        with guard:
            if not committing.is_set():
                cancelled.set()
                message.set("Cancelling and restoring the previous app…")
                button.state(["disabled"])

    button = ttk.Button(root,text="Cancel",command=request_cancel)
    button.pack()
    root.protocol("WM_DELETE_WINDOW",request_cancel)

    native = offer_native(messagebox.askyesno, root)

    def commit():
        with guard:
            if cancelled.is_set():
                raise InterruptedError("Update cancelled.")
            committing.set()
        events.put(("progress","Installing and verifying the application"))

    app_path = Path(__file__).resolve().parent
    def work():
        try:
            switch_to_canonical(app_path,
                lambda phase, *amount: events.put(("progress",phase if not amount or amount[1] is None else
                    f"{phase} — {amount[0]/1024**2:.1f} of {amount[1]/1024**2:.1f} MiB")),
                cancelled, commit)
            from mia_update_window import reopen_checked
            try:
                if native:
                    prepare_native(app_path)
                reopen_checked(app_path)
            except (OSError,RuntimeError,ValueError) as error:
                with desktop_lock(), update_lock(app_path,"application.lock"), update_lock(app_path) as control:
                    rollback(app_path, control)
                raise RuntimeError(f"{error} The previous application was restored.") from error
        except Exception as error:
            events.put(("failed",str(error)))
        else:
            events.put(("done",None))

    def poll():
        try:
            kind, text = events.get_nowait()
        except queue.Empty:
            root.after(80,poll)
            return
        if kind == "progress":
            if not cancelled.is_set():
                message.set(text)
            if committing.is_set():
                button.state(["disabled"])
            root.after(10,poll)
            return
        if kind == "failed":
            messagebox.showinfo("MIA update",text,parent=root)
            subprocess.Popen([sys.executable, str(app_path / "mia_desktop.pyw")], cwd=app_path)
        root.destroy()

    threading.Thread(target=work).start()
    root.after(80,poll)
    root.mainloop()


if __name__ == "__main__":
    main()
