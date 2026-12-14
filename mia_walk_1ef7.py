"""Optional pose-aware additions. Original frames always come from their approved atlas."""
import hashlib
import json

import mia_animation_084 as original
from mia_character import DIRECTIONS, WIDTH, HEIGHT

SOURCE = "gym-walk-targeted"
ASSET = original.ASSET.with_name(SOURCE + ".png")
INDEX = ASSET.with_suffix(".json")
INDEX_SHA256 = "0ddb7cddb2ecb8c27ff5bbb15bc52558d838ee58032b745744f12c1895adde62"


def load_verified(base):
    if base is None or hashlib.sha256(base).hexdigest() != original.ATLAS_SHA256:
        return None
    try:
        index = INDEX.read_bytes()
        if hashlib.sha256(index).hexdigest() != INDEX_SHA256:
            return None
        report = json.loads(index)
        data = ASSET.read_bytes()
        if hashlib.sha256(data).hexdigest() != report["atlas_sha256"]:
            return None
        if report["cell_dimensions"] != [WIDTH,HEIGHT] or sorted(report["clips"]) != sorted(DIRECTIONS):
            return None
        return data, report["clips"]
    except (OSError, TypeError, KeyError, ValueError):
        return None
