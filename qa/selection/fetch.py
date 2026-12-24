"""Provision a verified research fixture into a disposable directory. No installer."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from qa.architecture.backend_pair import sha

HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE / "weights.json").read_bytes())


def verify(model, path):
    pin = PINS[model]
    if path.stat().st_size != pin["bytes"] or sha(path) != pin["sha256"]:
        raise ValueError(f"Artifact mismatch for {model}")
    with path.open("rb") as f:
        if f.read(4) != b"GGUF":
            raise ValueError("Not GGUF")
    return path


def acquire(model, directory):
    pin = PINS[model]
    dest = directory / (model + ".gguf")
    if dest.exists():
        return verify(model, dest)
    if shutil.disk_usage(directory).free < pin["bytes"] + (512 << 20):
        raise OSError("Insufficient disposable storage")
    tmp = dest.with_suffix(".part")
    with tmp.open("xb") as data:
        subprocess.run(["curl","--proto","=https","--proto-redir","=https","--retry","2",
                        "--max-time","300","--max-filesize",str(pin["bytes"]),"-fsSL",
                        pin["url"]], stdout=data, check=True)
    verify(model, tmp).rename(dest)
    return dest


if __name__ == "__main__":
    acquire(sys.argv[1],Path(sys.argv[2]))
