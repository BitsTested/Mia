"""Validate a separate diagnostic directory before importing any MIA source."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter

ROOT = Path(__file__).absolute().parent
LIB = ROOT/"lib"
HOME = ROOT/"test-data"
PIN = "@INVENTORY@"


def local(path):
    if not path.is_absolute() or path.drive.startswith("\\\\"):
        raise ValueError("Local paths required")
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024
                or stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
            raise ValueError("Links are not allowed")
    return path


def verify(root, pin):
    local(root)
    if root.name != "MIA-096-Hardware":
        raise ValueError("Use the original folder name")
    for parent in (root, *root.parents):
        if (parent.name.casefold() in {".mia", ".ollama", "project mia"} or
                (parent/"mia_desktop.pyw").exists() or (parent/"MIA-VERSION.txt").exists()):
            raise ValueError("Extract the kit outside the MIA installation")
    raw = local(root/"inventory.json").read_bytes()
    if sha256(raw).hexdigest() != pin:
        raise ValueError("Inventory mismatch")
    files = json.loads(raw)
    members = set()
    for item in root.iterdir():
        local(item)
        if item.name in {"inventory.json", "launch.py", "test-data", "reports"}:
            continue
        if item.is_dir():
            for p in item.rglob("*"):
                local(p)
                if p.is_file():
                    members.add(p.relative_to(root).as_posix())
        else:
            members.add(item.name)
    if members != files["sha256"].keys():
        raise ValueError("Directory contents changed")
    for name, expected in files["sha256"].items():
        if sha256((root/name).read_bytes()).hexdigest() != expected:
            raise ValueError("File failed verification")
    return files["commit"]


def isolate(home, pin):
    """Never adopt an existing home or follow a link into an owner cache."""
    local(home)
    marker = home/"hardware.id"
    if not home.exists():
        home.mkdir()
        marker.write_text(pin, encoding="ascii")
    elif local(marker).read_text(encoding="ascii") != pin:
        raise ValueError("Use a new empty extraction")
    storage_bytes = 0
    for directory, folders, files in os.walk(home, onerror=raise_error):
        for name in folders + files:
            p = Path(directory)/name
            info = p.lstat()
            if stat.S_ISREG(info.st_mode):
                storage_bytes += info.st_size
            cache = home/".mia"/"speech-models"
            if (stat.S_ISLNK(info.st_mode) and p.is_relative_to(cache)
                    and p.is_file() and p.resolve(strict=True).is_relative_to(cache)
                    and p.resolve().parent.name == "blobs"):
                continue
            if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024
                    or stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
                raise ValueError("Unexpected link in diagnostic storage")
    for key in tuple(os.environ):
        if key.startswith(("MIA_", "OLLAMA_", "PIP_", "HF_", "HUGGINGFACE_", "PYTHON")):
            del os.environ[key]
    temp = home/"tmp"
    temp.mkdir(exist_ok=True)
    os.environ.update(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home/"AppData/Roaming"),
                      LOCALAPPDATA=str(home/"AppData/Local"), HF_HOME=str(home/"hf"),
                      TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp), PIP_CONFIG_FILE=os.devnull,
                      PIP_NO_CACHE_DIR="1", PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONNOUSERSITE="1",
                      PYTHONDONTWRITEBYTECODE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_SYMLINKS_WARNING="1",
                      HF_HUB_DISABLE_SYMLINKS="1")
    for key in ("LOCALAPPDATA", "APPDATA"):
        Path(os.environ[key]).mkdir(parents=True, exist_ok=True)
    if Path.home() != home:
        raise ValueError("Synthetic home unavailable")
    os.chdir(home)
    return storage_bytes


def raise_error(error):
    raise error


def guard_setup_memory(source, ci):
    from mia_acceleration import GIB, memory_headroom
    from meters import memory, Report
    reading = memory()
    if (memory_headroom(reading) or 0) < 2 * GIB:
        report = Report(source, ci)
        report.add("setup", memory_denied=True, **reading)
        report.save(ROOT/"reports")
        print("Memory reserve too low. A local measurement was saved in reports.", flush=True)
        raise MemoryError


def prepare(ci, source):
    import mia_installation as setup
    import mia_rc_migrate as native
    from mia_dependency_download import download
    from mia_start import environment_python, installation_voice_dir, prepare_installation_speech

    setup.validate_platform()
    if not setup.read_requirements(LIB):
        raise ValueError("Missing dependency manifest")
    python = environment_python(installation_voice_dir(HOME, "managed"))
    ready = HOME/"prepared"
    if ready.is_file():
        if not python.is_file() or ready.read_text() != PIN:
            raise ValueError("Extract a clean diagnostic folder")
        return python
    if not ci:
        from tkinter.messagebox import askokcancel
        if not askokcancel("Prepare a separate MIA 0.9.6 hardware check?",
                "Proceed only with Director approval. Close normal MIA first.\n\n"
                "Download private copies of Qwen, the CPU engine, Whisper and Dora dependencies "
                "to the test folder? Allow 7 GiB free. Future checks work offline. "
                "No microphone access during setup."):
            return None
    guard_setup_memory(source, ci)
    cancel = Event()
    setup._check_space(HOME, 7 * 1024**3)
    print("Preparing private Qwen copy. Keep this window open.", flush=True)
    setup._stage_model(setup.model_path(HOME, "isolated"), setup._files(),
                       lambda *_: None, cancel)
    archive = HOME/native.ARCHIVE
    download(native.URL, archive, native.ARCHIVE_BYTES, native.ARCHIVE_SHA256, lambda *_: None, cancel)
    if not (HOME/"bin").exists():
        with TemporaryDirectory(dir=HOME) as temp:
            stage = Path(temp)/"bin"
            native._extract(archive, stage, cancel)
            stage.rename(HOME/"bin")
    native._verify_bundle(HOME/"bin"/native.SERVER)
    print("Preparing speech recognition and the approved Dora voice.", flush=True)
    guard_setup_memory(source, ci)
    if prepare_installation_speech(LIB, HOME, cancel) != "managed":
        raise ValueError("Unexpected speech interpreter")
    from mia_neural_voice import prepare as install_voice, ready as voice_ready
    guard_setup_memory(source, ci)
    install_voice("Dora", lambda s: print(s, flush=True))
    if not voice_ready("Dora"):
        raise ValueError("Dora setup failed")
    ready.write_text(PIN, encoding="ascii")
    return python


def offline(event, args):
    if event == "socket.connect" and (not isinstance(args[1], tuple) or
                                      args[1][0] not in ("127.0.0.1", "::1")):
        raise PermissionError("Local loopback only")


def main():
    launch_start = perf_counter()
    if sys.platform != "win32" or not sys.flags.isolated or not sys.flags.dont_write_bytecode:
        raise ValueError("Use the included Windows launcher")
    source = verify(ROOT, PIN)
    ci = (os.getenv("GITHUB_ACTIONS") == "true" and os.getenv("DEVICE_LAB_MODE") == "hosted"
          and os.getenv("GITHUB_REPOSITORY") == "BitsTested/Mia" and
          os.getenv("GITHUB_REF") == "refs/heads/mia/096-overnight-recovery")
    if os.getenv("GITHUB_ACTIONS") == "true" and not ci:
        raise ValueError("Unexpected test runner")
    storage = isolate(HOME, PIN)
    sys.path[:0] = [str(LIB), str(ROOT)]
    if len(sys.argv) == 5 and sys.argv[1] == "--panel" and (HOME/"prepared").read_text() == PIN:
        sys.addaudithook(offline)
        os.environ.update(HF_HUB_OFFLINE="1", PIP_NO_INDEX="1")
        from panel import run
        run(ROOT, source, ci, float(sys.argv[2]), float(sys.argv[3]), sys.argv[4] == "initial", storage)
        return
    if sys.argv[1:]:
        raise ValueError("Open the launcher without parameters")
    from mia_update import desktop_lock
    with desktop_lock():
        origin = "reuse" if (HOME/"prepared").exists() else "initial"
        python = prepare(ci, source)
        if python is not None:
            subprocess.run([python, "-I", "-B", ROOT/"launch.py", "--panel",
                            str(launch_start), str(perf_counter()), origin], check=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            raise
        print("Could not run the isolated check (" + type(error).__name__ + "). "
              "Close other copies, verify free space and use a fresh extraction.", flush=True)
        sys.exit(1)
