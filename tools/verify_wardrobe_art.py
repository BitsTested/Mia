"""Verify the actual selective wardrobe build against the original atlases.

Build-time only (Pillow); no dependency is introduced in the installed app.
"""
import sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_character import OUTFITS, CLIPS, FRAMES, WIDTH, HEIGHT, COLUMNS, FRAME_INDEX, sheet_path
from tools.build_character_art import (WARDROBE_REBUILD_CLIPS, action, wardrobe_layers,
                                        frame_for, load_faces, BASE, TOPS, BOTTOMS)

def cell(sheet, clip, i):
    n = FRAME_INDEX[clip, i]
    x, y = n % COLUMNS * WIDTH, n // COLUMNS * HEIGHT
    return sheet.crop((x, y, x + WIDTH, y + HEIGHT))

def main(original):
    heads = load_faces()
    changed = 0
    preserved = 0
    for outfit in OUTFITS:
        with Image.open(original / (outfit + ".png")) as src, Image.open(sheet_path(outfit)) as dst:
            before, after = src.convert("RGBA"), dst.convert("RGBA")
        for clip, i in FRAMES:
            actual = cell(after, clip, i)
            if clip in WARDROBE_REBUILD_CLIPS:
                assert actual.tobytes() == frame_for(heads, outfit, clip, i).tobytes(), (outfit, clip, i)
                changed += actual.tobytes() != cell(before, clip, i).tobytes()
            else:
                assert actual.tobytes() == cell(before, clip, i).tobytes(), (outfit, clip, i, "unrelated art modified")
                preserved += 1
        dry = [cell(after, "dry", i).tobytes() for i in range(CLIPS["dry"])]
        assert len(set(dry)) == CLIPS["dry"], (outfit, "dry frames repeated")
        walk = {cell(after, "down", i).tobytes() for i in range(CLIPS["down"])}
        assert set(dry).isdisjoint(walk), (outfit, "walk frames reused")
        assert wardrobe_layers(outfit, "remove_lower", 5) == (BASE, BASE)
        assert wardrobe_layers(outfit, "put_on_lower", 0) == (BASE, BASE)
        assert wardrobe_layers(outfit, "shirt", 5) == (TOPS[outfit], BOTTOMS[outfit])
        if TOPS[outfit][3] in ("dress", "robe"):
            assert all(wardrobe_layers(outfit, "put_on_lower", i) == (BASE, BASE)
                       for i in range(CLIPS["put_on_lower"]))
    assert len({action("dry", i).arms for i in range(CLIPS["dry"])}) == CLIPS["dry"]
    assert len({action("dry", i).legs for i in range(CLIPS["dry"])}) == 1
    assert changed > 0
    print(f"Wardrobe candidate: {changed} changed cells, {preserved} unrelated cells preserved; all 15 outfits checked.")

if __name__ == "__main__":
    main(Path(sys.argv[1]))
