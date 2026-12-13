"""Stage an approved Windows x64 Ollama runtime from a local vendor ZIP."""

import argparse
import hashlib
import json
import os
import shutil
import stat
import struct
import sys
import tempfile
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from mia_update import checked, digest, update_lock


VERSION = "0.12.11"
CANDIDATE_VERSION = "0.15.6"
ARCHIVE_SIZE = 1_934_442_294
ARCHIVE_SHA256 = "eaae7d713d221caca1b958e11972bcaca9a06b06faa830e8de168d8de831ffa7"
CANDIDATE_SIZE = 2_058_847_382
CANDIDATE_SHA256 = "f19fc8fab537746f96c38cbc6ee989980ce6dbd6c2d731563c496d0b899cbabb"
RUNTIME_FILES = {
    "ollama.exe",
    "lib/ollama/ggml-base.dll",
    "lib/ollama/ggml-cpu-alderlake.dll",
    "lib/ollama/ggml-cpu-haswell.dll",
    "lib/ollama/ggml-cpu-icelake.dll",
    "lib/ollama/ggml-cpu-sandybridge.dll",
    "lib/ollama/ggml-cpu-skylakex.dll",
    "lib/ollama/ggml-cpu-sse42.dll",
    "lib/ollama/ggml-cpu-x64.dll",
    "lib/ollama/vulkan/ggml-vulkan.dll",
    "lib/ollama/vulkan/vulkan-1.dll",
}


def archive_identity(version):
    if version == VERSION:
        return ARCHIVE_SIZE, ARCHIVE_SHA256, "ollama"
    if version == CANDIDATE_VERSION:
        return CANDIDATE_SIZE, CANDIDATE_SHA256, "ollama-" + CANDIDATE_VERSION
    raise ValueError("Unsupported Ollama runtime version.")


def verify_x64(path):
    with path.open("rb") as binary:
        header = binary.read(64)
        if len(header) == 64 and header.startswith(b"MZ"):
            binary.seek(struct.unpack_from("<I", header, 60)[0])
            if binary.read(6) == b"PE\0\0\x64\x86":
                return
    raise ValueError("Expected a Windows x64 Ollama executable or library.")


def stage_runtime(source, stage, version=VERSION):
    size, checksum, _ = archive_identity(version)
    info = os.fstat(source.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_size != size:
        raise ValueError(f"Expected the Ollama {version} Windows x64 vendor ZIP.")
    sha = hashlib.sha256()
    for block in iter(lambda: source.read(1024 * 1024), b""):
        sha.update(block)
    if sha.hexdigest() != checksum:
        raise ValueError("The Ollama ZIP failed the pinned SHA-256 check.")
    source.seek(0)
    files = {}
    with ZipFile(source) as archive:
        entries = [entry for entry in archive.infolist() if entry.filename in RUNTIME_FILES]
        names = {entry.filename for entry in entries}
        if names != RUNTIME_FILES or len(entries) != len(names):
            raise ValueError("The Ollama ZIP has missing or duplicate runtime files.")
        for entry in entries:
            if (entry.orig_filename != entry.filename or entry.file_size <= 0
                    or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError("Invalid Ollama runtime file in ZIP.")
            destination = stage / entry.filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as data, destination.open("xb") as out:
                shutil.copyfileobj(data, out, length=1024 * 1024)
            if version == CANDIDATE_VERSION:
                verify_x64(destination)
            files[entry.filename] = digest(destination)
    receipt = {"version": version, "archive_sha256": checksum, "files": files}
    (stage / "runtime-inventory.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def verify_candidate(home):
    """Recheck the staged files and refuse unexpected or linked files before launch."""
    _, checksum, directory = archive_identity(CANDIDATE_VERSION)
    root = checked(Path(home), (".mia", "runtime", directory))
    receipt_path = checked(root, ("runtime-inventory.json",))
    with receipt_path.open("rb") as source:
        receipt = json.loads(source.read(16385))
    files = receipt.get("files") if isinstance(receipt, dict) else None
    if (not isinstance(files, dict) or files.keys() != RUNTIME_FILES
            or receipt.get("version") != CANDIDATE_VERSION or receipt.get("archive_sha256") != checksum):
        raise ValueError("Candidate runtime receipt could not be verified.")
    allowed = set(RUNTIME_FILES) | {"runtime-inventory.json"}
    for directory, dirs, names in os.walk(root):
        parent = Path(directory).relative_to(root)
        for name in dirs + names:
            path = parent / name
            checked(root, path.parts)
            if name in names and path.as_posix() not in allowed:
                raise ValueError("Unexpected file in the candidate runtime.")
    for name, checksum in files.items():
        path = checked(root, Path(name).parts)
        if digest(path) != checksum:
            raise ValueError("Candidate runtime file failed SHA-256 verification.")
        verify_x64(path)
    return root / "ollama.exe"


def install(archive, *, home, version=VERSION):
    """Publish a complete runtime without replacing any existing installation."""
    archive = Path(archive)
    if not archive.is_file():
        raise ValueError("Select a local Ollama vendor ZIP.")
    root = checked(Path(home), (".mia", "runtime"))
    root.mkdir(parents=True, exist_ok=True)
    with update_lock(root):
        _, _, directory = archive_identity(version)
        destination = checked(root, (directory,))
        if destination.exists():
            raise FileExistsError("A managed Ollama path already exists. It was left intact.")
        with archive.open("rb") as source, tempfile.TemporaryDirectory(prefix="stage-", dir=root) as scratch:
            stage = Path(scratch) / "ollama"
            stage.mkdir()
            stage_runtime(source, stage, version)
            # Same volume, so discovery sees the complete directory in one step.
            # Windows rename also refuses a destination created by another process.
            stage.rename(destination)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Local Ollama Windows x64 vendor ZIP")
    parser.add_argument("--version", choices=(VERSION, CANDIDATE_VERSION), default=VERSION)
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.exit(1, "This runtime importer targets Windows x64.\n")
    try:
        destination = install(args.archive, home=Path.home(), version=args.version)
    except (OSError, ValueError, BadZipFile, RuntimeError) as error:
        parser.exit(1, f"Ollama was not installed. {error}\n")
    print(f"Staged Ollama {args.version} at {destination}.")


if __name__ == "__main__":
    main()
