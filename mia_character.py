"""Offline artwork catalog shared by desktop renderers and the sheet builder."""
from pathlib import Path

ART = Path(__file__).resolve().parent / "assets" / "sprites" / "character"
WIDTH, HEIGHT, COLUMNS = 112, 176, 8
DIRECTIONS = ("down", "left", "right", "up")
ACTIVITIES = ("jogging", "squats", "stationary_cycling", "cycling", "curls", "triceps", "lateral_raises")
THINKING = (*DIRECTIONS, *ACTIVITIES)
ROUTINES = ("enter", "remove_outer", "remove_lower", "shower_controls", "private",
            "dry", "put_on_lower", "shirt", "adjust", "exit")
CLIPS = {"idle": 4, **{f"talk{i}": 4 for i in range(4)},
         **dict.fromkeys(DIRECTIONS, 6), **dict.fromkeys(ACTIVITIES, 8),
         **dict.fromkeys(ROUTINES, 6), "private": 8}
FRAMES = tuple((clip, frame) for clip, length in CLIPS.items() for frame in range(length))
FRAME_INDEX = {key: index for index, key in enumerate(FRAMES)}
ROWS = (len(FRAMES) + COLUMNS - 1) // COLUMNS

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
