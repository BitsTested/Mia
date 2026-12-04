"""Rebuild the development runtime atlas from the approved illustrated cells."""

import argparse
import hashlib
from io import BytesIO
from math import cos, radians, sin
from pathlib import Path
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_atlas_cleanup import clean_atlas
from mia_character import CLIPS, COLUMNS, GBA_ASSET, GBA_FRAMES, GBA_SHA256, HEIGHT, WIDTH


def rectangle(slot):
    row, column = divmod(slot, COLUMNS)
    left, top = column * WIDTH, row * HEIGHT
    return left, top, left + WIDTH, top + HEIGHT


def approved_frames():
    data = GBA_ASSET.read_bytes()
    if hashlib.sha256(data).hexdigest() != GBA_SHA256:
        raise ValueError("The atlas must match the approved 84-frame source")
    cleaned, removed = clean_atlas(data, WIDTH, HEIGHT, range(len(GBA_FRAMES)))
    with Image.open(BytesIO(cleaned)) as png:
        return png.convert("RGBA"), removed


def opposite_step(image, pelvis_axis, seam):
    """Exchange the legs while retaining the original head, shoulders and hands."""
    frame = image.copy()
    frame.paste((0, 0, 0, 0), (0, seam, WIDTH, HEIGHT))
    for y in range(seam, HEIGHT):
        row = image.crop((0, y, WIDTH, y + 1))
        bounds = row.getbbox()
        if bounds is None:
            continue
        # At the cut, register to the original outline. Settle onto the hip
        # axis over the next eight rows so the shorts still meet the torso.
        blend = min(1, (y - seam) / 8)
        outline_axis = bounds[0] + bounds[2] - 1
        axis = round(outline_axis * (1 - blend) + pelvis_axis * blend)
        frame.paste(row.transpose(Image.Transpose.FLIP_LEFT_RIGHT), (axis - WIDTH + 1, y))
    return frame


def segment_x(points, y):
    for (top, start), (bottom, end) in zip(points, points[1:]):
        if y <= bottom:
            return round(start + (end - start) * (y - top) / (bottom - top))
    return points[-1][1]


def leg_layer(image, split, *, right):
    """Extract an illustrated leg and shoe along the reviewed occlusion line."""
    layer = Image.new("RGBA", image.size)
    for y in range(split[0][0], HEIGHT):
        x = segment_x(split, y)
        left, edge = (x, WIDTH) if right else (0, x)
        layer.paste(image.crop((left, y, edge, y + 1)), (left, y))
    return layer


def rotate_leg(image, pivot, anchor, angle, height):
    """Place the source pixels around the hip with nearest-neighbor sampling."""
    theta = radians(angle)
    c, s = cos(theta), sin(theta)
    px, py = pivot
    ax, ay = anchor
    inverse = (c, -s / height, px - c * ax + s * ay / height,
               s, c / height, py - s * ax - c * ay / height)
    return image.transform(image.size, Image.Transform.AFFINE, inverse, Image.Resampling.NEAREST)


def passing_step(body, stance, offset, swing):
    """Composite the advancing shoe behind the weight-bearing leg."""
    frame = swing.copy()
    for y in range(110, HEIGHT):
        row = stance.crop((0, y, WIDTH, y + 1))
        # Keep the hem fixed and translate the flat shoe as a unit.
        shift = round(offset * max(0, min(1, (y - 112) / 33)))
        frame.paste(row, (shift, y), row)
    frame.paste(body.crop((0, 0, WIDTH, 113)), (0, 0))
    return frame


def reaching_step(contact, seam):
    """Retain the illustrated thigh join and lift the forward shoe clear of the supporting leg."""
    hem = seam[0][0]
    shoe = 145
    lift = 8
    stance = leg_layer(contact, seam, right=False)
    swing = leg_layer(contact, seam, right=True)
    frame = contact.copy()
    frame.paste((0, 0, 0, 0), (0, hem, WIDTH, HEIGHT))
    for y in range(hem, HEIGHT):
        rise = min(1, (y - hem) / (shoe - lift - hem))
        source_y = y + round(lift * rise)
        if source_y < HEIGHT:
            # Lift by foreshortening above the ankle. Translate the shoe
            # intact and keep its outline clear of the grounded foot.
            row = swing.crop((0, source_y, WIDTH, source_y + 1))
            shift = round(2 * min(1, (y - hem) / (shoe - hem)))
            frame.paste(row, (shift, y), row)
        row = stance.crop((0, y, WIDTH, y + 1))
        shift = round(17 * min(1, (y - hem) / (shoe - hem)))
        frame.paste(row, (shift, y), row)
    return frame


# Source slot numbers and seams, measured with each profile facing right.
# Left and right retain their individually illustrated heads and torsos.
PROFILE = {
    "left": {
        "slots": (32, 34, 33, 35),
        "trail_seam": ((105, 59), (124, 62), (135, 55)),
        "stance_seam": ((105, 65), (122, 66), (128, 64), (134, 63), (140, 60), (155, 53)),
        "reach_seam": ((113, 60), (121, 60), (128, 61), (142, 58)),
    },
    "right": {
        "slots": (38, 40, 39, 41),
        "trail_seam": ((105, 61), (126, 61), (135, 56)),
        "stance_seam": ((105, 67), (122, 66), (128, 64), (134, 62), (140, 59), (154, 54)),
        "reach_seam": ((113, 52), (120, 53), (128, 54), (144, 55)),
    },
}


def profile_walk(cells, direction):
    recipe = PROFILE[direction]
    frames = [cells[slot] for slot in recipe["slots"]]
    flip = Image.Transpose.FLIP_LEFT_RIGHT
    trail, body, contact = (im.transpose(flip) for im in frames[1:]) if direction == "left" else frames[1:]
    stance = leg_layer(body, recipe["stance_seam"], right=True)
    trailing = leg_layer(trail, recipe["trail_seam"], right=False)
    lift = rotate_leg(trailing, (53, 110), (63, 111), 8, .92)
    opposite = (passing_step(body, stance, -4, lift), reaching_step(contact, recipe["reach_seam"]))
    if direction == "left":
        opposite = tuple(im.transpose(flip) for im in opposite)
    frames.extend(opposite)
    return frames


def motion_frames(cells):
    """Keep six beats per walk and eight alternating beats with jog flight."""
    down = [cells[21], cells[22], cells[23], opposite_step(cells[21], 118, 107),
            opposite_step(cells[22], 117, 107), cells[20]]
    up = [cells[27], cells[28], cells[26], opposite_step(cells[27], 112, 110),
          opposite_step(cells[28], 115, 110), cells[29]]
    jog_slots = (73, 68, 69, 70)
    jogging = []
    for half in (0, 1):
        for slot, rise, axis, seam in zip(jog_slots, (0, 1, 5, 3), (132, 130, 128, 117), (92, 92, 87, 92)):
            pose = cells[slot] if half == 0 else opposite_step(cells[slot], axis, seam)
            frame = Image.new("RGBA", pose.size)
            frame.paste(pose, (0, -rise))
            jogging.append(frame)
    return {"down": down, "up": up, "left": profile_walk(cells, "left"),
            "right": profile_walk(cells, "right"), "jogging": jogging}


def build_atlas():
    atlas, removed = approved_frames()
    cells = [atlas.crop(rectangle(index)) for index in range(len(GBA_FRAMES))]
    replacements = motion_frames(cells)
    for clip, frames in replacements.items():
        if len(frames) != CLIPS[clip]:
            raise ValueError(f"Incomplete {clip} sequence")
    for slot, (clip, phase) in enumerate(GBA_FRAMES):
        if clip in replacements:
            atlas.paste(replacements[clip][phase], rectangle(slot)[:2])
    return atlas, removed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    atlas, removed = build_atlas()
    atlas.save(args.output, optimize=True)
    print(f"{len(GBA_FRAMES)} frames, {sum(removed.values())} adjacent-sprite pixels removed from "
          f"{len(removed)} source cells. SHA-256 {hashlib.sha256(args.output.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
