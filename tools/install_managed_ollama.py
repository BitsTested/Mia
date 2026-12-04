"""Stage the pinned Windows x64 Ollama runtime from a local vendor ZIP."""

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from mia_update import checked, digest, update_lock


VERSION = "0.12.11"
ARCHIVE_SIZE = 1_934_442_294
ARCHIVE_SHA256 = "eaae7d713d221caca1b958e11972bcaca9a06b06faa830e8de168d8de831ffa7"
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


def stage_runtime(source, stage):
    info = os.fstat(source.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_size != ARCHIVE_SIZE:
        raise ValueError("Expected the Ollama 0.12.11 Windows x64 vendor ZIP.")
    sha = hashlib.sha256()
    for block in iter(lambda: source.read(1024 * 1024), b""):
        sha.update(block)
    if sha.hexdigest() != ARCHIVE_SHA256:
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
            files[entry.filename] = digest(destination)
    receipt = {"version": VERSION, "archive_sha256": ARCHIVE_SHA256, "files": files}
    (stage / "runtime-inventory.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def install(archive, *, home):
    """Publish a complete runtime without replacing any existing installation."""
    archive = Path(archive)
    if not archive.is_file():
        raise ValueError("Select a local Ollama vendor ZIP.")
    root = checked(Path(home), (".mia", "runtime"))
    root.mkdir(parents=True, exist_ok=True)
    with update_lock(root):
        destination = checked(root, ("ollama",))
        if destination.exists():
            raise FileExistsError("A managed Ollama path already exists. It was left intact.")
        with archive.open("rb") as source, tempfile.TemporaryDirectory(prefix="stage-", dir=root) as scratch:
            stage = Path(scratch) / "ollama"
            stage.mkdir()
            stage_runtime(source, stage)
            # Same volume, so discovery sees the complete directory in one step.
            # Windows rename also refuses a destination created by another process.
            stage.rename(destination)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Local Ollama 0.12.11 Windows x64 vendor ZIP")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.exit(1, "This runtime importer targets Windows x64.\n")
    try:
        destination = install(args.archive, home=Path.home())
    except (OSError, ValueError, BadZipFile, RuntimeError) as error:
        parser.exit(1, f"Ollama was not installed. {error}\n")
    print(f"Staged Ollama {VERSION} at {destination}. Open MIA to check local AI readiness.")


if __name__ == "__main__":
    main()
