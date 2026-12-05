"""Offline artwork catalog shared by desktop renderers and the sheet builder."""
from pathlib import Path

ART = Path(__file__).resolve().parent / "assets" / "sprites" / "character"
BATHROOM_ASSET = ART / "bathroom.png"
WIDTH, HEIGHT, COLUMNS = 112, 176, 8
DIRECTIONS = ("down", "left", "right", "up")
ACTIVITIES = ("jogging", "squats", "stationary_cycling", "cycling", "curls", "triceps", "lateral_raises")
THINKING = (*DIRECTIONS, *ACTIVITIES)
ROUTINES = ("enter", "remove_outer", "remove_lower", "shower_controls", "private",
            "dry", "put_on_lower", "shirt", "adjust", "exit")
COVERED_TRANSITIONS = frozenset(("remove_outer", "remove_lower", "put_on_lower", "shirt", "adjust"))
CLIPS = {"idle": 4, **{f"talk{i}": 4 for i in range(4)},
         **dict.fromkeys(DIRECTIONS, 6), **dict.fromkeys(ACTIVITIES, 8),
         **dict.fromkeys(ROUTINES, 6), "private": 8}
REGISTERED_CLIPS = CLIPS | dict.fromkeys(DIRECTIONS, 12)
FRAMES = tuple((clip, frame) for clip, length in CLIPS.items() for frame in range(length))
FRAME_INDEX = {key: index for index, key in enumerate(FRAMES)}
ROWS = (len(FRAMES) + COLUMNS - 1) // COLUMNS

# Artist-authored default gym appearance. Keep legacy clips for actions not yet redrawn.
GBA_CLIPS = ("idle", "talk0", "talk1", "talk2", "talk3", "down", "up", "left",
             "right", "curls", "squats", "stationary_cycling", "jogging", "lateral_raises")
GBA_FRAMES = tuple((clip, frame) for clip in GBA_CLIPS for frame in range(CLIPS[clip]))
GBA_INDEX = {key: index for index, key in enumerate(GBA_FRAMES)}
GBA_ROWS = (len(GBA_FRAMES) + COLUMNS - 1) // COLUMNS
GBA_ASSET = ART / "gym-gba.png"
GBA_SHA256 = "586811aa458606113941c3fdd10dc1d22069e2835a0c21c8b776e0e62637857c"
GBA_RUNTIME_ASSET = ART / "gym-runtime.png"
GBA_RUNTIME_SHA256 = "2b2a315224191ee0c37edba699abed95f6a1232b7a6003347466bdadf8aa8342"
GBA_REGISTERED_ASSET = ART / "gym-registered.png"
GBA_REGISTERED_SHA256 = "b0e2d6cb8d1d6ed2964f12e02f423f08f1315ff482bd3b1c286b696030149cef"
GBA_REGISTERED_FRAMES = tuple((clip, frame) for clip in GBA_CLIPS
                              for frame in range(REGISTERED_CLIPS[clip]))
GBA_REGISTERED_INDEX = {key: index for index, key in enumerate(GBA_REGISTERED_FRAMES)}
GBA_REGISTERED_ROWS = (len(GBA_REGISTERED_FRAMES) + COLUMNS - 1) // COLUMNS
EXERCISE_ASSET = ART / "gym-exercises.png"
EXERCISE_SHA256 = "05c727218e73a33ac6f245dd13093ec05b9be9fc34eb912973b42a0c5973494b"
EXERCISE_REVIEW_ASSET = ART / "gym-registered-exercises.png"
EXERCISE_REVIEW_SHA256 = "8760aa85b51ff2cfcd727dda3c87151caa36169e26c9f3d9a6570c9b8853b117"
EXERCISE_CLIPS = ("triceps", "curls", "lateral_raises", "squats", "stationary_cycling", "cycling")
EXERCISE_FRAMES = tuple((clip, i) for clip in EXERCISE_CLIPS for i in range(CLIPS[clip]))
EXERCISE_INDEX = {key: index for index, key in enumerate(EXERCISE_FRAMES)}

# Owner approved the reconciled arm-training sheet on 2026-12-04.
# Keep all legacy exercise artwork for audit; select only the verified new pack.
APPROVED_ARM_CLIPS = ("curls", "triceps", "lateral_raises")
ARM_INDEX = {(clip, frame): row * COLUMNS + frame
             for row, clip in enumerate(APPROVED_ARM_CLIPS) for frame in range(CLIPS[clip])}
ARM_ASSET = ART / "gym-arm-approved.png"
ARM_SHA256 = "7d786c172754a04c934fb7fa8179056c2bd956e80986ab28b1ead0405b8f6ef0"
# Owner-approved, height-reconciled side walks. The exact review PNG is immutable.
SIDE_CLIPS = ("left", "right")
SIDE_COLUMNS = 12
SIDE_ASSET = ART / "gym-side-approved.png"
SIDE_SHA256 = "2c5c8965270f5f1920b2a90d4e91fc0667e4e2c07baff2b8d8fef30c2fab422a"
SIDE_INDEX = {(clip, i): row * SIDE_COLUMNS + i
              for row, clip in enumerate(SIDE_CLIPS) for i in range(REGISTERED_CLIPS[clip])}

def approved_side_data():
    import hashlib
    try:
        data = SIDE_ASSET.read_bytes()
        if (data[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
                and hashlib.sha256(data).hexdigest() == SIDE_SHA256
                and int.from_bytes(data[16:20], "big") == WIDTH * SIDE_COLUMNS
                and int.from_bytes(data[20:24], "big") == HEIGHT * len(SIDE_CLIPS)
                and data[24:26] == bytes((8, 6))):
            return data
    except OSError:
        pass
    return None

APPROVED_EXERCISES = ("squats", "cycling")
QUARANTINED_ACTIVITIES = frozenset(ACTIVITIES).difference(APPROVED_ARM_CLIPS, APPROVED_EXERCISES)

def approved_arm_data():
    import hashlib
    try:
        data = ARM_ASSET.read_bytes()
        if (data[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
                and hashlib.sha256(data).hexdigest() == ARM_SHA256
                and int.from_bytes(data[16:20], "big") == WIDTH * COLUMNS
                and int.from_bytes(data[20:24], "big") == HEIGHT * len(APPROVED_ARM_CLIPS)
                and data[25] == 6):
            return data
    except OSError:
        pass
    return None

def automatic_activities(outfit, upgraded=True, arm_approved=False, *, verified_exercises=False):
    # Match the visual reconciliation branch: keep the illustrated gym walks,
    # otherwise stay in the selected outfit's idle pose.
    if outfit == "gym" and upgraded:
        return DIRECTIONS + (APPROVED_ARM_CLIPS if arm_approved else ()) + (APPROVED_EXERCISES if verified_exercises else ())
    return ("idle",)


def frame_source(outfit, clip, index, upgraded=True, arm_approved=False, *, exercises=False):
    if arm_approved and outfit == "gym" and (clip, index) in ARM_INDEX:
        return "gym-arm-approved", ARM_INDEX[clip, index]
    if exercises and outfit == "gym" and (clip, index) in EXERCISE_INDEX:
        return "gym-exercises", EXERCISE_INDEX[clip, index]
    if upgraded and outfit == "gym" and (clip, index) in GBA_INDEX:
        return "gym-gba", GBA_INDEX[clip, index]
    return outfit, FRAME_INDEX[clip, index]

# Each design has English and Spanish names and separately drawn garment geometry.
OUTFITS = {
    "gym": ("gym", "Black training set", "conjunto negro de gimnasio"),
    "gym-jacket": ("gym", "Purple sports jacket", "chaqueta deportiva morada"),
    "gym-teal": ("gym", "Teal training set", "conjunto deportivo turquesa"),
    "business": ("business", "Charcoal suit", "traje gris carbón"),
    "business-navy": ("business", "Navy blazer", "blazer azul marino"),
    "business-skirt": ("business", "Blouse and skirt", "blusa y falda"),
    "casual": ("casual", "T-shirt and jeans", "camiseta y vaqueros"),
    "casual-hoodie": ("casual", "Hoodie and joggers", "sudadera y pantalón deportivo"),
    "casual-dress": ("casual", "Day dress", "vestido casual"),
    "sleep": ("sleep", "Lavender pajamas", "pijama lila"),
    "sleep-robe": ("sleep", "Quilted robe", "bata acolchada"),
    "sleep-set": ("sleep", "Cotton sleep set", "pijama de algodón"),
    "layer-bike": ("layers", "Tank and bike shorts", "camiseta sin mangas y mallas cortas"),
    "layer-thermal": ("layers", "Thermal base set", "conjunto térmico"),
    "layer-cotton": ("layers", "Cotton base set", "conjunto interior de algodón"),
}


def sheet_path(outfit):
    return ART / (outfit + ".png")


def shipped_outfits():
    return tuple(outfit for outfit in OUTFITS if sheet_path(outfit).is_file())

# 0.8.1 visual acceptance: only the original illustrated gym outfit.
APPROVED_OUTFITS = frozenset(("gym",))
WARDROBE_TRANSITIONS_ENABLED = False

def enabled_outfits():
    return tuple(outfit for outfit in shipped_outfits() if outfit in APPROVED_OUTFITS)
