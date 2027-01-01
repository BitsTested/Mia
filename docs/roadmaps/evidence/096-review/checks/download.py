"""Verify the downloaded Windows kit against the artifact inventory and local rebuild.

Usage: python download.py DOWNLOADED.zip LOCAL_KIT_DIRECTORY
Both inputs are read-only. Nothing from the input is executed.
"""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

def require(test, label):
    if not test:
        raise ValueError(label)

def digest(data):
    return hashlib.sha256(data).hexdigest()

root = Path(__file__).resolve().parents[1]
inventory = json.loads((root / 'ci/art-51260448978.json').read_bytes())
entry, = (a for a in inventory if a["id"] == 17631094818)
local = Path(sys.argv[2])
source = Path(sys.argv[1]).read_bytes()
require(len(source) == entry['size_in_bytes'], "Outer size")
require("sha256:" + digest(source) == entry['digest'], "Outer digest")
names = {"MIA-0.9.5.zip", "application.zip", "legacy-bridge.zip", "acceptance.json",
         "Start-Controlled-Update.cmd", "controlled_update.py", "sitecustomize.py", "READ-ME-ALLY.md"}
results = []
with zipfile.ZipFile(io.BytesIO(source)) as bundle:
    require(sorted(bundle.namelist()) == sorted(names), "Unexpected members")
    require(bundle.testzip() is None, "ZIP CRC")
    manifest = json.loads(bundle.read("acceptance.json"))
    require(manifest == json.loads((root / 'kit-linux/acceptance.json').read_bytes()), "Receipt")
    for name in sorted(names):
        data = bundle.read(name)
        rebuilt = (local / name).read_bytes()
        record = dict(name=name, sha256=digest(data), size=len(data), comparison="byte-identical")
        if name.endswith(".zip"):
            require(data == rebuilt, name)
            key = {"application.zip": "archive_sha256", "MIA-0.9.5.zip": "baseline_sha256",
                   "legacy-bridge.zip": "bridge_zip_sha256"}[name]
            require(digest(data) == manifest[key], key)
            with zipfile.ZipFile(io.BytesIO(data)) as inner:
                require(inner.testzip() is None, name)
                record["verified_members"] = len(inner.namelist())
        elif data != rebuilt:
            require(data.replace(b"\r\n", b"\n") == rebuilt, name)
            record["comparison"] = "Windows CRLF only"
        results.append(record)
print(json.dumps(dict(artifact=entry['id'], source=manifest["source"], size=len(source),
                      sha256=digest(source), members=results), indent=2))
