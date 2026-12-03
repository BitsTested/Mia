"""Pack MIA's native pixel redraws in the original illustrated atlas order."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from build_gba_body_review import (
    COLUMNS, GBA_FRAMES, GBA_SHA256, HEIGHT, ROOT, WIDTH,
    approved_atlas, frame_rectangle, proof_motion, proof_sheet,
)
from mia_drawn_conversation import draw_conversation
from mia_drawn_exercises import draw_exercise
from mia_drawn_walk import draw_walk


OUTPUT = ROOT / "assets/reference/mia-baseline/anatomy-boards/drawn-2d/atlas"
DIRECTIONS = ("down", "up", "left", "right")


def draw_frame(source, clip, phase):
    if clip == "idle" or clip.startswith("talk"):
        return draw_conversation(source, clip, phase)
    if clip in DIRECTIONS:
        return draw_walk(source, clip, phase)
    return draw_exercise(source, clip, phase)


def review_profiles(path, indexed_frames):
    profiles = (
        ("Front", 20), ("Three-quarter", 0), ("Left profile", 32),
        ("Right profile", 38), ("Rear", 26),
    )
    paper = "#282330"
    ink = "#eedbe4"
    factor = 2
    cell_w, cell_h = WIDTH * factor, HEIGHT * factor
    plate = Image.new("RGBA", (cell_w * len(profiles) + 36, cell_h + 101), paper)
    text = ImageDraw.Draw(plate)
    text.text((18, 12), "MIA / NATIVE PIXEL PROFILES", fill=ink,
              font_size=24)
    for col, (title, index) in enumerate(profiles):
        x = 18 + col * cell_w
        plate.alpha_composite(indexed_frames[index].resize((cell_w, cell_h), Image.Resampling.NEAREST), (x, 47))
        text.text((x + cell_w // 2, cell_h + 67), title, fill=ink, anchor="mt", font_size=17)
    plate.convert("RGB").save(path)


def draw_gym_overlay(body):
    """Paint a registered tank and training shorts for the native neutral pose."""
    layer = Image.new("RGBA", body.size)
    paint = ImageDraw.Draw(layer)
    ink, shadow, base, light = ("#211727", "#373046", "#584264", "#866691")

    # Tank straps, neckline, chest planes and hem.
    paint.polygon(((54, 48), (58, 50), (59, 54), (64, 57), (72, 60), (76, 58),
                   (77, 53), (79, 55), (81, 61), (82, 67), (79, 72), (75, 76),
                   (72, 79), (57, 78), (53, 72), (52, 67), (50, 62), (52, 54)),
                  fill=base, outline=ink)
    paint.polygon(((54, 53), (57, 56), (63, 61), (71, 63), (68, 66), (60, 65), (55, 62)),
                  fill=light)
    paint.polygon(((77, 61), (81, 63), (79, 69), (76, 70), (73, 68)), fill=light)
    paint.polygon(((52, 64), (55, 67), (61, 70), (72, 71), (79, 68), (77, 74),
                   (72, 77), (57, 76), (54, 72)), fill=shadow)
    paint.line(((56, 74), (60, 76), (70, 76), (75, 73)), fill="#65506e")

    # High waist, paired short legs and the inset center seam.
    paint.polygon(((53, 76), (61, 79), (72, 80), (76, 77), (79, 86), (82, 96),
                   (83, 106), (80, 109), (67, 112), (64, 107), (61, 110),
                   (47, 110), (43, 107), (44, 97), (48, 88)),
                  fill=base, outline=ink)
    paint.polygon(((53, 78), (63, 81), (73, 82), (76, 80), (78, 85),
                   (68, 87), (55, 84), (50, 83)), fill=shadow)
    paint.polygon(((49, 89), (54, 89), (56, 98), (54, 107), (47, 107), (46, 102)),
                  fill=light)
    paint.polygon(((73, 87), (77, 86), (80, 97), (81, 105), (75, 107), (73, 98)),
                  fill=light)
    paint.polygon(((61, 87), (66, 90), (69, 102), (67, 110), (64, 106),
                   (61, 109), (56, 108), (59, 101)), fill=shadow)
    paint.line(((49, 93), (47, 101), (48, 107)), fill="#b591b3")
    paint.line(((78, 90), (80, 100), (80, 106)), fill="#a981a0")
    paint.line(((47, 108), (57, 108)), fill="#a482a5")
    paint.line(((68, 109), (79, 107)), fill="#947398")

    alpha = layer.getchannel("A")
    # The bent hand sits in front of the hip seam.
    ImageDraw.Draw(alpha).polygon(((43, 82), (49, 80), (53, 78), (56, 78), (60, 81),
                                   (60, 85), (57, 89), (53, 91), (47, 89), (43, 87)), fill=0)
    layer.putalpha(ImageChops.multiply(alpha, body.getchannel("A")))
    return layer


def review_outfit(output, body):
    layer = draw_gym_overlay(body)
    dressed = body.copy()
    dressed.alpha_composite(layer)
    layer.save(output / "mia-gym-outfit-layer.png")
    dressed.save(output / "mia-gym-dressed.png")
    plate = Image.new("RGBA", (708, 433), "#282330")
    draw = ImageDraw.Draw(plate)
    draw.text((16, 14), "MIA / WARDROBE LAYERS", font_size=24, fill="#eedbe4")
    for column, (name, art) in enumerate((("Body base", body), ("Gym outfit", layer), ("Dressed sprite", dressed))):
        x = 17 + column * WIDTH * 2
        plate.alpha_composite(art.resize((WIDTH * 2, HEIGHT * 2), Image.Resampling.NEAREST), (x, 48))
        draw.text((x + WIDTH, 407), name, anchor="mt", fill="#eedbe4", font_size=16)
    plate.convert("RGB").save(output / "mia-wardrobe-proof.png")


FORM_LINES = {
    0: (
        ((54, 48), (60, 47), (68, 50), (74, 54)),
        ((51, 58), (55, 65), (61, 70), (67, 71), (72, 69)),
        ((75, 55), (80, 63), (78, 68), (74, 70)),
        ((52, 73), (54, 80), (51, 86)),
        ((75, 73), (74, 81), (75, 86)),
        ((49, 91), (54, 96), (60, 103), (62, 111), (60, 115)),
        ((74, 88), (68, 94), (65, 102), (62, 111), (66, 116)),
        ((49, 107), (46, 117), (42, 128), (39, 140)),
        ((73, 107), (70, 119), (67, 128), (67, 137)),
    ),
    26: (
        ((39, 97), (43, 93), (50, 92), (56, 93)),
        ((55, 94), (62, 93), (70, 97), (73, 103)),
        ((56, 94), (56, 103), (56, 110), (53, 114)),
        ((41, 109), (46, 113), (51, 112)),
        ((61, 112), (66, 114), (71, 110)),
        ((47, 118), (46, 128), (43, 138)),
        ((65, 117), (65, 129), (64, 139)),
    ),
}


def contour_study(sprite, lines):
    alpha = sprite.getchannel("A")
    edge = ImageChops.subtract(alpha, alpha.filter(ImageFilter.MinFilter(3)))
    study = Image.new("RGBA", sprite.size, "#ddc5b6")
    study.putalpha(alpha)
    outline = Image.new("RGBA", sprite.size, "#4e3749")
    outline.putalpha(edge)
    study.alpha_composite(outline)
    construction = Image.new("RGBA", sprite.size)
    pen = ImageDraw.Draw(construction)
    for stroke in lines:
        pen.line(stroke, fill="#936a72")
    construction.putalpha(ImageChops.multiply(construction.getchannel("A"), alpha))
    study.alpha_composite(construction)
    return study


def review_form(output, indexed_frames):
    plate = Image.new("RGBA", (760, 826), "#282330")
    labels = ImageDraw.Draw(plate)
    labels.text((20, 14), "MIA / FORM AND SHADING", font_size=23, fill="#eedbe4")
    for column, name in enumerate(("Contour study", "Light and shadow", "Finished pixels")):
        labels.text((20 + column * 244, 50), name, font_size=17, fill="#d6becf")
    for row, index in enumerate(FORM_LINES):
        sprite = indexed_frames[index]
        values = ImageOps.grayscale(sprite.convert("RGB")).convert("RGBA")
        values.putalpha(sprite.getchannel("A"))
        for column, frame in enumerate((contour_study(sprite, FORM_LINES[index]), values, sprite)):
            frame = frame.resize((WIDTH * 2, HEIGHT * 2), Image.Resampling.NEAREST)
            plate.alpha_composite(frame, (20 + column * 244, 72 + row * 366))
    labels.text((20, 805), "Three-quarter and rear views from the native motion drawings",
                font_size=15, fill="#d6becf")
    plate.convert("RGB").save(output / "mia-form-study.png")


def build(output):
    count = len(GBA_FRAMES)
    atlas = Image.new("RGBA", (COLUMNS * WIDTH, (count + COLUMNS - 1) // COLUMNS * HEIGHT))
    clips = defaultdict(list)
    records = []
    rendered = []
    with approved_atlas() as indexed:
        source_art = indexed.convert("RGBA")
    for index, (clip, phase) in enumerate(GBA_FRAMES):
        x, y, width, height = frame_rectangle(index)
        donor = source_art.crop((x, y, x + width, y + height))
        frame = draw_frame(donor.copy(), clip, phase)
        if frame.mode != "RGBA" or frame.size != (WIDTH, HEIGHT):
            raise ValueError(f"Expected a native RGBA cell for {clip} frame {phase}")
        bounds = frame.getchannel("A").getbbox()
        if bounds is None or frame.tobytes() == donor.tobytes():
            raise ValueError(f"Missing pixel redraw for {clip} frame {phase}")
        atlas.paste(frame, (x, y))
        rendered.append(frame)
        clips[clip].append(frame)
        records.append({"index": index, "clip": clip, "step": phase, "cell_xywh": (x, y, width, height),
                        "bounds_xyxy": bounds, "rgba_sha256": sha256(frame.tobytes()).hexdigest()})
    output.mkdir(parents=True, exist_ok=True)
    atlas.save(output / "mia-native-84.png")
    proof_sheet(output, clips, heading="MIA / DRAWN PIXEL MOTION")
    proof_motion(output, clips)
    review_profiles(output / "mia-native-profiles.png", rendered)
    review_outfit(output, rendered[0])
    review_form(output, rendered)
    (output / "atlas-manifest.json").write_text(json.dumps({
        "status": "art review",
        "approved_sprite_sha256": GBA_SHA256,
        "artwork": "Original 2D sprite pixels with native anatomical contour and color-cluster redraws",
        "cell_size": (WIDTH, HEIGHT),
        "frames": records,
    }, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    build(args.output)


if __name__ == "__main__":
    main()
