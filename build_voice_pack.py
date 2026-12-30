"""Build a versioned, portable voice-model pack from the tested local cache.
Does not include user data, recordings, Python environments, or dependencies.
"""
import json
from pathlib import Path
import shutil
from mia_neural_voice import ASSETS, ASSET_INTEGRITY, PACKAGES, BASE, ready, asset_matches, VOICE_PACK_VERSION

PACK_VERSION="1"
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
            if not asset_matches(target, name):
                raise ValueError(f"Copied voice asset failed its integrity check: {name}")
            size, digest = ASSET_INTEGRITY[name]
            files[name]={"voice":voice,"source":url,"bytes":size,"sha256":digest}
    manifest={"format":PACK_VERSION,"version":VOICE_PACK_VERSION,"engines":PACKAGES,"files":files}
    (destination/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(manifest,indent=2),flush=True)
    return manifest

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    build(parser.parse_args().output)
