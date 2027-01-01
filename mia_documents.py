"""Explicit, read-only local document access. No paths from model output."""

from collections import deque
from io import BytesIO
import os
from pathlib import Path, PureWindowsPath
import queue
import re
import stat
import threading
from time import monotonic
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile, ZIP_STORED, ZIP_DEFLATED
import zlib


TEXT_BYTES = 6000
DOCX_BYTES = 2 * 1024 * 1024
XML_BYTES = 512 * 1024
FORMATS = {".txt", ".csv", ".md", ".json", ".log", ".docx"}
MAX_ENTRIES, MAX_RESULTS, MAX_FOLDERS = 6000, 150, 180
# Reject aliases, streams, hidden items, control characters and bidi overrides
# before even inspecting a caller-supplied path.
_BLOCKED = re.compile(
    r"credential|password|passwd|passphrase|private[ _-]?key|secret|api[ _-]?key|"
    r"auth[ _-]?token|access[ _-]?token|refresh[ _-]?token|"
    r"^(?:cookies?|login data|web data|vault|wallet|keychain|keyring|tokens?|"
    r"id_(?:rsa|ed25519|dsa|ecdsa)|ntuser|shadow|sam|security|"
    r"medical records|patient records|system volume information|programdata|windows|"
    r"program files(?: \(x86\))?|appdata|application data)(?:\.|$)|"
    r"\.(?:pfx|p12|pem|key|kdbx|kdb|sqlite3?|db|lnk|url)$|"
    r"[:\\|<>\x00-\x1f\u202a-\u202e\u2066-\u2069]|~\d+(?:\.|$)", re.I)
_PRIVATE_TEXT = re.compile(
    r"-----BEGIN [^-\r\n]*PRIVATE KEY-----|\bbearer\s+[a-z0-9._-]+|"
    r"""(?:password|passwd|passphrase|api[_ -]?key|token|secret|authorization|private[_ -]?key)["']?\s*[:=]""",
    re.I)
_REJECT = "Choose an accessible local document outside protected folders, without links."


def _allowed(name):
    return (not name.startswith((".", "$", "~$")) and not name.endswith((" ", "."))
            and not _BLOCKED.search(name) and not PureWindowsPath(name).is_reserved())


def _ordinary(info, directory):
    flags = getattr(info, "st_file_attributes", 0)
    # Do not hydrate cloud placeholders or follow reparse points (including junctions).
    if flags & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE
                | stat.FILE_ATTRIBUTE_SYSTEM | stat.FILE_ATTRIBUTE_HIDDEN | 0x40000 | 0x400000):
        return False
    if directory:
        return stat.S_ISDIR(info.st_mode)
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def _fixed(anchor):
    if os.name != "nt":
        return True
    import ctypes
    return bool(re.fullmatch("[A-Za-z]:", anchor[:2]) and len(anchor) == 3
                and ctypes.windll.kernel32.GetDriveTypeW(anchor) == 3)


def _checked(path, directory):
    if not path.is_absolute() or path.anchor.startswith(("//", "\\\\")) or not _fixed(path.anchor):
        raise ValueError(_REJECT)
    current = Path(path.anchor)
    info = current.lstat()
    for part in path.parts[1:]:
        current /= part
        if not _allowed(part):
            raise ValueError(_REJECT)
        info = current.lstat()
        if not _ordinary(info, current != path or directory):
            raise ValueError(_REJECT)
    return info


def _docx(data):
    """Main Word paragraphs only. No extraction, DTDs, macros, fields or linked resources."""
    try:
        with ZipFile(BytesIO(data)) as doc:
            main, = [i for i in doc.infolist() if i.filename == "word/document.xml"]
            if (main.file_size > XML_BYTES or main.flag_bits & 1
                    or main.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                raise ValueError
            with doc.open(main) as stream:
                xml = stream.read(XML_BYTES + 1).decode("utf-8-sig")
        if len(xml) > XML_BYTES or "<!" in xml or "\0" in xml:
            raise ValueError
        root = ElementTree.fromstring(xml)
        word = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        if root.tag != word + "document":
            raise ValueError
        # A single pass also bounds the cost of malformed nested paragraphs.
        parts = []
        for element in root.iter():
            if element.tag == word + "p":
                parts.append("\n")
            elif element.tag == word + "t" and element.text:
                parts.append(element.text)
        return "".join(parts).strip()
    except (ValueError, BadZipFile, ElementTree.ParseError, EOFError, RuntimeError,
            NotImplementedError, zlib.error) as exc:
        raise ValueError("Choose an unencrypted DOCX with a small UTF-8 main document.") from exc


def read_document(source):
    """Read the one confirmed document, rechecking the opened file before consuming bytes."""
    path = Path(source)
    extension = path.suffix.casefold()
    if extension not in FORMATS:
        raise ValueError("Choose a TXT, Markdown, CSV, JSON, log or DOCX file.")
    limit = DOCX_BYTES if extension == ".docx" else TEXT_BYTES
    try:
        before = _checked(path, False)
        if before.st_size > limit:
            raise ValueError("Choose a smaller document (6,000 text bytes, 2 MiB for DOCX).")
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            actual = os.fstat(stream.fileno())
            if not (_ordinary(actual, False) and os.path.samestat(actual, before)
                    and os.path.samestat(actual, _checked(path, False))):
                raise ValueError(_REJECT)
            data = stream.read(limit + 1)
    except OSError as exc:
        raise ValueError(_REJECT) from exc
    if len(data) > limit or len(data) != before.st_size:
        raise ValueError("Document changed during reading. Select it again.")
    text = _docx(data) if extension == ".docx" else data.decode("utf-8-sig")
    if not text.strip() or len(text.encode("utf8")) > TEXT_BYTES:
        raise ValueError("Choose a document containing up to 6,000 bytes of readable text.")
    if "\0" in text or "<|" in text or _PRIVATE_TEXT.search(text):
        raise ValueError("MIA cannot process binary, control or possible credential data.")
    return text


def _drives():
    if os.name != "nt":
        return [Path.home()]
    import ctypes
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    return [Path(letter + ":/") for i, letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
            if mask & (1 << i) and _fixed(Path(letter + ":/").anchor)]


def _metadata(item):
    info = item.stat(follow_symlinks=False)
    # Windows DirEntry.stat can omit the link count. Query that one file's
    # metadata without following links; never interpret a zero as a safe count.
    if stat.S_ISREG(info.st_mode) and info.st_nlink == 0:
        return os.lstat(item.path)
    return info


def browse(root, folder, query="", *, broad=False, stop=None):
    """List one directory or search names beneath it. Never open or index file contents."""
    root, folder = Path(root), Path(folder)
    if (not broad and root == Path(root.anchor)) or not folder.is_relative_to(root):
        raise ValueError("Choose a folder, or explicitly allow drive browsing.")
    query = query.strip().casefold()
    if query and not 2 <= len(query) <= 128:
        raise ValueError("Search for 2 to 128 characters of the filename.")
    _checked(folder, True)
    pending = deque([folder])
    seen = subfolders = 0
    found = []
    deadline = monotonic() + 3
    while pending:
        if stop and stop.is_set():
            return [], "Stopped."
        if monotonic() > deadline:
            return found, "Partial results. Choose a narrower folder."
        current = pending.popleft()
        try:
            _checked(current, True)
            with os.scandir(current) as entries:
                for item in entries:
                    if stop and stop.is_set():
                        return [], "Stopped."
                    seen += 1
                    if seen > MAX_ENTRIES or monotonic() > deadline or len(found) >= MAX_RESULTS:
                        return found, "Partial results. Choose a narrower folder."
                    if not _allowed(item.name):
                        continue
                    try:
                        info = _metadata(item)
                    except OSError:
                        continue
                    directory = stat.S_ISDIR(info.st_mode)
                    if not _ordinary(info, directory):
                        continue
                    if directory and query:
                        if subfolders < MAX_FOLDERS:
                            pending.append(Path(item.path))
                        subfolders += 1
                    if not query or query in item.name.casefold():
                        found.append((Path(item.path), directory))
        except (OSError, ValueError):
            if current == folder:
                raise ValueError(_REJECT) from None
    if subfolders > MAX_FOLDERS:
        return found, "Partial results. Choose a narrower folder."
    return found, f"{len(found)} visible items. Protected and inaccessible items are skipped."


def open_browser(root, on_select, *, owner):
    """Modal grant, revoked at close. Only the confirmed file reaches the existing worker."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    if not owner:
        messagebox.showinfo("Local files", "Select the Owner profile to browse and search.", parent=root)
        return
    panel = tk.Toplevel(root)
    panel.transient(root)
    panel.title("Browse & search files")
    panel.geometry("720x430")
    panel.minsize(460, 290)
    panel.columnconfigure(0, weight=1)
    panel.rowconfigure(3, weight=1)
    broad = tk.BooleanVar(panel, False)
    location = tk.StringVar(panel, "Choose one local folder to begin.")
    status = tk.StringVar(panel, "Read-only. Only names are listed. Folder access ends when this window closes.")
    scope = current = running = None
    results = []
    top = ttk.Frame(panel)
    top.grid(row=0, column=0, sticky="ew", padx=10, pady=6)
    ttk.Label(panel, textvariable=location, anchor="w").grid(row=1, column=0, sticky="ew", padx=10)
    filters = ttk.Frame(panel)
    filters.grid(row=2, column=0, sticky="ew", padx=10, pady=6)
    search = ttk.Entry(filters)
    search.pack(side="left", fill="x", expand=True, padx=(0, 6))
    items = tk.Listbox(panel, font=("Segoe UI", 13), activestyle="dotbox", exportselection=False)
    items.grid(row=3, column=0, sticky="nsew", padx=(10, 0))
    scroll = ttk.Scrollbar(panel, command=items.yview)
    scroll.grid(row=3, column=1, sticky="ns", padx=(0, 8))
    items.configure(yscrollcommand=scroll.set)
    ttk.Label(panel, textvariable=status).grid(row=4, column=0, sticky="ew", padx=10, pady=4)
    actions = ttk.Frame(panel)
    actions.grid(row=5, column=0, sticky="ew", padx=10, pady=(0, 8))

    def cancel():
        nonlocal running
        if running:
            running.set()
            running = None
            status.set("Stopped.")

    def close():
        cancel()
        panel.destroy()

    def reset():
        cancel()
        results.clear()
        items.delete(0, "end")

    def display(rows, note):
        results[:] = sorted(rows, key=lambda pair: (not pair[1], str(pair[0]).casefold()))
        for path, directory in results:
            label = path.relative_to(current) if current else path
            items.insert("end", ("[Folder]  " if directory else "") + str(label))
        status.set(note)

    def drives():
        nonlocal scope, current
        reset()
        scope = current = None
        if not broad.get():
            location.set("Choose one local folder to begin.")
            status.set("Drive access is off.")
            return
        location.set("Local fixed drives")
        display([(p, True) for p in _drives()], "Select a drive, then open a folder or search by filename.")

    def change_access():
        if broad.get() and not messagebox.askyesno("Read-only drive access",
                "Allow browsing fixed local drives and searching filenames until this window closes? "
                "Each document still needs separate confirmation.", default="no", parent=panel):
            broad.set(False)
        drives()

    def view(folder, query=""):
        nonlocal current, running
        reset()
        if not folder:
            status.set("Open a drive or choose a folder first.")
            return
        current = folder
        location.set(str(current))
        status.set("Looking up local names…")
        running = token = threading.Event()
        output = queue.SimpleQueue()
        base, granted = scope, broad.get()

        def scan():
            try:
                output.put(browse(base, folder, query, broad=granted, stop=token))
            except (ValueError, OSError) as exc:
                output.put(([], str(exc) if isinstance(exc, ValueError) else _REJECT))

        def poll():
            nonlocal running
            if running is not token:
                return
            try:
                rows, note = output.get_nowait()
            except queue.Empty:
                panel.after(50, poll)
                return
            running = None
            display(rows, note)

        threading.Thread(target=scan, name="MIA filename search", daemon=True).start()
        panel.after(50, poll)

    def choose():
        nonlocal scope
        folder = filedialog.askdirectory(parent=panel, mustexist=True, title="Allow read-only access to this folder")
        if folder:
            scope = Path(folder)
            search.delete(0, "end")
            view(scope)

    def up():
        if current and current != scope:
            view(current.parent)
        elif broad.get():
            drives()

    def select(summarize=False):
        nonlocal scope
        if not items.curselection():
            status.set("Select a folder or a document first.")
            return
        path, directory = results[items.curselection()[0]]
        if directory:
            if scope is None:
                scope = path
            search.delete(0, "end")
            view(path)
            return
        if path.suffix.casefold() not in FORMATS:
            status.set("Supported documents include TXT, Markdown, CSV, JSON, log and DOCX.")
            return
        question = ("Summarize the main points briefly." if summarize else
                    simpledialog.askstring("Ask about this file", "Your question", parent=panel))
        if question and question.strip() and messagebox.askyesno("Read one local document",
                f"{path}\n\nSend the readable text to the local model for this one answer? "
                "No memory entry will be created. Limit 6,000 bytes of text.", default="no", parent=panel):
            close()
            on_select(path, question.strip())

    def find(_event=None):
        if not current:
            status.set("Open a drive or choose a folder first.")
        else:
            view(current, search.get())

    ttk.Button(top, text="Choose folder", command=choose).pack(side="left")
    ttk.Button(top, text="Up", command=up).pack(side="left", padx=6)
    ttk.Checkbutton(top, text="Allow drive browsing (this window)", variable=broad,
                    command=change_access).pack(side="left")
    ttk.Button(filters, text="Find by name", command=find).pack(side="left")
    ttk.Button(filters, text="Stop", command=cancel).pack(side="left", padx=4)
    ttk.Button(actions, text="Open / Ask", command=select).pack(side="left")
    ttk.Button(actions, text="Summarize", command=lambda: select(True)).pack(side="left", padx=6)
    ttk.Button(actions, text="Close", command=close).pack(side="right")
    items.bind("<Double-1>", lambda _: select())
    items.bind("<Return>", lambda _: select())
    search.bind("<Return>", find)
    panel.bind("<Escape>", lambda _: close())
    panel.protocol("WM_DELETE_WINDOW", close)
    panel.grab_set()
    root.wait_window(panel)
