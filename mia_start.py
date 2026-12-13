"""Single-entry Windows startup: prepare voice if needed, then start MIA."""
import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VOICE_ENV = Path.home() / ".mia" / "voice-venv"
MODEL = "qwen3:4b-instruct-2507-q4_K_M"

def run(args, *, quiet=False, timeout=None, env=None):
    kwargs = {"cwd": ROOT, "timeout": timeout, "env": env}
    if quiet:
        kwargs.update(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        return subprocess.run([str(a) for a in args], **kwargs).returncode
    except (OSError, subprocess.TimeoutExpired):
        return 1

def environment_python(directory):
    return directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

def approve(prompt):
    try:
        return input(prompt + " [Y/N]: ").strip().casefold() in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        return False

def prepare_voice(*, directory=VOICE_ENV, base_python=None, ask=approve, app=None, execute=None):
    app = ROOT if app is None else app
    execute = run if execute is None else execute
    directory = Path(directory)
    base = str(base_python or sys.executable)
    python = environment_python(directory)
    requirements = app / "requirements-voice.txt"
    fingerprint = hashlib.sha256(requirements.read_bytes()).hexdigest()
    marker = directory / ".mia-voice-requirements"
    if python.is_file():
        try:
            same_requirements = marker.read_text(encoding="ascii").strip() == fingerprint
        except OSError:
            same_requirements = False
        status = execute([python, app / "mia_voice.py", "--check"], quiet=True, timeout=60)
        if status == 0 and same_requirements:
            print("Voice ready (offline).")
            return str(python), True
        # Existing manually installed voice setup can be reused, without a redundant download.
        if status == 0 and not marker.exists():
            marker.write_text(fingerprint, encoding="ascii")
            return str(python), True
    else:
        status = None
        same_requirements = False
    print("MIA can install her local speech recognition and supporting packages.")
    if not ask("Prepare or repair MIA voice now? Internet is needed only for missing components"):
        return base, False
    if not python.is_file():
        if execute([base, "-m", "venv", directory], timeout=180) != 0 or not python.is_file():
            print("Voice environment could not be created. Typed mode remains available.")
            return base, False
    if status != 3 or not same_requirements:
        if execute([python, "-m", "pip", "install", "-r", requirements], timeout=900) != 0:
            print("Voice dependency installation failed. Typed mode remains available.")
            return base, False
    if execute([python, app / "mia_voice.py", "--check"], quiet=True, timeout=60) != 0:
        if execute([python, app / "mia_voice.py", "--prepare"], timeout=900) != 0:
            print("Voice model setup failed. Typed mode remains available.")
            return base, False
    if execute([python, app / "mia_voice.py", "--check"], quiet=True, timeout=60) != 0:
        print("Voice readiness check failed. Typed mode remains available.")
        return base, False
    marker.write_text(fingerprint, encoding="ascii")
    print("Voice installed and ready. No microphone recording has occurred.")
    return str(python), True

def installation_voice_dir(home, mode):
    from mia_update import checked
    return checked(home, (".mia", "voice-venv" if mode == "existing" else "voice-venv-092"))

def prepare_installation_speech(app, home, cancel):
    from mia_dependency_download import check_cancel
    from mia_gpu import own_windows_process_tree

    def execute(args, *, quiet=False, timeout):
        check_cancel(cancel)
        proc = subprocess.Popen([str(a) for a in args], cwd=app,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        close_tree = own_windows_process_tree(proc)
        try:
            deadline = time.monotonic() + timeout
            while proc.poll() is None and time.monotonic() < deadline:
                cancel.wait(.2)
                check_cancel(cancel)
            return proc.returncode if proc.returncode is not None else 1
        finally:
            if close_tree is not None:
                close_tree()
            if proc.poll() is None:
                proc.kill()
                proc.wait()

    existing = installation_voice_dir(home, "existing")
    python = environment_python(existing)
    compatible = python.is_file() and execute([python, "-c", "import sys; sys.exit(sys.version_info[:2] != (3, 12))"], timeout=10) == 0
    if compatible and execute([python, app / "mia_voice.py", "--check"], timeout=60) == 0:
        return "existing"
    managed = installation_voice_dir(home, "managed")
    _, ready = prepare_voice(directory=managed, base_python=sys._base_executable,
                             ask=lambda _: True, app=app, execute=execute)
    if not ready:
        raise RuntimeError("Required speech recognition could not be prepared and verified.")
    return "managed"

def main():
    if not (3,10) <= sys.version_info[:2] <= (3,13):
        print("Install 64-bit Python 3.12 (supported 3.10–3.13).")
        return 1
    if sys.maxsize <= 2**32:
        print("MIA voice requires 64-bit Python.")
        return 1
    try:
        python, voice_ready = prepare_voice()
    except (OSError, ValueError) as exc:
        print("Voice setup unavailable:", exc)
        python, voice_ready = sys.executable, False
    if "--voice-only" in sys.argv[1:]:
        return 0 if voice_ready else 1
    ollama = shutil.which("ollama")
    env = dict(os.environ, OLLAMA_HOST="127.0.0.1:11434")
    intelligent = False
    owned_server = None
    try:
        if ollama:
            if run([ollama, "list"], quiet=True, timeout=10, env=env) != 0:
                print("Starting local Ollama server...")
                try:
                    owned_server = subprocess.Popen([ollama, "serve"], cwd=ROOT, env=env,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    for _ in range(15):
                        if run([ollama, "list"], quiet=True, timeout=3, env=env) == 0:
                            break
                        if owned_server.poll() is not None:
                            break
                        time.sleep(1)
                except OSError:
                    owned_server = None
            if run([ollama, "list"], quiet=True, timeout=10, env=env) == 0:
                intelligent = run([ollama, "show", MODEL], quiet=True, timeout=15, env=env) == 0
                if not intelligent and approve("Download MIA's initial local language model (about 2.5 GB)?"):
                    intelligent = run([ollama, "pull", MODEL], timeout=1800, env=env) == 0
            else:
                print("Ollama server unavailable. Starting limited offline mode.")
        else:
            print("Ollama not found. Install Ollama and reopen MIA for neural conversation.")
        args = [python, ROOT / "mia_cognition.py"]
        if intelligent:
            args.append("--intelligent")
        if voice_ready:
            args.append("--voice-ready")
        print("Starting MIA: " + ("neural language" if intelligent else "limited rule-based") +
              (" + voice" if voice_ready else " + typed input"))
        return run(args, env=env)
    finally:
        if owned_server is not None and owned_server.poll() is None:
            owned_server.terminate()
            try:
                owned_server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                owned_server.kill()

if __name__ == "__main__":
    raise SystemExit(main())
