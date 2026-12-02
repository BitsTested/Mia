"""Build a versioned, portable voice-model pack from the tested local cache.
Does not include user data, recordings, Python environments, or dependencies.
"""
import hashlib
import json
from pathlib import Path
import shutil
from mia_neural_voice import ASSETS, PACKAGES, BASE, ready

PACK_VERSION="1"
def digest(path):
    with path.open("rb") as stream:
        h=hashlib.sha256()
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def build(destination):
    destination=Path(destination)
    if destination.exists():
        raise FileExistsError("Use an empty output path for the voice pack.")
    for name in ASSETS:
        if not ready(name):
            raise RuntimeError(name+" must pass local synthesis preparation first.")
    destination.mkdir(parents=True)
    files={}
    for voice,assets in ASSETS.items():
        for name,url in assets:
            src=BASE/name
            target=destination/name
            shutil.copyfile(src,target)
            files[name]={"voice":voice,"source":url,"bytes":target.stat().st_size,"sha256":digest(target)}
    manifest={"format":PACK_VERSION,"engines":PACKAGES,"files":files}
    (destination/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(manifest,indent=2),flush=True)
    return manifest

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    build(parser.parse_args().output)
