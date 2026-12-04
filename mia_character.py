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
GBA_RUNTIME_ASSET = ART / "gym-runtime.png"
GBA_RUNTIME_SHA256 = "2b2a315224191ee0c37edba699abed95f6a1232b7a6003347466bdadf8aa8342"

# Separate artwork for the gym exercises under visual review. Jogging keeps
# its already reconciled cells in the illustrated runtime atlas.
EXERCISE_CLIPS = ("triceps", "curls", "lateral_raises", "squats", "stationary_cycling", "cycling")
EXERCISE_FRAMES = tuple((clip, i) for clip in EXERCISE_CLIPS for i in range(CLIPS[clip]))
EXERCISE_INDEX = {key: index for index, key in enumerate(EXERCISE_FRAMES)}
EXERCISE_ASSET = ART / "gym-exercises.png"
EXERCISE_SHA256 = "c85c79d3714d843a2126690d0bcfd193ab6418479800e47c2e3e3b349dceb998"

# Owner's visual reconciliation: hardware feedback rejected the cycling art,
# and the remaining exercises have not passed a new visual acceptance review.
# Geometry or atlas integrity is not artistic approval. Keep the source assets
# for QA but do not select them during normal conversation.
QUARANTINED_ACTIVITIES = frozenset(ACTIVITIES)

def automatic_activities(outfit, upgraded=True):
    # Keep the existing artist-authored directional gym animation. Do not
    # switch the user's outfit just to access that artwork. Other outfits
    # use their own idle pose until their walking art is visually reconciled.
    if outfit == "gym" and upgraded:
        return DIRECTIONS
    return ("idle",)


def frame_source(outfit, clip, index, upgraded=True, exercises=False):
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
