"""Build one Windows review installer from an exact verified application projection."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.build_application_archive import build

PYTHON = "67b5635e80ea51072b87941312d00ec8927c4db9ba18938f7ad2d27b328b95fb"
PYTHON_BYTES = 26_964_224


def checksum(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def build_setup(source, output, python, go):
    if python.stat().st_size != PYTHON_BYTES or checksum(python) != PYTHON:
        raise ValueError("The upstream Python 3.12.10 x64 installer differs from the pinned review input.")
    output.mkdir(parents=True, exist_ok=True)
    report = build(source, output)
    with tempfile.TemporaryDirectory(prefix="mia-setup-build-") as scratch:
        scratch = Path(scratch)
        payload = scratch / "payload"
        payload.mkdir()
        with ZipFile(output / "application.zip") as archive, ZipFile(
            payload / "launcher.zip", "w", ZIP_DEFLATED
        ) as launcher:
            root = "Mia-" + report["projection_commit"] + "/"
            version = archive.read(root + "MIA-VERSION.txt").decode("ascii").strip()
            for path in archive.namelist():
                name = path.removeprefix(root)
                if ("/" not in name and (name.endswith((".py", ".pyw")) or name == "mia-qwen-manifest.json")
                        or name.startswith("tools/") and name.endswith(".py")):
                    launcher.writestr(name, archive.read(path))
            launcher.writestr("tools/__init__.py", "")
            launcher.writestr("__main__.py", "from mia_clean_install import main\nraise SystemExit(main())\n")
        receipt = {key: report[key] for key in ("source", "projection_commit", "projection_tree",
                   "archive_bytes", "archive_sha256", "expanded_bytes")}
        receipt.update(version=version, python_sha256=PYTHON, python_bytes=PYTHON_BYTES,
                       python_url="https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe",
                       setup_sha256=checksum(payload / "launcher.zip"))
        (payload / "installation-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="ascii")
        shutil.copy2(payload / "installation-receipt.json", output / "installation-receipt.json")
        shutil.copy2(output / "application.zip", payload / "application.zip")
        shutil.copy2(python, payload / "python-setup.exe")
        shutil.copy2(ROOT / "tools/windows-setup/main.go", scratch / "main.go")
        executable = output / "MIA-0.9.2-1E-F.6-Review-Setup.exe"
        subprocess.run([str(go), "build", "-trimpath", "-ldflags=-H=windowsgui -buildid=",
                        "-o", str(executable.resolve()), "main.go"], cwd=scratch,
                       env=dict(os.environ, GOOS="windows", GOARCH="amd64", CGO_ENABLED="0"), check=True)
        with executable.open("rb") as source:
            assert source.read(2) == b"MZ"
        receipt.update(installer_sha256=checksum(executable), installer_bytes=executable.stat().st_size)
        (output / "review-delivery.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="ascii")
        shutil.copy2(payload / "launcher.zip", output / "launcher.zip")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("output", type=Path)
    p.add_argument("python", type=Path)
    p.add_argument("go", type=Path)
    args = p.parse_args()
    build_setup(args.source, args.output, args.python, args.go)
