"""Test-process-only GitHub responses for an unpublished frozen release."""
from email.message import Message
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import urllib.request as http


def enable(base):
    meta = json.loads((base / "acceptance.json").read_text(encoding="utf-8"))
    tag = "v" + meta.get("target_version", "0.9.2")
    api = "https://api.github.com/repos/BitsTested/Mia"
    codeload = "https://codeload.github.com/BitsTested/Mia/zip/"
    asset = f"https://github.com/BitsTested/Mia/releases/download/{tag}/application.zip"
    metadata = {
        api + "/releases?per_page=100&page=1": [
            {"tag_name": tag, "draft": False, "prerelease": False},
            {"tag_name": "v" + meta.get("baseline_version", "0.9.0"), "draft": False, "prerelease": False},
        ],
        api + "/commits/" + tag: {
            "sha": meta["bridge"], "commit": {"tree": {"sha": meta["bridge_tree"]}},
        },
    }
    downloads = {codeload + meta["bridge"]: "legacy-bridge.zip", asset: "application.zip"}

    class ControlledDelivery(http.BaseHandler):
        handler_order = 100

        def https_open(self, request):
            url = request.full_url
            if url in metadata:
                body = json.dumps(metadata[url]).encode()
                size, stream = len(body), BytesIO(body)
            elif url in downloads:
                file = base / downloads[url]
                size, stream = file.stat().st_size, file.open("rb")
            elif url.startswith((api + "/", codeload,
                                 "https://github.com/BitsTested/Mia/releases/")):
                raise http.URLError("Endpoint outside the controlled MIA release fixture.")
            else:
                return None
            headers = Message()
            headers["Content-Length"] = str(size)
            response = http.addinfourl(stream, headers, url, 200)
            response.msg = "OK"
            return response

    build = http.build_opener

    def controlled_opener(*handlers):
        return build(ControlledDelivery(), *handlers)

    http.build_opener = controlled_opener
    http.install_opener(controlled_opener())

    work = Path(os.environ["MIA_CONTROLLED_WORK"])
    app = work / "app"
    if (tag == "v0.9.6" and Path(sys.argv[0]).resolve() == (app / "mia_desktop.pyw").resolve()
            and (app / "mia_diagnostics.py").is_file()  # skip the minimal bridge
            and (app / "MIA-VERSION.txt").read_text().strip() == "0.9.6"
            and Path.home().resolve() == (work / "home").resolve()):
        # Only observe the controlled candidate. The baseline, dependency tools
        # and updater retain their own import paths and normal execution.
        sys.path.insert(0, str(app))
        record_measurements(app, work)

    if os.environ.get("MIA_CONTROLLED_AUTOMATE") == "1":
        automate(work, meta)


def record_measurements(app, work):
    """Mirror existing privacy-filtered data without adding any engine probes."""
    from collections import deque
    import mia_diagnostics as diagnostics
    from mia_runtime import LocalRuntime

    destination = work / "diagnostics" / f"MIA-0.9.6-{os.getpid()}.json"
    events = deque(maxlen=128)
    snapshot = {}
    observe = LocalRuntime.performance_snapshot
    measure = diagnostics.turn_measurements
    mark = diagnostics.measurement_window

    def save():
        try:
            diagnostics.export(destination, app, snapshot, events)
        except (OSError, ValueError, TypeError):
            # A full/unavailable disk must not interrupt a reply.
            print("Could not save automatic rehearsal diagnostics.", file=sys.stderr)

    def observed(*args, **kwargs):
        nonlocal snapshot
        result = observe(*args, **kwargs)
        snapshot = result
        return result

    def measured(*args, **kwargs):
        event = measure(*args, **kwargs)
        events.append(event)
        save()
        return event

    def marked(*args, **kwargs):
        event = mark(*args, **kwargs)
        events.append(event)
        save()
        return event

    LocalRuntime.performance_snapshot = observed
    diagnostics.turn_measurements = measured
    diagnostics.measurement_window = marked
    save()


def automate(work, meta):
    """Click the native controls and observe restarted windows on a disposable host."""
    import tkinter as tk
    from tkinter import messagebox

    def record(name):
        (work / name).touch()

    app = work / "app"
    entry = Path(sys.argv[0]).resolve()
    prior = meta.get("baseline_version", "0.9.0")
    candidate = meta.get("target_version", "0.9.2")
    if entry.name == "mia_desktop.pyw" and (app / "mia_runtime.py").is_file():
        # A managed runtime and audible acceptance are measured separately.
        # Ensure imports resolve in the copied installation, never the QA checkout.
        sys.path.insert(0, str(app))
        from mia_runtime import LocalRuntime
        LocalRuntime.prepare = lambda self, *args, **kwargs: "unavailable"

    # Windows dependency installation is examined separately. The Linux test
    # naturally takes the application's non-Windows path without a substitute.
    if (entry.name in {"mia_legacy_install.py", "mia_desktop.pyw"}
            and (entry.parent / "mia_installation.py").is_file()):
        sys.path.insert(0, str(entry.parent))
        import mia_installation
        if entry.name == "mia_legacy_install.py" and "-B" in sys.orig_argv and sys.dont_write_bytecode:
            record("preflight-real-imports")
        if os.name == "nt":
            mia_installation.prepare = lambda *args, **kwargs: None
            mia_installation.installation_status = lambda *args, **kwargs: (None, None)

    def approve(title, detail, **options):
        if title == "Update MIA" and f"Install MIA v{candidate}?" in detail:
            record("confirmed-upgrade")
            return True
        if title == "Restore previous Project Mia version":
            record("confirmed-rollback")
            return True
        if title == "Close MIA" and (work / "confirmed-rollback").exists():
            return True
        return False

    def report(title, detail, **options):
        if title in {"MIA", "MIA update", "MIA updates", "MIA setup"}:
            (work / "ui-error.txt").write_text(f"{title}\n{detail}", encoding="utf-8")
        return "ok"

    messagebox.askyesno = approve
    messagebox.showerror = messagebox.showinfo = report

    def children(widget):
        for child in widget.winfo_children():
            yield child
            yield from children(child)

    class ObservedWindow(tk.Tk):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.after(150, self.inspect)

        def inspect(self):
            title = self.title()
            if title == f"Project Mia — {prior}":
                if (work / "confirmed-rollback").exists():
                    # Exercise the actual close handler so its worker saves
                    # and releases the isolated profile lock.
                    def record_closed(event):
                        if event.widget is self:
                            record("previous-window-reopened")
                    self.bind("<Destroy>", record_closed, add="+")
                    callback = self.protocol("WM_DELETE_WINDOW")
                    if callback:
                        self.tk.call(callback)
                    else:
                        self.destroy()
                    return
                for button in children(self):
                    if (button.winfo_class() == "TButton" and
                            str(button.cget("text")) in {"Check updates", f"Update to v{candidate}"} and
                            not button.instate(("disabled",))):
                        button.invoke()
                        return
            if title == f"Project Mia — {candidate}":
                proof = json.loads((work / "app" / "MIA-SOURCE-MANIFEST.json").read_text(encoding="utf-8"))
                assert proof["commit"] == meta["projection_commit"]
                record("canonical-window-reopened")
                if not (work / "canonical-verified").exists():
                    self.after(150, self.inspect)
                    return
                for button in children(self):
                    if (button.winfo_class() == "TButton" and str(button.cget("text")) == "Settings"
                            and not button.instate(("disabled",))):
                        button.invoke()
                        break
                for menu in children(self):
                    if not isinstance(menu, tk.Menu):
                        continue
                    for index in range((menu.index("end") or 0) + 1):
                        if (menu.type(index) == "command" and
                                menu.entrycget(index, "label") == "Restore previous version" and
                                menu.entrycget(index, "state") == "normal"):
                            menu.invoke(index)
                            if (work / "confirmed-rollback").exists():
                                return
            self.after(150, self.inspect)

    tk.Tk = ObservedWindow


if os.environ.get("MIA_CONTROLLED_KIT"):
    enable(Path(os.environ["MIA_CONTROLLED_KIT"]))
