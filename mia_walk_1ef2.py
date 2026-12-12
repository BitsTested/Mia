"""Opt-in additive walking atlas. Original approved art and dimensions remain untouched.
No Pillow/OpenCV requirement on the installed application. The candidate atlas
is generated offline and verified against the exact original source.
"""
import hashlib
import json
import os
import struct
from pathlib import Path
import mia_animation_084 as original
from mia_character import WIDTH, HEIGHT, COLUMNS, DIRECTIONS

SOURCE="gym-walk-1ef2"
ASSET=original.ASSET.with_name(SOURCE+".png")
MANIFEST=ASSET.with_suffix(".json")
MOTION_LENGTHS={d:2*original.MOTION_LENGTHS[d] for d in DIRECTIONS}
SLOTS={d:tuple(range(i*20,(i+1)*20)) for i,d in enumerate(DIRECTIONS)}
FRAME_MS={d:original.FRAME_MS[d]//2 for d in DIRECTIONS}

def load_verified(base):
    if os.environ.get("MIA_WALK_INTERPOLATED")!="1" or not base:
        return None
    try:
        if hashlib.sha256(base).hexdigest()!=original.ATLAS_SHA256:
            return None
        report=json.loads(MANIFEST.read_text(encoding="utf8"))
        data=ASSET.read_bytes()
        if (report["base_sha256"]!=original.ATLAS_SHA256 or
                report["atlas_sha256"]!=hashlib.sha256(data).hexdigest() or
                report["original_cells_preserved"]!=40 or report["frame_count"]!=80 or
                report["dimensions"]!=[COLUMNS*WIDTH,10*HEIGHT] or
                data[:8]!=b"\x89PNG\r\n\x1a\n" or
                struct.unpack(">II",data[16:24])!=(COLUMNS*WIDTH,10*HEIGHT)):
            return None
        return data
    except (OSError,ValueError,TypeError,KeyError,struct.error):
        return None

def position(clip,index):
    if clip not in SLOTS or type(index) is not int or not 0<=index<MOTION_LENGTHS[clip]:
        return None
    return SLOTS[clip][index]

def valid_state(outfit,clip,index):
    return outfit=="gym" and position(clip,index) is not None
