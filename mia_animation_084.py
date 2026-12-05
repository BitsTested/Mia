"""Checksum-pinned MIA 0.8.4 cartoon atlas; no new runtime dependencies."""
import hashlib
import os
from pathlib import Path
SOURCE = "gym-reconciled-084"
ASSET = Path(__file__).resolve().parent / "assets" / "sprites" / "character" / (SOURCE + ".png")
MASTER = ASSET.with_name("gym-lateral-anime.png")
ATLAS_SHA256 = '9a86870ba709cfedf0fa2e42cacbf24488c7b43695668a47633035676313754e'
MASTER_SHA256 = '2b01895081ab2a11306d653ffa4431bc7bec09e2ca6e017eb0398d3417083655'
SLOTS = {'curls': (64, 65, 66, 67, 68, 69, 70, 71),
 'cycling': (96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107),
 'down': (24, 25, 26, 27, 28, 29, 30, 31, 32, 33),
 'idle': (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11),
 'lateral_raises': (80, 81, 82, 83, 84, 85, 86, 87),
 'left': (44, 45, 46, 47, 48, 49, 50, 51, 52, 53),
 'right': (54, 55, 56, 57, 58, 59, 60, 61, 62, 63),
 'squats': (88, 89, 90, 91, 92, 93, 94, 95),
 'talk0': (12, 18, 19, 20, 21, 23),
 'talk1': (13, 17),
 'talk2': (14, 16, 22),
 'talk3': (15,),
 'triceps': (72, 73, 74, 75, 76, 77, 78, 79),
 'up': (34, 35, 36, 37, 38, 39, 40, 41, 42, 43)}
FRAME_MS = {'idle': 200, 'speaking': 180, 'down': 120, 'up': 120, 'left': 120, 'right': 120, 'curls': 150, 'triceps': 150, 'lateral_raises': 150, 'squats': 150, 'cycling': 100}
CLIP_LENGTHS = {key: len(values) for key, values in SLOTS.items()}
# Speaking's four legacy viseme states retain four pose ticks; map to the selected mouth artwork.
MOTION_LENGTHS = {key: CLIP_LENGTHS[key] for key in ("down", "up", "left", "right", "curls", "triceps", "lateral_raises", "squats", "cycling")}

def load_verified():
    if os.environ.get("MIA_USE_LEGACY_084") == "1":
        return None
    try:
        if hashlib.sha256(MASTER.read_bytes()).hexdigest() != MASTER_SHA256:
            return None
        data = ASSET.read_bytes()
        if hashlib.sha256(data).hexdigest() == ATLAS_SHA256 and data[:8] == b"\x89PNG\r\n\x1a\n":
            return data
    except OSError:
        pass
    return None

def position(clip, index):
    values = SLOTS.get(clip)
    if values is None or type(index) is not int or index < 0:
        return None
    return values[index % len(values)]

def valid_state(outfit, clip, index):
    if outfit != "gym" or clip not in SLOTS or type(index) is not int:
        return False
    length = 4 if clip.startswith("talk") else CLIP_LENGTHS[clip]
    return 0 <= index < length
