"""Prepare verified Windows dependencies before an application commit.

A release is activated only by an already verified installed source manifest.
Component caches are side by side and any previous runtime or model is retained.
"""
from hashlib import sha256
from http.client import HTTPException
import json
import os
from pathlib import Path
import platform
from pkgutil import get_data
import shutil
import socket
import subprocess
import sys
import time

from mia_acceleration import installed_digest
from mia_dependency_download import check_cancel, download, verify_download
from mia_gpu import EngineEvidence, own_windows_process_tree
from mia_release import installed_version, SHA_RE
from mia_runtime import _local_json
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
from mia_update import checked, digest, load_manifest, update_lock, write_json
from tools.install_managed_ollama import CANDIDATE_SHA256, CANDIDATE_SIZE, CANDIDATE_VERSION, install, verify_candidate

MANIFEST = "mia-dependencies.json"
PORT = 11543
REGISTRY = "https://registry.ollama.ai/v2/library/qwen3"
MODEL_PART = ("manifests", "registry.ollama.ai", "library", "qwen3", "4b-instruct-2507-q4_K_M")
MODEL_BYTES = 2497280480
GGUF = "85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9"
RUNTIME_URL = f"https://github.com/ollama/ollama/releases/download/v{CANDIDATE_VERSION}/ollama-windows-amd64.zip"
MODEL_MANIFEST = get_data(__name__, "mia-qwen-manifest.json")
MIB = 1024 ** 2
LIFECYCLE = {"installed", "unchanged", "rolled_back", "failed", "cancelled", "bootstrapped", "bootstrap_restored"}


def _directory(home):
    return checked(Path(home), (".mia", "installation"))


def record_lifecycle(status, commit=None):
    if status not in LIFECYCLE:
        raise ValueError("Unknown installation outcome.")
    directory = _directory(Path.home())
    try:
        directory.mkdir(parents=True, exist_ok=True)
        write_json(checked(directory, ("last-install.json",)), {"outcome": status, "commit": commit}, directory)
    except (OSError, ValueError):
        pass


def lifecycle():
    try:
        with checked(_directory(Path.home()), ("last-install.json",)).open("rb") as f:
            state = json.loads(f.read(4097))
        status, commit = state.get("outcome"), state.get("commit")
        if isinstance(status, str) and status in LIFECYCLE:
            return {"outcome": status, "commit": commit if isinstance(commit, str) and SHA_RE.fullmatch(commit) else None}
    except (OSError, ValueError, AttributeError):
        pass
    return None


def read_requirements(app):
    path = app / MANIFEST
    if not path.is_file():
        return None
    with path.open("rb") as source:
        data = json.loads(source.read(16385))
    expected = {
        "architecture": "amd64", "minimum_build": 17763, "python": "3.12",
        "ollama": {"version": CANDIDATE_VERSION, "url": RUNTIME_URL,
                   "bytes": CANDIDATE_SIZE, "sha256": CANDIDATE_SHA256},
        "model": {"tag": PINNED_TAG, "manifest_sha256": PINNED_DIGEST,
                  "gguf_bytes": MODEL_BYTES, "gguf_sha256": GGUF},
    }
    if (not isinstance(data, dict) or data.get("schema") != 1
            or data.get("application_version") != installed_version(app) or data.get("windows") != expected):
        raise ValueError("The release requires a dependency manifest this installer cannot verify.")
    return expected


def validate_platform():
    if (sys.platform != "win32" or platform.machine().casefold() not in {"amd64", "x86_64"}
            or sys.maxsize <= 2**32 or sys.getwindowsversion().build < 17763
            or sys.version_info[:2] != (3, 12)):
        raise ValueError("MIA requires 64-bit Windows 10 build 17763 or later and 64-bit Python 3.12.")


def model_path(home, mode):
    if mode == "isolated":
        return checked(Path(home), (".mia", "runtime", "pinned-models"))
    return Path(os.environ["OLLAMA_MODELS"]) if os.environ.get("OLLAMA_MODELS") else Path(home) / ".ollama" / "models"


def _files():
    if sha256(MODEL_MANIFEST).hexdigest() != PINNED_DIGEST:
        raise ValueError("The bundled model manifest failed verification.")
    data = json.loads(MODEL_MANIFEST)
    return [(item["digest"].split(":")[1], item["size"]) for item in (data["config"], *data["layers"])]


def _receipt(directory, commit):
    if not SHA_RE.fullmatch(commit):
        raise ValueError("Invalid application checkpoint.")
    return checked(directory, (f"ready-{commit}.json",))


def installation_status(app, home=None):
    """Activation is derived from the installed application's commit, not a global switch."""
    if sys.platform != "win32" or (app / ".git").exists():
        return None, None
    source = load_manifest(app)
    if source is None or MANIFEST not in source["files"]:
        return None, None
    if digest(app / MANIFEST) != source["files"][MANIFEST]:
        raise ValueError("Installed dependency manifest failed source integrity verification.")
    read_requirements(app)
    commit = source["commit"]
    receipt = _receipt(_directory(home or Path.home()), commit)
    if receipt.is_file():
        with receipt.open("rb") as saved:
            data = json.loads(saved.read(16385))
        if (isinstance(data, dict) and data.get("runtime") == CANDIDATE_VERSION and data.get("model") == PINNED_DIGEST
                and data.get("model_mode") in ("standard", "isolated")
                and data.get("speech") in ("existing", "managed")):
            return commit, data
    return commit, None


def bootstrap_updated_app(app, commit, progress, cancel):
    """First launch from a prior updater that knows only the source archive."""
    from mia_update import rollback
    try:
        prepare(app, commit, progress, cancel)
    except Exception:
        with update_lock(app) as control:
            if not rollback(app, control):
                raise RuntimeError("MIA could not finish dependency setup and has no previous application to restore.")
        record_lifecycle("bootstrap_restored", commit)
        raise
    record_lifecycle("bootstrapped", commit)


def _eligible_model_cache(home, files, cancel):
    standard = model_path(home, "standard")
    manifest = checked(standard, MODEL_PART)
    if manifest.is_file():
        try:
            verify_download(manifest, len(MODEL_MANIFEST), PINNED_DIGEST, cancel)
            for checksum, size in files:
                verify_download(checked(standard, ("blobs", "sha256-" + checksum)), size, checksum, cancel)
            return "standard"
        except (ValueError, OSError):
            # Preserve a different or damaged same-name model in the caller's cache.
            return "isolated"
    # Clean installs use a MIA-controlled cache, never mutate another runtime's cache.
    return "isolated"


def _stage_model(cache, files, progress, cancel):
    blobs = checked(cache, ("blobs",))
    blobs.mkdir(parents=True, exist_ok=True)
    for checksum, size in files:
        target = checked(blobs, ("sha256-" + checksum,))
        download(f"{REGISTRY}/blobs/sha256:{checksum}", target, size, checksum,
                 lambda received, total: progress("Downloading pinned Qwen model", received, total), cancel)
    manifest = checked(cache, MODEL_PART)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    scratch = checked(manifest.parent, (manifest.name + ".part",))
    scratch.write_bytes(MODEL_MANIFEST)
    scratch.replace(manifest)


def check_runtime(executable, cache, cancel):
    # A temporary port is used only for preflight. Confirm the spawned
    # executable's listener before accepting any version or model response.
    with socket.socket() as address:
        address.bind(("127.0.0.1", 0))
        port = address.getsockname()[1]
    child = subprocess.Popen([str(executable), "serve"],
        env=dict(os.environ, OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_MODELS=str(cache),
                 OLLAMA_VULKAN="0", OLLAMA_NUM_PARALLEL="1"),
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    close_tree = own_windows_process_tree(child)
    try:
        evidence = EngineEvidence()
        evidence.attach(child.stderr)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and child.poll() is None:
            check_cancel(cancel)
            if evidence.listening(port):
                try:
                    if (_local_json("version", port)["version"] == CANDIDATE_VERSION
                            and installed_digest(_local_json("tags", port)) == PINNED_DIGEST):
                        return
                    raise ValueError("Verified Ollama listener reported the wrong version or model.")
                except (OSError, HTTPException):
                    pass
            time.sleep(.2)
        raise RuntimeError("The verified Ollama runtime could not initialize.")
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if close_tree is not None:
            close_tree()
        child.stderr.close()


def _check_space(path, needed):
    if shutil.disk_usage(path).free < needed:
        raise OSError("Not enough free storage to prepare MIA and its required dependencies.")


def prepare(app, commit, progress, cancel, *, home=None):
    """Prepare a tree whose version and Git contents have already been verified."""
    if sys.platform != "win32" or not (app / MANIFEST).is_file():
        return
    validate_platform()
    read_requirements(app)
    home = Path(home or Path.home())
    directory = _directory(home)
    directory.mkdir(parents=True, exist_ok=True)
    with update_lock(directory):
        check_cancel(cancel)
        progress("Checking existing Ollama runtime, Qwen model and free space")
        files = _files()
        mode = _eligible_model_cache(home, files, cancel)
        cache = model_path(home, mode)
        try:
            executable = verify_candidate(home)
        except FileNotFoundError:
            executable = None
        pending = checked(directory, ("ollama-windows-amd64.zip",))
        part = checked(directory, (pending.name + ".part",))
        reserved = 1024 * MIB  # extraction, speech environment and temporary files
        if executable is None:
            reserved += max(0, CANDIDATE_SIZE - min(CANDIDATE_SIZE, part.stat().st_size if part.exists() else 0))
        if mode == "isolated":
            for checksum, size in files:
                target = checked(cache, ("blobs", "sha256-" + checksum))
                try:
                    verify_download(target, size, checksum, cancel)
                except (ValueError, FileNotFoundError):
                    partial = checked(target.parent, (target.name + ".part",))
                    reserved += max(0, size - min(size, partial.stat().st_size if partial.exists() else 0))
        _check_space(directory, reserved)
        if executable is None:
            download(RUNTIME_URL, pending, CANDIDATE_SIZE, CANDIDATE_SHA256,
                     lambda received, total: progress("Downloading Ollama 0.15.6", received, total), cancel)
            check_cancel(cancel)
            progress("Verifying and installing Ollama 0.15.6")
            install(pending, home=home, version=CANDIDATE_VERSION)
            executable = verify_candidate(home)
            pending.unlink(missing_ok=True)
        if mode == "isolated":
            _stage_model(cache, files, progress, cancel)
        check_cancel(cancel)
        progress("Verifying the MIA-owned CPU runtime and pinned model")
        check_runtime(executable, cache, cancel)
        from mia_start import prepare_installation_speech
        progress("Preparing required speech recognition")
        speech = prepare_installation_speech(app, home, cancel)
        check_cancel(cancel)
        write_json(_receipt(directory, commit), {"runtime": CANDIDATE_VERSION, "model": PINNED_DIGEST,
                   "model_mode": mode, "speech": speech}, directory)
