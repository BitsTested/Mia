"""Native 112 × 176 body strokes for MIA's four existing walking loops."""

from collections import deque
from math import hypot

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


# Per-frame torso registration measured over the illustrated gait.
TORSO_CENTER = {
    "down": ((60, 0), (60, 1), (60, 1), (57, 0)),
    "up": ((57, 1), (56, 0), (57, 0), (56, 0)),
    "left": ((57, 0), (51, 0), (55, 0), (51, 1)),
    "right": ((62, 0), (64, 0), (63, 1), (52, 0)),
}
PHASE = (0, 1, 2, 3, 2, 1)

# The high armhole runs behind the bare upper arm on these profile phases.
# The asymmetric coordinates preserve the near hair curl on each frame.
RIGHT_ARMHOLES = (
    ((53, 60), (57, 62), (55, 71), (56, 76), (59, 84), (55, 88), (52, 81), (52, 72)),
    ((53, 60), (59, 62), (55, 71), (57, 77), (60, 86), (57, 90), (53, 82), (52, 74)),
    ((51, 61), (55, 62), (53, 69), (54, 74), (58, 83), (57, 89), (53, 85), (51, 76)),
    ((41, 62), (46, 63), (44, 70), (45, 76), (49, 85), (47, 90), (43, 86), (41, 77)),
)

# Each foot has an original footwear removal rectangle and three individually
# registered native pixel landmarks: ankle base, heel, and toe.
FEET = {
    "down": (
        (((43, 135, 61, 154), (52, 135), (53, 142), (53, 152)),
         ((59, 147, 79, 174), (66, 146), (66, 154), (66, 166))),
        (((58, 135, 73, 151), (65, 135), (65, 142), (65, 150)),
         ((43, 147, 64, 174), (51, 147), (52, 154), (52, 166))),
        (((60, 137, 74, 153), (66, 137), (67, 144), (67, 152)),
         ((45, 148, 68, 174), (55, 147), (55, 154), (55, 166))),
        (((57, 130, 74, 152), (66, 130), (65, 140), (64, 150)),
         ((41, 146, 63, 174), (53, 146), (52, 154), (52, 165))),
    ),
    "up": (
        (((44, 138, 60, 160), (52, 138), (51, 149), (51, 156)),
         ((55, 143, 73, 173), (64, 142), (64, 156), (64, 165))),
        (((38, 145, 55, 166), (47, 144), (46, 153), (46, 163)),
         ((52, 149, 70, 174), (60, 148), (61, 157), (62, 167))),
        (((40, 135, 57, 159), (49, 135), (48, 143), (49, 153)),
         ((50, 148, 70, 173), (60, 147), (59, 154), (58, 166))),
        (((58, 143, 70, 163), (63, 143), (64, 150), (64, 159)),
         ((44, 148, 62, 174), (53, 148), (53, 157), (53, 166))),
    ),
    "left": (
        (((73, 140, 100, 174), (82, 141), (89, 149), (81, 162)),
         ((11, 145, 43, 170), (35, 145), (39, 155), (19, 156))),
        (((74, 128, 88, 156), (73, 133), (80, 137), (74, 149)),
         ((17, 147, 47, 174), (38, 148), (42, 159), (25, 162))),
        (((67, 133, 91, 173), (78, 134), (84, 143), (75, 159)),
         ((13, 145, 43, 175), (36, 145), (40, 158), (21, 160))),
        (((70, 141, 100, 176), (84, 141), (89, 150), (81, 164)),
         ((13, 146, 44, 175), (36, 146), (41, 160), (21, 161))),
    ),
    "right": (
        (((8, 142, 42, 175), (24, 142), (17, 151), (34, 164)),
         ((75, 145, 104, 176), (79, 145), (77, 160), (100, 159))),
        (((25, 124, 43, 153), (42, 134), (32, 132), (35, 145)),
         ((61, 144, 91, 175), (70, 145), (65, 161), (86, 162))),
        (((17, 145, 48, 176), (29, 146), (23, 154), (44, 164)),
         ((60, 143, 93, 176), (71, 145), (66, 160), (89, 163))),
        (((18, 143, 49, 176), (34, 145), (26, 157), (45, 163)),
         ((68, 143, 103, 173), (80, 145), (77, 155), (98, 152))),
    ),
}

INK = "#532723"
SHADOW = "#9e4734"
LOW = "#c15d38"
MID = "#dd834d"
LIGHT = "#f7a859"
LIT = "#fbc67a"


def paint_torso(clip, phase):
    """Draw the skin folds and light planes as hard native pixel clusters."""
    center, vertical = TORSO_CENTER[clip][phase]
    art = Image.new("RGBA", (112, 176), LOW)
    draw = ImageDraw.Draw(art)
    facing = 1 if clip != "left" else -1

    def shape(color, points):
        draw.polygon([(center + facing * x, y + vertical) for x, y in points], fill=color)

    if clip == "down":
        shape(MID, ((-13, 53), (10, 53), (16, 69), (12, 87), (17, 101),
                    (14, 112), (1, 116), (-16, 112), (-18, 100), (-13, 84), (-15, 69)))
        shape(LIGHT, ((-13, 63), (-7, 59), (-1, 63), (-1, 70), (-5, 75), (-13, 73), (-16, 69)))
        shape(LIT, ((-12, 63), (-8, 62), (-5, 65), (-7, 67), (-12, 67), (-14, 65)))
        shape(LIGHT, ((2, 63), (9, 60), (14, 65), (14, 71), (8, 75), (2, 72)))
        shape(LIT, ((5, 64), (9, 63), (12, 65), (12, 67), (7, 67)))
        shape(SHADOW, ((-14, 72), (-8, 75), (-4, 74), (-4, 76), (-11, 78), (-15, 76)))
        shape(LOW, ((4, 74), (9, 75), (14, 72), (15, 76), (8, 79), (4, 77)))
        shape(LIGHT, ((-9, 79), (-3, 78), (1, 83), (0, 90), (4, 94),
                       (-4, 99), (-9, 96), (-8, 91), (-11, 85)))
        shape(LIT, ((-7, 80), (-3, 80), (-2, 87), (-6, 89), (-8, 86)))
        shape(SHADOW, ((0, 91), (2, 92), (1, 94), (-1, 93)))
        shape(LIGHT, ((-19, 99), (-12, 97), (-7, 101), (-4, 108), (-9, 113), (-16, 111)))
        shape(LIGHT, ((5, 102), (10, 98), (16, 101), (17, 108), (11, 113), (5, 112)))
        shape(SHADOW, ((-4, 107), (-1, 109), (2, 107), (3, 109), (0, 114), (-2, 113)))
        shape(SHADOW, ((-10, 69), (-8, 69), (-8, 70), (-10, 70)))
        shape(LOW, ((8, 69), (10, 69), (10, 70), (8, 70)))
    elif clip == "up":
        shape(MID, ((-10, 81), (10, 81), (17, 92), (23, 108), (15, 116), (-16, 116),
                    (-23, 107), (-19, 94), (-13, 90)))
        shape(LIGHT, ((-15, 93), (-7, 92), (-3, 98), (-3, 106), (-9, 110), (-15, 109), (-18, 103)))
        shape(LIT, ((-15, 98), (-10, 96), (-6, 98), (-5, 102), (-9, 103), (-15, 103)))
        shape(LIGHT, ((7, 93), (13, 94), (17, 99), (17, 107), (12, 110), (6, 109), (3, 105)))
        shape(MID, ((8, 97), (13, 98), (15, 104), (10, 105), (7, 103)))
        shape(SHADOW, ((-1, 95), (1, 98), (1, 103), (3, 108), (1, 112), (-2, 109), (-2, 103)))
        shape(SHADOW, ((-17, 108), (-12, 110), (-6, 111), (-7, 113), (-15, 112)))
        shape(SHADOW, ((8, 111), (16, 108), (16, 111), (12, 113), (8, 113)))
    else:
        shape(MID, ((-12, 58), (2, 58), (10, 64), (11, 74), (8, 84), (10, 97),
                    (7, 113), (-5, 118), (-13, 112), (-17, 101), (-14, 90), (-11, 81)))
        shape(LIGHT, ((1, 62), (7, 61), (13, 65), (14, 70), (10, 74), (3, 72), (0, 68)))
        shape(LIT, ((6, 64), (10, 65), (12, 68), (10, 70), (6, 69)))
        shape(LOW, ((10, 69), (11, 69), (11, 70), (10, 70)))
        shape(SHADOW, ((6, 73), (12, 72), (11, 75), (7, 77), (3, 75)))
        shape(LIGHT, ((4, 79), (8, 77), (9, 84), (10, 90), (7, 96), (2, 94), (1, 87)))
        shape(MID, ((-13, 62), (-7, 61), (-7, 68), (-10, 73),
                    (-8, 80), (-5, 86), (-11, 91), (-15, 83), (-14, 72)))
        shape(LIGHT, ((-10, 64), (-8, 62), (-8, 67), (-11, 71), (-12, 70)))
        shape(SHADOW, ((-14, 75), (-12, 77), (-10, 82), (-12, 86), (-15, 81)))
        shape(LIGHT, ((-13, 94), (-6, 93), (0, 97), (2, 103), (-2, 109), (-9, 111),
                       (-14, 108), (-16, 101)))
        shape(LIT, ((-12, 98), (-6, 96), (-2, 98), (-2, 103), (-7, 105), (-13, 103)))
        shape(SHADOW, ((-14, 106), (-7, 110), (-3, 111), (-4, 113), (-11, 112), (-15, 109)))
        shape(MID, ((2, 106), (6, 105), (9, 111), (5, 115), (2, 112)))
    return art


def garment_mask(cell, clip, phase):
    data = np.asarray(cell).astype(np.int16)
    red, green, blue, alpha = data.transpose(2, 0, 1)
    rows, cols = np.ogrid[:176, :112]
    center, _ = TORSO_CENTER[clip][phase]
    if clip == "up":
        region = (rows >= 90) & (rows <= 114) & (cols >= 34) & (cols <= 80)
    elif clip == "down":
        outer = (rows >= 65) & (cols >= 38) & (cols <= 79)
        top = (rows >= 54) & (cols >= center - 12) & (cols <= center + 13)
        region = (outer | top) & (rows <= 113)
    else:
        front = (cols - center) * (-1 if clip == "left" else 1)
        rear_limit = np.where(rows < 81, -3, np.where(rows < 91, -8, -22))
        region = (rows >= 63) & (rows <= 118) & (front > rear_limit) & (front < 23)
    purple = (blue > green + 5) & (red - blue <= 24) & (red >= 37)
    seed = Image.fromarray(np.where(region & purple & (alpha >= 128), 255, 0).astype(np.uint8))
    # Patch embedded garment ink within the tonal clusters. Deep silhouette
    # ink and the warm hair pixels stay in the approved foreground.
    enclosed = np.asarray(seed.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(3))) > 0
    cloth_seam = (red - blue <= 56) & (blue >= green - 9)
    added = region & enclosed & cloth_seam & (alpha >= 128)
    if clip == "right":
        armhole = Image.new("L", cell.size)
        ImageDraw.Draw(armhole).polygon(RIGHT_ARMHOLES[phase], fill=255)
        added |= ((np.asarray(armhole) > 0) & (red - blue < 32) & (blue > green + 3)
                  & (alpha >= 128))
    return Image.fromarray(np.where((np.asarray(seed) > 0) | added, 255, 0).astype(np.uint8))


def connect_thighs(paint, source, mask):
    """Continue the existing upper-thigh light into the former hem pixels."""
    donor = np.asarray(source)
    region = np.asarray(mask) > 0
    brush = ImageDraw.Draw(paint)
    for y in range(102, 119):
        for x in np.flatnonzero(region[y]):
            for depth in range(1, 5):
                py = y + depth
                if region[py, x]:
                    continue
                red, green, blue, alpha = map(int, donor[py, x])
                if alpha > 128 and red - blue >= 64 and green - blue >= 17:
                    # Two taper pixels join the printed thigh highlight.
                    color = (LIGHT if green > 140 else MID) if depth > 1 else (red, green, blue, 255)
                    brush.point((int(x), y), fill=color)
                break


def paint_foot(layer, ankle, heel, toe, clip, lit):
    draw = ImageDraw.Draw(layer)
    ax, ay = ankle
    hx, hy = heel
    tx, ty = toe
    if clip in ("left", "right"):
        side = -1 if clip == "left" else 1
        dx, dy = tx - hx, ty - hy
        length = hypot(dx, dy)
        normal_x, normal_y = dy * side / length, -dx * side / length

        def plane(along, lift):
            return (round(hx + dx * along + normal_x * lift),
                    round(hy + dy * along + normal_y * lift))

        back = (ax - 4 * side, ay - 4)
        front = (ax + 4 * side, ay - 4)
        vertices = (back, plane(-.12, 2), plane(-.13, -2), plane(.38, -2), plane(.86, -2),
                    plane(1.02, 0), plane(.87, 2), plane(.48, 4),
                    (ax + 4 * side, ay + 3), front)
        draw.polygon(vertices, fill=LOW, outline=INK)
        draw.polygon(((ax - 3 * side, ay - 3), (ax + 3 * side, ay - 3), (ax + 3 * side, ay + 3),
                      plane(.48, 3), plane(.87, 1), plane(.65, 0), plane(.24, 1),
                      (ax - 2 * side, ay + 3)),
                     fill=MID if not lit else LIGHT)
        draw.line(((ax + 2 * side, ay), (ax + 3 * side, ay + 3), plane(.69, 2)),
                  fill=LIGHT if not lit else LIT, width=1)
        return

    radius = 6 if lit else 5
    draw.polygon(((ax - 4, ay - 4), (ax + 4, ay - 4), (ax + 3, ay + 4), (hx + 3, hy),
                  (tx + radius, ty - 4), (tx + radius - 1, ty - 1), (tx + 2, ty + 1),
                  (tx - radius + 2, ty), (tx - radius, ty - 3), (hx - 3, hy),
                  (ax - 3, ay + 4)), fill=LOW, outline=INK)
    draw.polygon(((ax - 3, ay - 3), (ax + 3, ay - 3), (hx + 2, hy),
                  (tx + radius - 2, ty - 3), (tx + 1, ty - 1),
                  (tx - radius + 2, ty - 2), (hx - 2, hy)), fill=LIGHT if lit else MID)
    if lit:
        draw.line(((ax - 2, ay), (hx - 2, hy), (tx - 2, ty - 3)), fill=LIT, width=1)
    if clip == "down":
        draw.point((tx + 2, ty - 1), fill=SHADOW)
        draw.point((tx - 1, ty), fill=SHADOW)


def clear_foot_fragments(frame):
    """Retain the legs and feet attached to the standing figure."""
    alpha = np.asarray(frame.getchannel("A"))
    occupied = {(x, y) for y in range(118, 176) for x in range(112) if alpha[y, x] > 0}
    reachable = {point for point in occupied if point[1] == 118}
    queue = deque(reachable)
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((-1, -1), (0, -1), (1, -1), (-1, 0),
                       (1, 0), (-1, 1), (0, 1), (1, 1)):
            neighbor = (x + dx, y + dy)
            if neighbor in occupied and neighbor not in reachable:
                reachable.add(neighbor)
                queue.append(neighbor)
    draw = ImageDraw.Draw(frame)
    for point in occupied - reachable:
        draw.point(point, fill=(0, 0, 0, 0))


def draw_walk(cell, clip, step):
    """Paint the visible anatomy while retaining the approved motion and face."""
    phase = PHASE[step]
    mask = garment_mask(cell, clip, phase)
    painted = paint_torso(clip, phase)
    connect_thighs(painted, cell, mask)
    original_ink = cell.getchannel("A")
    inset = np.asarray(original_ink.filter(ImageFilter.MinFilter(3))) < 128
    ink = Image.fromarray(np.where((np.asarray(mask) > 0) & inset, 255, 0).astype(np.uint8))
    painted.paste(INK, (0, 0, 112, 176), ink)
    result = Image.composite(painted, cell, mask)
    draw = ImageDraw.Draw(result)
    feet = FEET[clip][phase]
    for (left, top, right, bottom), _, _, _ in feet:
        draw.rectangle((left, top, right - 1, bottom - 1), fill=(0, 0, 0, 0))
        for y in range(top - 2, min(176, bottom + 3)):
            for x in range(max(0, left - 4), min(112, right + 4)):
                red, green, blue, alpha = cell.getpixel((x, y))
                if alpha and red - blue < 56 and (blue >= green - 3 or red < 66):
                    draw.point((x, y), fill=(0, 0, 0, 0))
    foot_layer = Image.new("RGBA", cell.size)
    for index, (_, ankle, heel, toe) in enumerate(feet):
        paint_foot(foot_layer, ankle, heel, toe, clip, index == 1)
    foot_layer.alpha_composite(result)
    clear_foot_fragments(foot_layer)
    return foot_layer
