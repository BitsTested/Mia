"""Verified walking additions. Original frames come from their approved atlas."""
import hashlib
import json

import mia_animation_084 as original
from mia_character import DIRECTIONS, WIDTH, HEIGHT

SOURCE = "gym-walk-steady-arm"
ASSET = original.ASSET.with_name(SOURCE + ".png")
INDEX = ASSET.with_suffix(".json")
INDEX_SHA256 = "ef4c5b45d2d3f5276a300b09ebea375d767803f2f6e64300b69533a255d6f948"


def verified_index():
    try:
        index = INDEX.read_bytes()
        if hashlib.sha256(index).hexdigest() != INDEX_SHA256:
            return None
        report = json.loads(index)
        if report["cell_dimensions"] != [WIDTH,HEIGHT] or sorted(report["clips"]) != sorted(DIRECTIONS):
            return None
        return report
    except (OSError, TypeError, KeyError, ValueError):
        return None


def valid_state(outfit, clip, index):
    if outfit != "gym" or clip not in DIRECTIONS or type(index) is not int:
        return False
    report = verified_index()
    return report is not None and 0 <= index < len(report["clips"][clip]["frames"])


def load_verified(base):
    if base is None or hashlib.sha256(base).hexdigest() != original.ATLAS_SHA256:
        return None
    report = verified_index()
    if report is None:
        return None
    try:
        data = ASSET.read_bytes()
        if hashlib.sha256(data).hexdigest() != report["atlas_sha256"]:
            return None
        return data, report["clips"]
    except (OSError, TypeError, KeyError, ValueError):
        return None
