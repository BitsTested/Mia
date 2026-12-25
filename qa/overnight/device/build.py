"""Prepare an undistributed, deterministic fixed-task Windows diagnostic."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FOLDER = "MIA-096-Hardware"
SUPPORT = {"MIA-VERSION.txt", "mia-qwen-manifest.json", "requirements-voice.txt",
           "mia-dependencies.json", "tools/install_managed_ollama.py"}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def build(destination, source="HEAD"):
    """Use only versioned application blobs. No profiles, runtime binaries or wheel cache."""
    commit = git("rev-parse", "--verify", source + "^{commit}").decode().strip()
    files = {}
    for name in git("ls-tree", "-r", "--name-only", commit).decode().splitlines():
        if name in SUPPORT or name.startswith("assets/") or (
                name.startswith("mia_") and name.endswith(".py") and "/" not in name):
            files["lib/" + name] = git("show", commit + ":" + name)
    if files["lib/MIA-VERSION.txt"].strip() != b"0.9.6":
        raise ValueError("Wrong diagnostic version")
    if any("lib/"+member not in files for member in SUPPORT):
        raise ValueError("Missing supporting files")
    for item in ("meters.py", "panel.py", "vulkan.py", "Start Hardware Check.cmd", "READ-ME.txt"):
        data = (HERE / item).read_bytes().replace(b"\r\n", b"\n")
        files[item] = data.replace(b"\n", b"\r\n") if item.endswith(".cmd") else data
    hashes = {path: sha256(data).hexdigest() for path, data in sorted(files.items())}
    manifest = json.dumps(dict(commit=commit, sha256=hashes), sort_keys=True).encode("ascii")
    files["inventory.json"] = manifest
    template = (HERE/"launch.py").read_bytes().replace(b"\r\n", b"\n")
    if template.count(b"@INVENTORY@") != 1:
        raise ValueError("Inventory template error")
    files["launch.py"] = template.replace(b"@INVENTORY@", sha256(manifest).hexdigest().encode())
    destination.mkdir(parents=True, exist_ok=True)
    bundle = destination / (FOLDER + ".zip")
    with ZipFile(bundle, "x") as out:
        for name, data in sorted(files.items()):
            entry = ZipInfo(FOLDER + "/" + name, (2026, 12, 24, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            out.writestr(entry, data)
    with ZipFile(bundle) as archive:
        if archive.testzip() or len(archive.infolist()) != len(files) or any(
                archive.read(FOLDER + "/" + n) != b for n,b in files.items()):
            raise ValueError("Archive verification failed")
    report = dict(source=commit, harness=git("rev-parse", "HEAD").decode().strip(),
                  sha256=sha256(bundle.read_bytes()).hexdigest(), bytes=bundle.stat().st_size,
                  files=len(files), crc_and_bytes_verified=True)
    (destination / "archive.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
    return bundle


if __name__ == "__main__":
    print(build(Path(sys.argv[1]).resolve(), *sys.argv[2:]))
