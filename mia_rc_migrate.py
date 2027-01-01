"""Opt-in Windows RC runtime. The installed application's commit selects a sidecar.

The caller holds MIA's desktop lock and pauses user work during preparation and
rollback. The installation lock serializes these operations with dependency setup.
No writes to the source tree, model cache, profiles or stock installation receipt.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import stat
from tempfile import TemporaryDirectory
from threading import Event
from uuid import uuid4
from zipfile import ZipFile

import mia_installation as setup
import mia_update as update
from mia_084_bridge import private_inventory, safe_absolute
from mia_dependency_download import check_cancel, download, verify_download
from mia_maintenance import backup_database
from mia_release import installed_version
from tools.install_managed_ollama import verify_candidate, verify_x64

PUBLISHED_097 = "706f065242d0b6b0df25dc893f1983d2511f331a"
PUBLISHED_096 = "5855e912cf433bed1b17484b923ec40930bd2cbe"
BUILD = "b13171"
ARCHIVE = f"llama-{BUILD}-bin-win-cpu-x64.zip"
URL = f"https://github.com/ggml-org/llama.cpp/releases/download/{BUILD}/{ARCHIVE}"
ARCHIVE_BYTES = 25_741_203
ARCHIVE_SHA256 = "5d91f747a77f5418ba825ec7f6b7a51c31fdbada720a51ad6ba3c3982525fbef"
# Derived from the pinned upstream ZIP. Hash sorted ASCII "name SHA256\n" for
# every DLL, the server and the included notice. Never trust a writable file list.
BUNDLE_SHA256 = "dcabd465171b07f1a008b98a932ee40d4f3b02ab2328c9a043d2a1ee8dc37462"
SERVER = "llama-server.exe"
NOTICE = "LICENSE-LLVM-OpenMP"
MAX_EXPANDED = 96 * 1024**2


@dataclass(frozen=True)
class NativePaths:
    binary: Path
    model: Path
    backup: Path


class NativeBundleError(ValueError):
    """Only the isolated native bundle failed. The managed fallback was verified."""


def _regular(path):
    path = safe_absolute(path)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Expected a private regular file with no links.")
    return path


def _verify_bundle(binary, cancel=None):
    folder = safe_absolute(binary.parent)
    inventory = sha256()
    size = 0
    for item in sorted(folder.iterdir(), key=lambda p: p.name):
        if cancel is not None:
            check_cancel(cancel)
        path = _regular(item)
        size += path.stat().st_size
        if size > MAX_EXPANDED or not path.name.isascii():
            raise ValueError("Unexpected native runtime inventory.")
        if path.name != NOTICE:
            try:
                verify_x64(path)
            except ValueError as exc:
                raise ValueError("Invalid x64 native executable or library.") from exc
        inventory.update(f"{path.name} {update.digest(path)}\n".encode("ascii"))
    if (binary.name != SERVER or not binary.is_file()
            or inventory.hexdigest() != BUNDLE_SHA256):
        raise ValueError("Native server or libraries failed SHA-256 verification.")


def _extract(archive, folder, cancel):
    verify_download(_regular(archive), ARCHIVE_BYTES, ARCHIVE_SHA256, cancel)
    folder.mkdir()
    with ZipFile(archive) as package:
        entries = package.infolist()
        if len(entries) > 128 or sum(e.file_size for e in entries) > MAX_EXPANDED:
            raise ValueError("Unexpected native archive size.")
        update.validate_names(e.filename for e in entries)
        for entry in entries:
            check_cancel(cancel)
            name = entry.filename
            if (entry.orig_filename != name or "/" in name or entry.external_attr & 0x400
                    or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError("Unsafe native archive entry.")
            if name.endswith(".dll") or name in (NOTICE, SERVER):
                with package.open(entry) as source, (folder / name).open("xb") as target:
                    shutil.copyfileobj(source, target, 1024**2)
    _verify_bundle(folder / SERVER)


def _verify_model(model, cancel):
    cache = model.parent.parent
    if model != cache / "blobs" / ("sha256-" + setup.GGUF):
        raise ValueError("Unexpected model location.")
    manifest = _regular(cache.joinpath(*setup.MODEL_PART))
    verify_download(manifest, len(setup.MODEL_MANIFEST), setup.PINNED_DIGEST, cancel)
    files = setup._files()
    if (setup.GGUF, setup.MODEL_BYTES) not in files:
        raise ValueError("Missing pinned Qwen GGUF.")
    for checksum, size in files:
        path = _regular(cache / "blobs" / ("sha256-" + checksum))
        verify_download(path, size, checksum, cancel)


def verify(paths, *, cancel=None):
    """Recheck the entire executable directory and every Qwen blob before spawn."""
    cancel = Event() if cancel is None else cancel
    check_cancel(cancel)
    _verify_bundle(paths.binary, cancel)
    _verify_model(paths.model, cancel)


def _installation(app, home):
    setup.validate_platform()
    commit, state = setup.installation_status(app, home)
    if not state or installed_version(app) != "0.9.8":
        raise ValueError("A prepared MIA 0.9.8 Windows installation is required.")
    source = update.load_manifest(app)
    required = {"mia_rc_native.py", "mia_rc_migrate.py", "mia_desktop.pyw",
                "MIA-VERSION.txt", setup.MANIFEST, "mia-qwen-manifest.json"}
    if (source["commit"] != commit or not required <= source["files"].keys()
            or _regular(app / update.COMMIT_MARKER).read_text(encoding="ascii").strip() != commit):
        raise ValueError("The installed application does not match this RC.")
    for name, checksum in source["files"].items():
        if update.digest(_regular(update.path_for(app, name))) != checksum:
            raise ValueError("Installed RC source failed SHA-256 verification.")
    cache = setup.model_path(home, state["model_mode"])
    if not cache.is_absolute() or cache.drive.startswith("\\\\"):
        raise ValueError("The RC requires a local model cache.")
    return commit, safe_absolute(cache / "blobs" / ("sha256-" + setup.GGUF))


def _selection(home, commit):
    return safe_absolute(home / ".mia" / "installation" / "native-rc" / (commit + ".json"))


def _paths(home, generation, model):
    data = home / ".mia"
    folder = safe_absolute(data / "runtime" / "native-rc" / generation)
    backup = safe_absolute(data / "backups" / "native-rc" / generation)
    return NativePaths(folder / "bin" / SERVER, model, backup)


def _receipt(commit, generation):
    return {"commit": commit, "generation": generation, "build": BUILD,
            "archive_sha256": ARCHIVE_SHA256, "bundle_sha256": BUNDLE_SHA256,
            "gguf_sha256": setup.GGUF, "manifest_sha256": setup.PINNED_DIGEST}


def _prior_selection(app, home, commit):
    """Follow an opted-in application through one or two compatible upgrades.

    The update journal identifies the prior app. Its engine selection remains
    untouched for application rollback. A local deselection still wins.
    """
    path = _selection(home, commit)
    if (installed_version(app) != "0.9.8" or not update.rollback_available(app)
            or any(path.parent.glob(path.stem + ".*.disabled"))):
        return None
    previous = update.checked(app, [update.CONTROL, "rollback", "metadata"])
    prior = update.load_manifest(previous)
    if not prior or prior["commit"] not in {PUBLISHED_096, PUBLISHED_097}:
        return None
    old = _selection(home, prior["commit"])
    if old.exists():
        return _regular(old)
    # 0.9.7 borrowed the 0.9.6 receipt through its one-level rollback
    # journal. Updating consumes that journal. Never revive an opt-out.
    if prior["commit"] == PUBLISHED_097 and not any(old.parent.glob(old.stem + ".*.disabled")):
        original = _selection(home, PUBLISHED_096)
        if original.exists() and (home / ".mia/installation" / f"ready-{PUBLISHED_096}.json").is_file():
            return _regular(original)
    return None


def _resolve(app, home):
    """Resolve a selection against installed source. No executable is trusted yet."""
    app, home = safe_absolute(app), safe_absolute(home or Path.home())
    commit, _ = setup.installation_status(app, home)
    if not commit:
        return None
    path = _selection(home, commit)
    selected = commit
    if not path.exists():
        path = _prior_selection(app, home, commit)
        if path is None:
            return None
        selected = path.stem
    with _regular(path).open("rb") as stream:
        payload = stream.read(4097)
    if len(payload) > 4096:
        raise ValueError("Oversized RC runtime selection.")
    record = json.loads(payload)
    key = record.get("generation") if isinstance(record, dict) else None
    if (not isinstance(key, str) or not re.fullmatch("[0-9a-f]{32}", key)
            or record != _receipt(selected, key)):
        raise ValueError("Invalid RC runtime selection.")
    current, model = _installation(app, home)
    if current != commit:
        raise ValueError("Application changed during startup.")
    return _paths(home, key, model)


def active(app, *, home=None):
    """Return None for stock mode. An invalid selection fails closed, offline."""
    paths = _resolve(app, home)
    if paths is not None:
        verify(paths)
    return paths


def preserve_rollback_selection(app, home, paths):
    """Retain an inherited selection for 0.9.7 after its journal is replaced.

    Called only after the installed source, engine, model and receipt passed
    verification. Never overwrite the original opt-in or a disabled choice.
    """
    current, _ = setup.installation_status(app, home)
    if not current or _selection(home, current).exists() or not update.rollback_available(app):
        return
    previous = update.load_manifest(update.checked(app, [update.CONTROL, "rollback", "metadata"]))
    if not previous or previous["commit"] != PUBLISHED_097:
        return
    with update.update_lock(safe_absolute(home / ".mia" / "installation")):
        old = _selection(home, PUBLISHED_097)
        if old.exists() or _prior_selection(app, home, current) != _selection(home, PUBLISHED_096):
            return
        if _resolve(app, home) != paths:
            return
        generation = paths.binary.parent.parent.name
        update.write_json(old, _receipt(PUBLISHED_097, generation), old.parent)


def for_startup(app):
    """Resolve desktop paths. The worker verifies all bytes once at launch.

    Check the small bundle here only to distinguish a recoverable sidecar
    failure. Both engines share the model, so fallback also requires an intact
    model and managed runtime. Any other error must prevent both launches.
    """
    home = Path.home()
    paths = _resolve(app, home)
    if paths is not None:
        try:
            _verify_bundle(paths.binary)
        except (OSError, ValueError) as exc:
            _verify_model(paths.model, Event())
            verify_candidate(home)
            raise NativeBundleError("Native engine verification failed.") from exc
    return paths


def _snapshot(app, home, commit, databases, backup, cancel):
    data = home / ".mia"
    backup.mkdir(mode=0o700, parents=True)
    for db in databases:
        check_cancel(cancel)
        relative = db.relative_to(data)
        copy = backup_database(db, backup / relative.parent)
        if copy is None:
            raise ValueError("Private profile disappeared during backup.")
        copy.rename(backup / relative)
    configs = [app / update.MANIFEST, app / update.COMMIT_MARKER, app / setup.MANIFEST,
               data / "installation" / ("ready-" + commit + ".json")]
    selection = _selection(home, commit)
    if selection.exists():
        configs.append(selection)
    for path in configs:
        copy = backup / path.name
        shutil.copyfile(_regular(path), copy)
        if update.digest(copy) != update.digest(path):
            raise ValueError("Configuration backup failed verification.")


def prepare(app, progress, cancel, validate, *, home=None, archive=None, allow_download=False,
            before_commit=None):
    """Stage a new generation. validate(paths) must close its test engine and return True.

    Pass an explicit local ZIP or grant download consent. Every failure leaves
    the previous selection, profiles, runtime and application rollback intact.
    """
    check_cancel(cancel)
    if archive is None and allow_download is not True:
        raise ValueError("Select the pinned Windows CPU ZIP or approve its download.")
    app, home = safe_absolute(app), safe_absolute(home or Path.home())
    data = safe_absolute(home / ".mia")
    directory = safe_absolute(data / "installation")
    with update.update_lock(directory):
        progress("Checking the installed application and previous managed runtime")
        commit, model = _installation(app, home)
        verify_candidate(home)
        generation = uuid4().hex
        paths = _paths(home, generation, model)
        destination = paths.binary.parent.parent
        selection = _selection(home, commit)
        _, databases = private_inventory(data)
        needed = MAX_EXPANDED + ARCHIVE_BYTES + 64 * 1024**2
        for db in databases:
            needed += _regular(db).stat().st_size
            wal = Path(str(db) + "-wal")
            if wal.exists():
                needed += _regular(wal).stat().st_size
        setup._check_space(directory, needed)
        progress("Verifying the existing Qwen model and manifest")
        _verify_model(model, cancel)
        progress("Backing up profiles, shared memory and settings")
        _snapshot(app, home, commit, databases, paths.backup, cancel)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix="stage-", dir=destination.parent) as scratch:
            stage = Path(scratch) / "runtime"
            stage.mkdir()
            package = stage / ARCHIVE
            if archive is None:
                download(URL, package, ARCHIVE_BYTES, ARCHIVE_SHA256,
                         lambda n, total: progress("Downloading llama.cpp CPU runtime", n, total), cancel)
            else:
                verify_download(_regular(archive), ARCHIVE_BYTES, ARCHIVE_SHA256, cancel)
                shutil.copyfile(archive, package)
            progress("Verifying and staging the native CPU runtime")
            _extract(package, stage / "bin", cancel)
            check_cancel(cancel)
            progress("Testing local inference before activation")
            staged = NativePaths(stage / "bin" / SERVER, model, paths.backup)
            if validate(staged) is not True:
                raise RuntimeError("Native inference validation failed.")
            check_cancel(cancel)
            _verify_bundle(staged.binary)
            _verify_model(model, cancel)
            if _installation(app, home) != (commit, model):
                raise ValueError("MIA installation changed during validation.")
            stage.rename(destination)
            check_cancel(cancel)
            selection.parent.mkdir(parents=True, exist_ok=True)
            if before_commit is not None:
                before_commit()
            check_cancel(cancel)
            update.write_json(selection, _receipt(commit, generation), selection.parent)
        return paths


def rollback(app, *, home=None):
    """Atomically deselect this commit. Keep all runtimes, backups and user changes."""
    app, home = safe_absolute(app), safe_absolute(home or Path.home())
    commit, _ = setup.installation_status(app, home)
    if not commit:
        return False
    selection = _selection(home, commit)
    with update.update_lock(safe_absolute(home / ".mia" / "installation")):
        disabled = selection.with_suffix("." + uuid4().hex + ".disabled")
        if selection.exists():
            _regular(selection).rename(disabled)
        elif _prior_selection(app, home, commit) is not None:
            disabled.touch(exist_ok=False)
        else:
            return False
        return True
