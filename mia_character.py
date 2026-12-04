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
CYCLING_ASSET = ART / "gym-cycling.png"
CYCLING_SHA256 = "d76514d739ff942b161f7af93223a24139e83292ff2103d12d1ef63856012fdc"

# Only upgraded gym exercise clips are eligible for autonomous thinking.
# Other outfits retain their own walking art instead of changing clothes or
# displaying unfinished procedural exercise art without an explicit request.
def automatic_activities(outfit, upgraded=True):
    if outfit == "gym" and upgraded:
        return tuple(clip for clip in THINKING if clip in GBA_CLIPS)
    return DIRECTIONS


def frame_source(outfit, clip, index, upgraded=True, cycling=False):
    if cycling and outfit == "gym" and clip == "cycling":
        return "gym-cycling", index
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
