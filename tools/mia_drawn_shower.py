"""Draw the candidate 20-frame shower directly in the approved atlas grid."""

import argparse
from hashlib import sha256
import json
from math import hypot
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
GYM = ROOT / "assets/sprites/character/gym-gba.png"
OUTPUT = ROOT / "assets/reference/mia-baseline/anatomy-boards/drawn-2d/shower"
WIDTH, HEIGHT = 112, 176
DURATION = 90
VALVE = (103, 66)

INK = "#2c1513"
DEEP = "#653126"
DARK = "#a85336"
SHADE = "#d8733b"
MID = "#f09850"
LIGHT = "#fcb25e"
LIT = "#fdc070"
GLINT = "#f8ce8b"


def shape(draw, color, *points):
    draw.polygon(points, fill=color)


def outline(draw, color, *points, width=1):
    draw.line(points, fill=color, width=width)


def skin_base(source):
    # Transfer the exposed lower-leg clusters unchanged inside the approved outline.
    # Feet, upper thighs and torso are editable pixel clusters from the same grid.
    frame = Image.new("RGBA", (WIDTH, HEIGHT))
    d = ImageDraw.Draw(frame)
    shape(d, INK, (48, 89), (62, 91), (66, 106), (61, 118), (55, 128),
          (53, 138), (48, 149), (45, 155), (47, 162), (44, 166), (38, 168),
          (32, 167), (31, 164), (34, 155), (35, 146), (36, 132), (38, 126),
          (42, 116), (42, 106), (44, 97))
    shape(d, SHADE, (49, 91), (61, 93), (64, 107), (60, 118), (53, 130),
          (51, 139), (46, 150), (43, 155), (45, 162), (42, 166), (34, 166),
          (32, 164), (36, 155), (36, 144), (37, 132), (41, 121), (44, 112),
          (44, 103), (46, 98))
    shape(d, LIGHT, (55, 97), (62, 101), (63, 106), (59, 117), (53, 124),
          (50, 129), (49, 137), (45, 142), (42, 151), (39, 154), (38, 161),
          (44, 162), (43, 164), (34, 164), (37, 155), (39, 145), (38, 137),
          (41, 128), (45, 120), (47, 106), (50, 100))
    shape(d, INK, (60, 101), (67, 93), (76, 94), (81, 102), (81, 111),
          (76, 123), (74, 131), (74, 141), (72, 149), (73, 153), (78, 158),
          (83, 161), (84, 165), (80, 167), (73, 167), (67, 164), (64, 160),
          (66, 151), (65, 144), (62, 137), (61, 132), (61, 123), (60, 120))
    shape(d, SHADE, (62, 104), (68, 95), (75, 95), (79, 101), (80, 109),
          (75, 122), (72, 130), (72, 140), (70, 149), (71, 154), (77, 159),
          (81, 161), (83, 164), (77, 166), (70, 164), (66, 160), (68, 151),
          (67, 144), (63, 136), (63, 125), (62, 120))
    shape(d, MID, (78, 104), (78, 110), (75, 121), (71, 130), (70, 145),
          (69, 153), (72, 157), (79, 161), (81, 163), (78, 164), (71, 162),
          (68, 159), (69, 150), (66, 137), (65, 130), (66, 123), (67, 113),
          (70, 105))
    outline(d, LIT, (38, 156), (36, 161), (35, 162), (40, 162), (42, 161))
    outline(d, LIGHT, (70, 155), (72, 158), (77, 161), (80, 162))
    outline(d, DEEP, (36, 165), (37, 163), (42, 163))
    outline(d, DEEP, (75, 164), (77, 162), (80, 163))

    # The native sprite has socks starting near y=150. Copy only exposed skin.
    mask = Image.new("L", frame.size)
    shape(ImageDraw.Draw(mask), 255, (41, 109), (59, 109), (61, 114),
          (58, 121), (54, 129), (50, 139), (45, 148), (36, 149), (33, 143),
          (34, 133), (41, 119))
    shape(ImageDraw.Draw(mask), 255, (62, 110), (78, 110), (80, 113),
          (75, 126), (74, 133), (73, 147), (72, 150), (67, 150), (66, 144),
          (62, 135), (61, 125))
    native_skin = Image.composite(source, Image.new("RGBA", frame.size), mask)
    frame.alpha_composite(native_skin)
    d = ImageDraw.Draw(frame)

    shape(d, INK, (53, 43), (67, 42), (70, 47), (74, 49), (77, 50), (81, 55),
          (81, 62), (80, 71), (76, 77), (75, 83), (78, 89), (80, 96),
          (80, 104), (76, 109), (67, 112), (62, 117), (57, 114), (52, 109),
          (45, 105), (43, 100), (44, 93), (46, 88), (52, 80), (54, 75),
          (52, 71), (48, 66), (45, 57), (46, 52), (49, 49), (53, 48))
    shape(d, SHADE, (54, 44), (66, 43), (69, 48), (74, 50), (78, 53), (79, 58),
          (79, 65), (78, 71), (75, 76), (73, 81), (75, 88), (77, 94),
          (79, 101), (77, 105), (72, 109), (66, 111), (62, 116), (58, 113),
          (54, 110), (49, 108), (45, 103), (45, 96), (47, 90), (52, 82),
          (56, 75), (53, 70), (49, 66), (47, 62), (46, 55), (49, 51), (54, 49))
    shape(d, DARK, (50, 54), (55, 53), (58, 49), (65, 45), (66, 53), (71, 57),
          (73, 61), (76, 66), (74, 71), (71, 74), (67, 73), (61, 74),
          (56, 73), (51, 69), (49, 63))
    shape(d, MID, (56, 46), (59, 46), (62, 49), (68, 51), (74, 53), (77, 57),
          (78, 62), (77, 67), (74, 70), (70, 71), (66, 69), (61, 71),
          (58, 72), (54, 69), (51, 64), (50, 56), (55, 52))
    shape(d, LIGHT, (56, 51), (61, 52), (64, 54), (70, 55), (74, 58), (75, 63),
          (74, 66), (70, 68), (68, 66), (65, 63), (62, 64), (59, 68),
          (55, 67), (52, 64), (52, 59))
    outline(d, LIT, (57, 53), (62, 55), (66, 56), (70, 57))
    outline(d, LIT, (52, 60), (54, 57), (57, 57))
    outline(d, LIT, (68, 60), (70, 59), (73, 61))
    outline(d, SHADE, (57, 63), (59, 63))
    d.point((58, 64), fill=DARK)
    outline(d, SHADE, (72, 64), (73, 64))
    d.point((73, 65), fill=DARK)
    shape(d, MID, (59, 74), (64, 75), (68, 73), (72, 75), (72, 83), (74, 91),
          (75, 97), (73, 103), (67, 108), (62, 111), (57, 108), (52, 106),
          (48, 101), (48, 95), (51, 90), (55, 85), (56, 81))
    shape(d, LIGHT, (60, 74), (64, 76), (64, 81), (60, 82), (57, 83), (57, 79))
    shape(d, LIGHT, (65, 76), (68, 74), (70, 76), (70, 80), (67, 82), (65, 81))
    shape(d, LIGHT, (58, 84), (63, 83), (63, 87), (60, 90), (57, 91), (56, 88))
    shape(d, LIGHT, (65, 84), (69, 82), (70, 84), (71, 89), (67, 90), (65, 88))
    shape(d, LIGHT, (57, 92), (60, 91), (64, 92), (68, 91), (72, 94), (73, 97),
          (71, 101), (67, 103), (61, 102), (56, 100), (53, 96))
    shape(d, LIT, (54, 98), (53, 102), (57, 107), (53, 106), (50, 103), (49, 100))
    outline(d, SHADE, (64, 91), (64, 88))
    outline(d, DARK, (60, 109), (63, 111), (66, 109))
    d.point((64, 91), fill=DEEP)
    return frame


# Each row records the near elbow and hand, then the far elbow and hand.
# Coordinates are keyed in drawing order on the logical canvas.
ARM_KEYS = (
    ((40, 78), (39, 101), (83, 78), (88, 102)),
    ((40, 77), (39, 100), (87, 78), (94, 94)),
    ((39, 77), (38, 100), (86, 73), (100, 83)),
    ((39, 77), (38, 100), (86, 69), (102, 72)),
    ((39, 77), (38, 100), (87, 65), (103, 66)),
    ((39, 76), (38, 98), (87, 64), (101, 63)),
    ((37, 71), (34, 83), (86, 60), (96, 49)),
    ((33, 56), (29, 45), (86, 55), (92, 36)),
    ((27, 46), (40, 31), (87, 44), (83, 24)),
    ((25, 41), (45, 24), (85, 36), (77, 18)),
    ((24, 43), (44, 23), (85, 39), (76, 20)),
    ((28, 37), (47, 20), (83, 37), (74, 18)),
    ((26, 42), (47, 24), (85, 40), (76, 21)),
    ((28, 46), (42, 32), (86, 45), (82, 28)),
    ((32, 55), (32, 45), (86, 55), (88, 43)),
    ((36, 67), (34, 72), (86, 60), (95, 53)),
    ((39, 73), (37, 90), (86, 63), (101, 62)),
    ((39, 76), (38, 99), (87, 65), (103, 66)),
    ((40, 77), (39, 100), (87, 72), (99, 77)),
    ((40, 78), (39, 101), (86, 78), (92, 96)),
)


def unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    distance = hypot(dx, dy)
    return dx / distance, dy / distance


def at(p, forward, outward, distance, offset):
    return (
        round(p[0] + forward[0] * distance + outward[0] * offset),
        round(p[1] + forward[1] * distance + outward[1] * offset),
    )


def draw_arm(layer, shoulder, elbow, palm, near):
    d = ImageDraw.Draw(layer)
    upper = unit(shoulder, elbow)
    lower = unit(elbow, palm)
    outward = (upper[1], -upper[0])
    fore = (lower[1], -lower[0])

    def u(p, dist, spread):
        return at(p, upper, outward, dist, spread)

    def f(p, dist, spread):
        return at(p, lower, fore, dist, spread)

    joint = (round((upper[0] + lower[0]) * 2), round((upper[1] + lower[1]) * 2))
    twin = abs(upper[0] * lower[0] + upper[1] * lower[1])
    shoulder_width = 8 if near else 6
    shape(d, INK, u(shoulder, -6, -3), u(shoulder, -4, -shoulder_width + 1),
          u(shoulder, 2, -shoulder_width), u(shoulder, 8, -shoulder_width + 1),
          u(elbow, -3, -5), u(elbow, 2, -5), f(elbow, 4, -5), f(palm, -4, -3),
          f(palm, 0, -4), f(palm, 1, 3), f(palm, -5, 3), f(elbow, 5, 5),
          f(elbow, 1, 5), u(elbow, 2, 5), u(elbow, -4, 5),
          u(shoulder, 8, shoulder_width - 1), u(shoulder, 2, shoulder_width),
          u(shoulder, -3, shoulder_width - 1))
    # Cluster paint follows the deltoid, biceps and the upper plane of the forearm.
    shape(d, DARK if not near else SHADE, u(shoulder, -5, -2), u(shoulder, -3, -shoulder_width+2),
          u(shoulder, 2, -shoulder_width+1), u(shoulder, 7, -shoulder_width+2),
          u(elbow, -3, -4), u(elbow, 1, -4), f(elbow, 4, -4), f(palm, -3, -2),
          f(palm, 0, -3), f(palm, 1, 2), f(palm, -5, 2), f(elbow, 3, 4),
          u(elbow, 1, 4), u(elbow, -4, 4), u(shoulder, 7, shoulder_width - 2),
          u(shoulder, 1, shoulder_width - 1), u(shoulder, -2, shoulder_width - 2))
    shape(d, MID, u(shoulder, -4, -2), u(shoulder, 1, -4), u(shoulder, 7, -3),
          u(elbow, -5, -3), u(elbow, -1, -1), u(elbow, -1, 3),
          u(elbow, -5, 3), u(shoulder, 7, shoulder_width - 2),
          u(shoulder, 1, shoulder_width - 2), u(shoulder, -2, shoulder_width - 3))
    shape(d, LIGHT, u(shoulder, -3, -1), u(shoulder, 1, -2), u(shoulder, 5, -1),
          u(shoulder, 8, 3), u(shoulder, 5, shoulder_width-2),
          u(shoulder, 1, shoulder_width-2), u(shoulder, -2, shoulder_width-3))
    shape(d, LIGHT if near else MID, f(elbow, 1, 2), f(elbow, 5, -1), f(palm, -6, -1),
          f(palm, -1, 0), f(palm, -1, 2), f(elbow, 7, 3), f(elbow, 3, 3))
    if twin < 0.26:
        d.line((elbow, (elbow[0] + joint[0], elbow[1] + joint[1])), fill=MID, width=3)
    outline(d, LIT, u(shoulder, -2, 2), u(shoulder, 0, 4), u(shoulder, 2, 4))
    outline(d, MID, f(palm, -5, 0), f(palm, -3, 1))


def draw_hand(layer, elbow, palm, gripping=False):
    d = ImageDraw.Draw(layer)
    axis = unit(elbow, palm)
    side = (axis[1], -axis[0])

    def f(distance, spread):
        return at(palm, axis, side, distance, spread)

    length = 2 if gripping else 5
    shape(d, INK, f(-2, -3), f(0, -4), f(2, -4), f(length, -2),
          f(length + 1, 0), f(length, 2), f(2, 3), f(-2, 3))
    shape(d, SHADE, f(-2, -2), f(1, -3), f(length, -1), f(length, 1),
          f(2, 2), f(-2, 2))
    shape(d, LIGHT, f(-1, 0), f(0, -2), f(2, -2), f(length, 0), f(1, 1))
    outline(d, DARK, f(1, 1), f(3, 1))


def original_head(source):
    cut = Image.new("L", source.size)
    shape(ImageDraw.Draw(cut), 255, (14, 5), (86, 5), (86, 50), (77, 50),
          (73, 48), (69, 46), (65, 46), (60, 47), (54, 47), (49, 48), (42, 50),
          (37, 57), (35, 63), (31, 68), (28, 75), (16, 77))
    return Image.composite(source, Image.new("RGBA", source.size), cut)


def draw_actor(torso, head, frame_index):
    near_elbow, near_palm, far_elbow, far_palm = ARM_KEYS[frame_index]
    far = Image.new("RGBA", torso.size)
    draw_arm(far, (75, 56), far_elbow, far_palm, near=False)
    far.alpha_composite(torso)
    near = Image.new("RGBA", torso.size)
    draw_arm(near, (49, 56), near_elbow, near_palm, near=True)
    if 7 <= frame_index <= 14:
        far.alpha_composite(head)
        far.alpha_composite(near)
    else:
        far.alpha_composite(near)
        far.alpha_composite(head)
    draw_hand(far, far_elbow, far_palm, gripping=frame_index in (4, 17))
    draw_hand(far, near_elbow, near_palm)
    return far


def draw_room():
    room = Image.new("RGBA", (WIDTH, HEIGHT), "#2b2739")
    d = ImageDraw.Draw(room)
    d.rectangle((5, 7, 109, 152), fill="#494254", outline="#242230")
    for y in range(9, 152, 14):
        offset = (y // 14 % 2) * 9
        d.line((7, y, 108, y), fill="#686173")
        d.line((7, y + 1, 108, y + 1), fill="#3b3749")
        for x in range(8 + offset, 109, 18):
            d.line((x, y + 2, x, min(y + 13, 153)), fill="#3b3749")
            d.point((x + 1, y + 4), fill="#554d60")
    shape(d, "#413c50", (6, 153), (108, 153), (111, 173), (2, 173))
    outline(d, "#6d667b", (6, 153), (108, 153))
    outline(d, "#292638", (2, 173), (111, 173))
    for x in range(9, 109, 17):
        outline(d, "#363244", (x, 154), (round((x - 56) * 1.31) + 56, 171))
    d.ellipse((27, 160, 84, 169), fill="#353042")
    d.ellipse((92, 158, 101, 162), fill="#292535", outline="#685e73")
    outline(d, "#736b80", (94, 160), (99, 160))
    # Copper iris and a nickel spout are stationary in every frame.
    outline(d, "#2a2536", (103, 64), (103, 14), (97, 9), (66, 9), (66, 15), width=4)
    outline(d, "#a6a0b2", (103, 64), (103, 14), (97, 9), (66, 9), (66, 15), width=2)
    outline(d, "#747084", (104, 63), (104, 13), (98, 8))
    d.rounded_rectangle((56, 13, 76, 17), radius=2, fill="#8e899d", outline="#353146")
    outline(d, "#c3b6bf", (58, 14), (73, 14))
    d.ellipse((99, 62, 107, 70), fill="#6e6172", outline="#302839")
    d.ellipse((101, 64, 105, 68), fill="#aa8791", outline="#574359")
    return room


# Dry first, then the first valve contact starts the water. The second contact
# shuts the same fixture off. Keep droplets separate from the actor sheet.
def draw_water(i):
    water = Image.new("RGBA", (WIDTH, HEIGHT))
    if 4 <= i < 17:
        d = ImageDraw.Draw(water)
        for lane in range(10):
            for drop in range(9):
                y = 20 + (drop * 15 + i * 5 + lane * 8) % 136
                x = 55 + lane * 2 + (lane - 4) * (y - 18) // 33
                tint = (151, 184, 213, 130) if (drop + lane) % 3 else (195, 213, 227, 190)
                d.line((x, y, x - 1, y + 2), fill=tint)
        for j in range(7):
            x = 45 + (j * 7 + i * 3) % 42
            y = 155 + (j + i) % 7
            d.point((x, y), fill=(163, 169, 202, 150))
        d.point((102, 65), fill="#e2b2a4")
    return water


def atlas(frames):
    sheet = Image.new("RGBA", (WIDTH * 5, HEIGHT * 4))
    for i, frame in enumerate(frames):
        sheet.paste(frame, ((i % 5) * WIDTH, (i // 5) * HEIGHT))
    return sheet


def export(output):
    raw = GYM.read_bytes()
    source = Image.open(GYM).convert("RGBA").crop((0, 0, WIDTH, HEIGHT))
    torso, head = skin_base(source), original_head(source)
    room = draw_room()
    actors, droplets, scenes = [], [], []
    for i in range(len(ARM_KEYS)):
        actor = draw_actor(torso, head, i)
        water = draw_water(i)
        scene = Image.alpha_composite(Image.alpha_composite(room, actor), water)
        actors.append(actor)
        droplets.append(water)
        scenes.append(scene)
    output.mkdir(parents=True, exist_ok=True)
    atlas(actors).save(output / "actor-atlas.png")
    atlas(droplets).save(output / "water-atlas.png")
    room.save(output / "room.png")
    strip = atlas(scenes)
    strip.resize((strip.width * 2, strip.height * 2), Image.Resampling.NEAREST).save(
        output / "shower-contact-sheet.png"
    )
    previews = [
        frame.resize((WIDTH * 3, HEIGHT * 3), Image.Resampling.NEAREST)
        for frame in scenes
    ]
    previews[0].save(output / "shower-preview.png", save_all=True,
                     append_images=previews[1:], duration=DURATION, loop=0)
    # An exact shared palette keeps fixed wall and skin colors stable in GIF playback.
    palette = strip.convert("RGB").quantize(colors=256)
    gifs = [frame.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE)
            for frame in previews]
    gifs[0].save(output / "shower-preview.gif", save_all=True,
                 append_images=gifs[1:], duration=DURATION, loop=0, disposal=2)
    manifest = {
        "status": "visual-review-candidate",
        "source": GYM.relative_to(ROOT).as_posix(),
        "source_sha256": sha256(raw).hexdigest(),
        "cell_size": [WIDTH, HEIGHT],
        "columns": 5,
        "duration_ms": DURATION,
        "valve": VALVE,
        "layers": ["room.png", "actor-atlas.png", "water-atlas.png"],
        "frames": [
            {
                "index": i,
                "rect_xywh": [i % 5 * WIDTH, i // 5 * HEIGHT, WIDTH, HEIGHT],
                "bounds_xyxy": actor.getchannel("A").getbbox(),
                "water_on": 4 <= i < 17,
                "valve_contact": i in (4, 17),
            }
            for i, actor in enumerate(actors)
        ],
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                          encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=OUTPUT)
    export(parser.parse_args().output)
