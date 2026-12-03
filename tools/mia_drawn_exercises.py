"""Manually placed native-size sprite paint for the five exercise clips."""

from collections import deque

from PIL import Image, ImageDraw


SIZE = (112, 176)
PHASES = (0, 1, 2, 2, 1, 3, 3, 0)
# These are warm clusters sampled from the original illustrated legs and face.
INK = (53, 25, 26, 255)
DEEP = (106, 48, 45, 255)
SHADE = (153, 74, 48, 255)
TURN = (208, 110, 53, 255)
MID = (227, 135, 65, 255)
SUN = (249, 174, 96, 255)
LIGHT = (248, 206, 139, 255)

# In each key pose, these five bands trace the neck, chest, waist, hips and
# upper-leg break in source pixels. Existing skin and prop strokes are layered
# back over this new anatomical drawing, so the motion remains registered.
TORSOS = {
    "curls": (
        ((53, 46, 75), (75, 46, 77), (94, 43, 75), (107, 41, 79), (124, 39, 81)),
        ((53, 46, 75), (74, 46, 76), (94, 43, 74), (107, 40, 79), (122, 39, 81)),
        ((53, 44, 74), (74, 45, 76), (93, 42, 73), (105, 39, 78), (121, 39, 81)),
        ((54, 45, 74), (76, 46, 77), (94, 44, 75), (109, 40, 79), (124, 39, 81)),
    ),
    "squats": (
        ((66, 42, 74), (84, 43, 76), (102, 42, 72), (112, 39, 73), (124, 38, 74)),
        ((92, 38, 71), (108, 42, 74), (118, 36, 74), (126, 34, 77), (138, 35, 77)),
        ((95, 39, 75), (113, 41, 75), (123, 36, 75), (131, 31, 77), (141, 32, 78)),
        ((65, 42, 74), (83, 44, 75), (99, 42, 72), (111, 38, 75), (123, 37, 75)),
    ),
    "stationary_cycling": (
        ((60, 43, 70), (76, 40, 72), (88, 28, 67), (99, 18, 64), (110, 18, 63)),
        ((60, 43, 70), (76, 40, 72), (87, 29, 67), (98, 18, 64), (110, 18, 62)),
        ((60, 43, 70), (76, 40, 72), (88, 29, 67), (100, 18, 65), (110, 18, 62)),
        ((60, 42, 70), (76, 40, 72), (88, 28, 68), (99, 18, 65), (111, 18, 62)),
    ),
    "jogging": (
        ((55, 43, 78), (76, 43, 83), (91, 43, 78), (101, 40, 83), (117, 39, 86)),
        ((55, 43, 78), (76, 43, 83), (92, 43, 78), (100, 40, 84), (116, 38, 87)),
        ((53, 43, 78), (75, 43, 83), (91, 43, 78), (99, 40, 84), (116, 37, 87)),
        ((57, 42, 77), (78, 43, 83), (93, 43, 78), (103, 40, 84), (118, 39, 87)),
    ),
    "lateral_raises": (
        ((66, 44, 74), (82, 43, 76), (100, 44, 73), (112, 42, 77), (128, 40, 79)),
        ((66, 43, 74), (82, 44, 76), (98, 44, 73), (110, 42, 77), (124, 40, 79)),
        ((66, 43, 74), (82, 43, 76), (99, 44, 73), (109, 42, 77), (124, 40, 79)),
        ((66, 43, 74), (82, 44, 76), (100, 44, 73), (111, 42, 77), (125, 40, 79)),
    ),
}

# Ankles are measured independently for every distinct pose. The rectangle
# covers footwear in the flattened source. The replacement is smaller.
# Columns: ankle x, ankle y, shoe left/right, shoe bottom and toe extension.
FEET = {
    "curls": (
        ((38, 151, 26, 50, 172, 3), (70, 151, 57, 91, 172, 12)),
        ((38, 151, 26, 50, 172, 3), (69, 149, 57, 91, 172, 12)),
        ((39, 151, 26, 51, 172, 3), (72, 150, 62, 94, 172, 12)),
        ((38, 151, 26, 50, 172, 3), (70, 151, 57, 91, 172, 12)),
    ),
    "squats": (
        ((43, 151, 30, 56, 172, 3), (69, 151, 56, 87, 172, 12)),
        ((36, 150, 23, 49, 172, 3), (67, 151, 55, 85, 172, 12)),
        ((35, 151, 22, 49, 172, 3), (69, 151, 56, 86, 172, 12)),
        ((39, 151, 27, 55, 172, 3), (69, 151, 56, 87, 172, 12)),
    ),
    "stationary_cycling": (
        ((39, 127, 29, 56, 144, 12),),
        ((39, 121, 29, 56, 141, 12),),
        ((42, 118, 30, 58, 139, 12),),
        ((43, 126, 30, 59, 146, 12),),
    ),
    "jogging": (
        ((47, 151, 38, 58, 171, 2), (69, 130, 59, 80, 150, 4)),
        ((46, 151, 35, 59, 171, 2), (72, 114, 63, 83, 139, 6)),
        ((46, 151, 35, 60, 171, 2), (68, 124, 58, 80, 145, 5)),
        ((56, 151, 45, 71, 172, 2), (71, 132, 61, 82, 151, 4)),
    ),
    "lateral_raises": (
        ((41, 152, 29, 55, 172, 3), (70, 150, 57, 89, 172, 12)),
        ((43, 152, 28, 56, 172, 3), (70, 150, 57, 89, 172, 12)),
        ((42, 152, 29, 56, 172, 3), (70, 150, 57, 89, 172, 12)),
        ((41, 152, 29, 55, 172, 3), (70, 150, 57, 89, 172, 12)),
    ),
}

# Foreground weights cross the hand at these source-space rectangles. Their
# existing lavender plates are preserved whole, including light rim strokes.
WEIGHTS = {
    "curls": (
        ((19, 105, 54, 122), (78, 104, 102, 121)),
        ((19, 80, 55, 103), (76, 78, 102, 103)),
        ((10, 43, 51, 72), (72, 43, 103, 72)),
        ((19, 105, 54, 122), (78, 104, 102, 122)),
    ),
    "lateral_raises": (
        ((20, 114, 51, 133), (76, 114, 102, 132)),
        ((8, 84, 34, 107), (78, 83, 104, 111)),
        ((4, 64, 30, 87), (81, 65, 107, 91)),
        ((20, 114, 51, 133), (76, 114, 102, 132)),
    ),
}


def body_paint(profile):
    """One authored cluster study, in pixel-sized blocks, for each lighting side."""
    surface = Image.new("RGBA", (36, 70), SHADE)
    draw = ImageDraw.Draw(surface)
    # Shoulder and pectoral planes meet a rib plane with separately lit sides.
    draw.polygon(((5, 0), (26, 0), (31, 11), (28, 26), (24, 35), (28, 50),
                  (34, 69), (5, 69), (2, 55), (7, 37), (8, 26), (2, 15)), fill=TURN)
    draw.polygon(((8, 2), (20, 5), (25, 0), (29, 8), (27, 16), (22, 20),
                  (27, 27), (19, 33), (17, 45), (23, 51), (17, 62), (9, 69),
                  (3, 66), (7, 52), (12, 43), (9, 33), (9, 25), (4, 17)), fill=MID)
    draw.polygon(((2, 9), (7, 5), (11, 9), (18, 11), (17, 17), (13, 19),
                  (7, 19), (3, 16)), fill=SUN)
    draw.polygon(((20, 10), (27, 7), (31, 12), (32, 16), (29, 20),
                  (22, 21), (19, 17)), fill=SUN)
    draw.polygon(((6, 11), (11, 9), (15, 12), (13, 14), (8, 14)), fill=LIGHT)
    draw.polygon(((22, 10), (26, 9), (30, 12), (27, 14), (23, 13)), fill=LIGHT)
    if not profile:
        draw.line(((10, 16), (12, 16)), fill=TURN)
        draw.point((11, 17), fill=SHADE)
    draw.line(((27, 16), (29, 16)), fill=TURN)
    draw.point((28, 17), fill=SHADE)
    draw.line(((4, 19), (8, 21), (12, 21), (17, 19)), fill=SHADE)
    draw.line(((20, 20), (23, 22), (28, 22), (33, 19)), fill=SHADE)
    # Short interrupted abdominal marks prevent a repeated stripe pattern.
    draw.polygon(((9, 22), (15, 22), (16, 28), (12, 31), (9, 29)), fill=SUN)
    draw.polygon(((19, 26), (23, 24), (25, 28), (23, 31), (20, 30)), fill=MID)
    draw.polygon(((10, 31), (16, 32), (16, 37), (11, 38)), fill=SUN)
    draw.polygon(((19, 34), (22, 32), (23, 36), (21, 38)), fill=MID)
    draw.line(((18, 28), (18, 34), (17, 37)), fill=TURN)
    draw.line(((16, 39), (18, 39)), fill=SHADE)
    draw.polygon(((4, 26), (7, 28), (10, 35), (9, 43), (5, 50), (6, 43),
                  (7, 36)), fill=TURN)
    draw.polygon(((12, 40), (16, 43), (19, 47), (19, 52), (15, 54), (9, 51)), fill=SUN)
    # Paint both hip creases into the upper-leg planes.
    draw.polygon(((8, 48), (12, 56), (17, 61), (19, 67), (18, 69), (16, 63),
                  (11, 59), (6, 52)), fill=SHADE)
    draw.polygon(((30, 46), (26, 55), (22, 61), (19, 69), (17, 69), (20, 61),
                  (24, 55)), fill=SHADE)
    draw.polygon(((6, 51), (10, 57), (13, 58), (10, 66), (6, 69), (4, 67)), fill=SUN)
    draw.polygon(((26, 56), (29, 53), (33, 57), (34, 65), (33, 69), (27, 69)), fill=MID)
    draw.line(((15, 66), (17, 65), (19, 67), (20, 69)), fill=SHADE)
    if profile:
        draw.polygon(((1, 22), (8, 27), (15, 31), (13, 36), (9, 42), (2, 44)), fill=SHADE)
        draw.polygon(((4, 42), (11, 37), (19, 39), (24, 44), (20, 49), (14, 53),
                      (7, 52), (2, 48)), fill=MID)
        draw.line(((7, 46), (12, 42), (18, 42), (21, 44)), fill=SUN)
    return surface


def garment_color(red, green, blue):
    fabric = blue >= green - 3 and red - blue < 42 and green <= 229
    inside_ink = red < 75 and green < 46 and blue < 67
    return fabric or inside_ink


def draw_torso(cell, guide, clip, phase):
    art = body_paint(clip == "stationary_cycling")
    source = cell.copy()
    props = WEIGHTS.get(clip, ((), (), (), ()))[phase]
    rows = (0, 22, 40, 55, 69)
    for band, ((y0, l0, r0), (y1, l1, r1)) in enumerate(zip(guide, guide[1:])):
        for y in range(y0, y1 + (band == 3)):
            blend = (y - y0) / (y1 - y0)
            left, right = round(l0 + blend * (l1 - l0)), round(r0 + blend * (r1 - r0))
            art_y = round(rows[band] + blend * (rows[band + 1] - rows[band]))
            for x in range(left - 3, right + 4):
                red, green, blue, alpha = source.getpixel((x, y))
                rim = source.getpixel((x - 1, y))[3] == 0 or source.getpixel((x + 1, y))[3] == 0
                prop = any(ax <= x <= bx and ay <= y <= by for ax, ay, bx, by in props)
                seat = clip == "stationary_cycling" and y >= 105 and x <= 35
                collar = art_y < 7 and (red > blue + 11 or blue < green + 8)
                if alpha and not prop and not seat and not collar and garment_color(red, green, blue):
                    # Preserve the artist's exposed arm, hair, leg, and hold strokes.
                    art_x = max(0, min(35, round((x - left) * 35 / (right - left))))
                    paint = art.getpixel((art_x, art_y))
                    if rim:
                        # The old lavender outfit edge forms part of the silhouette.
                        # Retain its shape with the warm ink used on adjacent skin.
                        cell.putpixel((x, y), INK if red < 88 else DEEP)
                        continue
                    if band == 3:
                        # Continue a short exposed-thigh highlight into the newly
                        # drawn edge where the two planes share a boundary.
                        for offset in (1, 2):
                            neighbour = source.getpixel((x, y + offset))
                            if neighbour[3] and neighbour[0] > 140 and neighbour[0] - neighbour[2] > 52:
                                mix = 4 - offset
                                paint = tuple((fresh * (5 - mix) + old * mix) // 5
                                              for fresh, old in zip(paint, neighbour))
                                break
                    cell.putpixel((x, y), paint)


def draw_foot(cell, guide, profile):
    x, y, left, right, sole, reach = guide
    pixels = ImageDraw.Draw(cell)
    ankle_row = [xx for xx in range(max(left, x - 8), min(right, x + 9))
                 if (sample := cell.getpixel((xx, y - 4)))[3]
                 and sample[0] > sample[2] + 45 and sample[0] > 135]
    if ankle_row:
        x = round(sum(ankle_row) / len(ankle_row))
    if profile:
        # Clear the lavender shoe interior where it crosses this pedal.
        for yy in range(y, sole + 1):
            for xx in range(left, right + 1):
                red, green, blue, alpha = cell.getpixel((xx, yy))
                light_shoe = yy < sole - 2 and blue >= green and red > 114 and green > 75
                if alpha and light_shoe:
                    cell.putpixel((xx, yy), (0, 0, 0, 0))
        sole -= 2
    else:
        for yy in range(y - 3, y + 2):
            for xx in range(left, right + 1):
                red, green, blue, _ = cell.getpixel((xx, yy))
                if garment_color(red, green, blue) or (red - blue < 54 and blue > 120):
                    cell.putpixel((xx, yy), (0, 0, 0, 0))
        pixels.rectangle((left, y + 2, right, sole), fill=(0, 0, 0, 0))
        sole -= 2
    if reach >= 7:
        toe = x + reach
        pixels.polygon(((x - 4, y - 1), (x + 4, y - 1), (x + 3, y + 4), (x + 5, sole - 7),
                        (toe - 2, sole - 5), (toe, sole - 3), (toe - 1, sole - 1),
                        (x + 3, sole), (x - 4, sole - 2), (x - 5, sole - 5),
                        (x - 4, y + 5)), fill=TURN, outline=INK)
        pixels.polygon(((x - 3, y - 1), (x + 3, y - 1), (x + 2, y + 5), (x + 4, sole - 7),
                        (toe - 3, sole - 4), (toe - 2, sole - 3), (x - 2, sole - 3),
                        (x - 3, y + 6)), fill=SUN)
        pixels.line(((x - 1, y + 5), (x + 2, sole - 5), (toe - 4, sole - 4)), fill=LIGHT)
        pixels.point((toe - 3, sole - 3), fill=MID)
    else:
        pixels.polygon(((x - 4, y - 1), (x + 3, y - 1), (x + 4, y + 3), (x + 3, sole - 7),
                        (x + 6, sole - 4), (x + 6, sole - 1), (x + 3, sole),
                        (x - 6, sole - 1), (x - 7, sole - 4), (x - 4, sole - 8)), fill=TURN, outline=INK)
        pixels.polygon(((x - 3, y - 1), (x + 2, y - 1), (x + 2, sole - 7), (x + 4, sole - 3),
                        (x + 2, sole - 2), (x - 5, sole - 2), (x - 5, sole - 4),
                        (x - 3, sole - 7)), fill=SUN)
        pixels.line(((x - 3, sole - 4), (x + 2, sole - 3)), fill=LIGHT)
        pixels.point((x - 3, sole - 2), fill=MID)
        pixels.point((x + 1, sole - 2), fill=MID)
    # Join the ankle over the original sock break with a tapered skin cluster.
    # The upper row samples the existing calf rather than introducing an ink seam.
    bridge_left = min(ankle_row) if ankle_row else x - 3
    bridge_right = max(ankle_row) if ankle_row else x + 3
    pixels.polygon(((bridge_left, y - 3), (bridge_right, y - 3), (x + 3, y + 3),
                    (x - 4, y + 3)), fill=TURN)
    pixels.polygon(((x - 2, y - 3), (x + 2, y - 3), (x + 1, y + 3),
                    (x - 3, y + 3)), fill=SUN)
    pixels.line(((x - 2, y), (x - 2, y + 3)), fill=LIGHT)


def tiny_components(cell):
    """Return opaque islands small enough to be residual single-pixel strokes."""
    alpha = cell.getchannel("A").tobytes()
    left = {index for index, opacity in enumerate(alpha) if opacity >= 128}
    result = set()
    while left:
        start = left.pop()
        pending = deque([start])
        group = [start]
        while pending:
            index = pending.popleft()
            y, x = divmod(index, SIZE[0])
            for yy in range(max(0, y - 1), min(SIZE[1], y + 2)):
                for xx in range(max(0, x - 1), min(SIZE[0], x + 2)):
                    nearby = yy * SIZE[0] + xx
                    if nearby in left:
                        left.remove(nearby)
                        pending.append(nearby)
                        group.append(nearby)
        if len(group) <= 8:
            result.add(frozenset(group))
    return result


def draw_exercise(cell, clip, step):
    """Draw the exercise's unclothed body within the original animated design."""
    if cell.size != SIZE or clip not in TORSOS or not 0 <= step < len(PHASES):
        raise ValueError("Expected a native 112 × 176 exercise frame and its clip step")
    phase = PHASES[step]
    result = cell.convert("RGBA")
    profile = clip == "stationary_cycling"
    draw_torso(result, TORSOS[clip][phase], clip, phase)
    for foot in FEET[clip][phase]:
        draw_foot(result, foot, profile)
    for group in tiny_components(result) - tiny_components(cell):
        for index in group:
            y, x = divmod(index, SIZE[0])
            result.putpixel((x, y), (0, 0, 0, 0))
    return result
