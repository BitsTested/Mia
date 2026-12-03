"""Bake the 84-frame MIA body and aligned equipment into separate pixel layers."""

import argparse
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mia_atlas_cleanup import clean_atlas
from mia_character import COLUMNS, GBA_ASSET, GBA_FRAMES, GBA_SHA256, HEIGHT, WIDTH
from build_pose_qa import clean_alpha, paint_gen3_actor, save_animation
from mia_pixel_portraits import composite_portrait


SIZE = (WIDTH, HEIGHT)
PAPER = "#2a2234"
INK = "#f2e5e7"
METAL_DARK = "#32223f"
METAL_MID = "#7b5987"
METAL_LIGHT = "#d6a5c5"
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def font(size):
    return ImageFont.truetype(str(FONT), size) if FONT.is_file() else ImageFont.load_default(size=size)


def approved_atlas():
    source = GBA_ASSET.read_bytes()
    if sha256(source).hexdigest() != GBA_SHA256:
        raise ValueError("Use the approved illustrated atlas for color and portraits")
    cleaned, _ = clean_atlas(source, WIDTH, HEIGHT, range(len(GBA_FRAMES)))
    return Image.open(BytesIO(cleaned))


def frame_rectangle(index):
    row, col = divmod(index, COLUMNS)
    return col * WIDTH, row * HEIGHT, WIDTH, HEIGHT


def palette_body(path, source, approved, info, clip):
    with Image.open(path) as render:
        raster = render.convert("RGBA").resize(SIZE, Image.Resampling.LANCZOS)
    raster.putalpha(clean_alpha(raster))
    sprite = paint_gen3_actor(raster)
    sprite = composite_portrait(sprite, source, info["crown"], info["neck"], clip)
    indexed = sprite.convert("RGB").quantize(palette=approved, dither=Image.Dither.NONE).convert("RGBA")
    indexed.putalpha(clean_alpha(sprite))
    return indexed


def weighted_plate(draw, x, y, radius):
    draw.ellipse((x - radius + 1, y - radius, x + radius - 1, y + radius),
                 fill=METAL_MID, outline=METAL_DARK)
    draw.arc((x - radius + 2, y - radius + 1, x + radius - 2, y + radius - 1),
             100, 270, fill=METAL_LIGHT)
    draw.point((x, y), fill=METAL_DARK)


def equipment_layer(anchors):
    layer = Image.new("RGBA", SIZE)
    if not anchors:
        return layer
    draw = ImageDraw.Draw(layer)
    kind = anchors["kind"]
    grips = [(round(x), round(y)) for x, y in anchors["grips"]]
    if kind == "dumbbells":
        for x, y in grips:
            spread = min(9, x - 6, WIDTH - 7 - x)
            draw.line((x - spread, y, x + spread, y), fill=METAL_DARK, width=3)
            draw.line((x - spread, y - 1, x + spread, y - 1), fill=METAL_LIGHT)
            weighted_plate(draw, x - spread, y, 5)
            weighted_plate(draw, x + spread, y, 5)
    elif kind == "barbell":
        (lx, ly), (rx, ry) = sorted(grips)
        lx, rx = max(9, lx - 9), min(WIDTH - 10, rx + 9)
        draw.line((lx, ly, rx, ry), fill=METAL_DARK, width=3)
        draw.line((lx, ly - 1, rx, ry - 1), fill=METAL_LIGHT)
        for x, y in ((lx, ly), (rx, ry)):
            weighted_plate(draw, x, y, 8)
    elif kind == "stationary_bike":
        sx, sy = map(round, anchors["seat"])
        ax, ay = map(round, anchors["axle"])
        hx, hy = map(round, (sum(point[axis] for point in grips) / len(grips) for axis in (0, 1)))
        floor = HEIGHT - 10
        tail = min(sx, ax) - 12
        nose = min(WIDTH - 6, max(ax + 19, hx + 3))
        for points in (((tail, floor), (ax, ay), (hx, hy)),
                       ((sx, sy), (ax, ay), (nose, floor))):
            draw.line(points, fill=METAL_DARK, width=5)
            draw.line(points, fill=METAL_MID, width=2)
        draw.line((tail - 4, floor, nose, floor), fill=METAL_DARK, width=5)
        draw.line((tail - 4, floor - 1, nose, floor - 1), fill=METAL_MID)
        flywheel = round(ax + (hx - ax) * .28)
        draw.ellipse((flywheel - 12, ay - 12, flywheel + 12, ay + 12),
                     fill="#4b3c58", outline=METAL_DARK)
        draw.ellipse((flywheel - 8, ay - 8, flywheel + 8, ay + 8), outline=METAL_MID)
        draw.arc((flywheel - 10, ay - 10, flywheel + 10, ay + 10), 155, 324, fill=METAL_LIGHT)
        draw.line((ax, ay, flywheel, ay), fill=METAL_MID, width=4)
        draw.line((sx - 7, sy, sx + 6, sy), fill=METAL_MID, width=3)
        draw.line(tuple(grips), fill=METAL_LIGHT, width=2)
        for px, py in anchors["pedals"]:
            draw.line((ax, ay, round(px), round(py)), fill=METAL_MID, width=2)
            draw.line((round(px) - 3, round(py), round(px) + 3, round(py)), fill=METAL_LIGHT, width=2)
    else:
        raise ValueError(f"Unknown equipment {kind}")
    return layer


def proof_sheet(output, clips, heading="MIA / GEN 3-INSPIRED BODY STUDY"):
    width, height = 96 + COLUMNS * WIDTH + 16, 43 + len(clips) * (HEIGHT + 8)
    sheet = Image.new("RGBA", (width, height), PAPER)
    title = ImageDraw.Draw(sheet)
    title.text((15, 12), heading, fill=INK, font=font(19))
    for row, (clip, frames) in enumerate(clips.items()):
        y = 43 + row * (HEIGHT + 8)
        title.text((15, y + 14), clip.replace("_", " ").replace("stationary ", ""), fill=INK, font=font(12))
        for column, frame in enumerate(frames):
            sheet.alpha_composite(frame, (96 + column * WIDTH, y))
        title.line((15, y + HEIGHT, width - 14, y + HEIGHT), fill="#4d3d50")
    sheet.convert("RGB").save(output / "review-84.png")


def proof_motion(output, clips):
    sequence = []
    for phase in range(24):
        board = Image.new("RGBA", (7 * WIDTH, 2 * (HEIGHT + 21)), PAPER)
        labels = ImageDraw.Draw(board)
        for index, (clip, frames) in enumerate(clips.items()):
            row, column = divmod(index, 7)
            x, y = column * WIDTH, row * (HEIGHT + 21)
            labels.text((x + 8, y + 3), clip.replace("_", " ").replace("stationary ", ""),
                        fill=INK, font=font(12))
            board.alpha_composite(frames[phase % len(frames)], (x, y + 19))
        sequence.append(board.convert("RGB"))
    save_animation(output / "body-motion-review.gif", sequence, [120] * len(sequence))


def build(source, output):
    data = json.loads((source / "body-source.json").read_text())
    frames = data["frames"]
    if [(frame["clip"], frame["step"]) for frame in frames] != list(GBA_FRAMES):
        raise ValueError("The full source needs all 84 slots in the exact approved order")
    rows = (len(frames) + COLUMNS - 1) // COLUMNS
    bodies = Image.new("RGBA", (WIDTH * COLUMNS, HEIGHT * rows))
    props = Image.new("RGBA", bodies.size)
    clips = defaultdict(list)
    with approved_atlas() as approved:
        source_atlas = approved.convert("RGBA")
        for frame in frames:
            x, y, width, height = frame_rectangle(frame["index"])
            donor = source_atlas.crop((x, y, x + width, y + height))
            info = data["poses"][frame["pose"]]
            body = palette_body(source / f"{frame['pose']}.png", donor, approved, info, frame["clip"])
            bounds = body.getchannel("A").getbbox()
            if bounds is None or min(bounds[0], bounds[1], WIDTH - bounds[2], HEIGHT - bounds[3]) < 1:
                raise ValueError(f"Clipped or empty final sprite {frame['index']}: {bounds}")
            gear = equipment_layer(info["equipment"])
            bodies.paste(body, (x, y))
            props.paste(gear, (x, y))
            frame["body_bounds_xyxy"] = bounds
            frame["equipment_bounds_xyxy"] = gear.getchannel("A").getbbox()
            frame["rectangle_xywh"] = (x, y, width, height)
            combined = gear.copy()
            combined.alpha_composite(body)
            clips[frame["clip"]].append(combined)
    data.update({"status": "reference candidate", "cell_size": SIZE, "approved_sha256": GBA_SHA256})
    output.mkdir(parents=True, exist_ok=True)
    bodies.save(output / "body-84.png")
    props.save(output / "equipment-84.png")
    proof_sheet(output, clips)
    proof_motion(output, clips)
    (output / "atlas-manifest.json").write_text(json.dumps(data, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.source, args.output)


if __name__ == "__main__":
    main()
