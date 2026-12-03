"""Native-pixel body layers for MIA's approved idle and speaking poses."""

import numpy as np
from PIL import Image, ImageDraw


SIZE = (112, 176)
OUTLINE = (71, 35, 30)
DEEP_SHADOW = (137, 67, 51)
SHADOW = (178, 95, 75)
MID_SHADOW = (216, 115, 59)
MID_TONE = (240, 152, 80)
LIGHT = (252, 182, 104)
HIGHLIGHT = (253, 203, 125)

# Native points on the approved quarter-turn sprite. The other authored
# poses register these body planes to slightly different hip and rib positions.
TORSO_PROFILES = {
    "idle": (0, 0, 0),
    "breath": (0, -1, 0),
    "offer": (-8, 0, -8),
    "raise": (-10, 0, -9),
    "present": (-9, 1, -9),
}

BODY_EDGE = (
    (54, 49), (59, 48), (65, 49), (71, 52), (75, 56), (79, 60), (81, 64),
    (80, 68), (77, 71), (75, 76), (75, 81), (77, 86), (79, 92), (80, 100),
    (79, 109), (77, 115), (67, 117), (63, 115), (61, 111), (58, 115),
    (53, 117), (44, 115), (42, 111), (42, 103), (43, 98), (45, 92),
    (49, 86), (51, 81), (51, 76), (48, 69), (46, 65), (47, 60), (50, 55),
)

# These are separate native silhouette and value clusters. They share the
# warm color swatches sampled from the approved exposed arm and leg artwork.
BODY_PLANES = (
    (MID_SHADOW, ((51, 55), (58, 51), (64, 50), (71, 53), (77, 58), (79, 62),
                  (79, 67), (75, 71), (73, 76), (74, 84), (77, 89), (78, 98),
                  (78, 108), (77, 114), (68, 116), (64, 114), (61, 109), (58, 114),
                  (52, 116), (45, 114), (43, 108), (44, 98), (46, 92), (51, 86),
                  (53, 81), (52, 74), (48, 65), (49, 59))),
    (MID_TONE, ((53, 52), (63, 50), (67, 52), (66, 56), (59, 61), (54, 66),
                (50, 65), (50, 58))),
    (MID_TONE, ((59, 58), (63, 55), (68, 56), (72, 60), (72, 64), (68, 69),
                (63, 70), (58, 68), (55, 65), (55, 62))),
    (MID_SHADOW, ((75, 57), (79, 62), (79, 66), (75, 68), (73, 67), (74, 63))),
    (SHADOW, ((54, 65), (57, 68), (61, 70), (66, 71), (71, 69), (72, 70),
              (67, 73), (61, 73), (56, 71), (53, 68))),
    (LIGHT, ((59, 59), (64, 57), (68, 59), (69, 62), (67, 65), (64, 67),
             (60, 67), (57, 65), (57, 63))),
    (HIGHLIGHT, ((60, 60), (64, 59), (66, 61), (64, 63), (60, 63), (59, 62))),
    (MID_TONE, ((74, 59), (77, 61), (78, 64), (76, 66), (74, 65), (74, 62))),
    (HIGHLIGHT, ((74, 60), (76, 61), (76, 63), (74, 62))),
    (MID_TONE, ((57, 71), (63, 74), (69, 72), (72, 72), (73, 78), (71, 82),
                (72, 85), (74, 91), (73, 96), (69, 101), (65, 102), (61, 99),
                (57, 95), (56, 90), (56, 85), (54, 81), (55, 76))),
    (LIGHT, ((58, 74), (62, 75), (63, 79), (61, 83), (58, 83), (57, 80))),
    (LIGHT, ((66, 75), (69, 74), (70, 78), (68, 82), (65, 81))),
    (LIGHT, ((58, 86), (60, 84), (63, 87), (63, 90), (60, 92), (58, 90))),
    (LIGHT, ((66, 85), (70, 83), (71, 88), (70, 92), (66, 92), (64, 90))),
    (SHADOW, ((64, 80), (65, 84), (64, 88), (65, 92), (64, 94), (63, 91),
              (63, 87), (63, 83))),
    (MID_TONE, ((51, 88), (55, 89), (58, 94), (57, 100), (54, 105), (52, 112),
                (48, 115), (44, 113), (44, 105), (47, 95))),
    (LIGHT, ((49, 94), (52, 93), (55, 95), (54, 100), (51, 105), (49, 111),
             (45, 112), (46, 105), (47, 99))),
    (MID_TONE, ((72, 99), (76, 96), (77, 101), (76, 109), (74, 115), (69, 116),
                (67, 113), (67, 108))),
    (LIGHT, ((72, 101), (75, 100), (76, 103), (74, 109), (72, 113), (69, 113),
             (70, 106))),
    (SHADOW, ((58, 98), (63, 102), (66, 101), (69, 98), (68, 102), (65, 105),
              (64, 111), (62, 113), (60, 111), (60, 106))),
    (DEEP_SHADOW, ((62, 106), (63, 108), (62, 112), (61, 111), (61, 109))),
)

# The feet have separate native sole and toe planes. Their origin is the
# ankle contact already painted in each approved frame.
NEAR_FOOT = ((-5, -2), (5, -2), (5, 3), (4, 6), (5, 8), (7, 10), (7, 13),
             (4, 15), (-6, 15), (-9, 13), (-9, 11), (-6, 6), (-5, 3))
FAR_FOOT = ((-4, -2), (5, -2), (5, 2), (7, 6), (10, 8), (15, 10), (16, 12),
            (14, 14), (10, 15), (1, 14), (-6, 11), (-7, 8), (-6, 3))

FAR_WRISTS = {
    "idle": ((81, 89), (87, 88), (88, 93), (82, 95)),
    "breath": ((81, 89), (87, 88), (88, 93), (82, 95)),
    "offer": ((73, 69), (78, 63), (83, 67), (80, 73)),
    "raise": ((76, 64), (81, 58), (86, 62), (82, 69)),
    "present": ((80, 75), (86, 73), (89, 78), (84, 83)),
}


def _draw_feet(paint, source):
    source_ink = np.asarray(source.getchannel("A")) >= 128
    for column, outline in ((slice(12, 48), NEAR_FOOT), (slice(48, 89), FAR_FOOT)):
        candidates = np.flatnonzero(source_ink[147, column]) + column.start
        if not candidates.size:
            raise ValueError("The illustrated conversation cell is missing an ankle landmark")
        ankle = (int(np.median(candidates)), 150)

        def place(points):
            return [(ankle[0] + x, ankle[1] + y) for x, y in points]

        paint.polygon(place(outline), fill=MID_SHADOW, outline=OUTLINE)
        if outline == NEAR_FOOT:
            highlight = ((-3, 0), (3, 0), (2, 4), (2, 8), (5, 12), (2, 13),
                         (-6, 13), (-6, 11), (-4, 7))
            paint.polygon(place(highlight), fill=LIGHT)
            paint.line(place(((-5, 11), (-6, 13), (-6, 14))), fill=SHADOW)
            paint.line(place(((-1, 12), (-2, 14))), fill=MID_SHADOW)
            paint.line(place(((1, 12), (2, 14))), fill=MID_SHADOW)
            paint.point(place(((4, 13), (5, 13))), fill=HIGHLIGHT)
        else:
            highlight = ((-3, 0), (2, 0), (3, 5), (6, 8), (12, 10), (14, 11),
                         (12, 13), (6, 13), (0, 11), (-3, 7))
            paint.polygon(place(highlight), fill=LIGHT)
            paint.line(place(((8, 12), (11, 12), (13, 11))), fill=HIGHLIGHT)
            paint.point(place(((10, 14), (13, 13), (14, 12))), fill=SHADOW)
        for offset in range(-4, 5):
            for y in (148, 149):
                x = ankle[0] + offset
                sample = source.getpixel((x, y - 2))
                red, green, blue, opacity = sample
                if opacity == 255 and red - blue > 31 and green - blue > 10:
                    paint.point((x, y), fill=sample)
                else:
                    shade = MID_SHADOW if offset > 1 else LIGHT
                    paint.point((x, y), fill=shade)


def draw_conversation(cell, clip, step):
    """Redraw the skin covered by the approved gym outfit on the native pixel grid."""
    if cell.size != SIZE or clip not in {"idle", "talk0", "talk1", "talk2", "talk3"} or not 0 <= step < 4:
        raise ValueError("Expected a native 112×176 idle or speech cell")
    profile = ("idle", "idle", "breath", "breath")[step] if clip == "idle" else (
        "idle", "offer", "raise", "present")[step]
    chest, elevation, pelvis = TORSO_PROFILES[profile]

    def register(points):
        return [(x + (chest if y < 80 else pelvis), y + (elevation if y < 83 else 0)) for x, y in points]

    source = cell.convert("RGBA")
    pixels = np.array(source)
    y, x = np.indices(pixels.shape[:2])
    red, green, blue = pixels[:, :, :3].astype(np.int16).transpose(2, 0, 1)
    garment = Image.new("1", SIZE)
    ImageDraw.Draw(garment).polygon(register((
        (52, 52), (66, 50), (76, 52), (80, 58), (81, 64), (79, 70), (76, 77),
        (77, 83), (80, 91), (82, 110), (77, 115), (44, 115), (40, 112),
        (42, 98), (46, 87), (48, 78), (46, 67), (48, 60),
    )), fill=1)
    warm_skin = (red - blue > 31) & (green - blue > 10) & (red >= 107)
    hip_hand = (y >= 77) & (y <= 90) & (x >= 45 + chest) & (x <= 61 + chest) & warm_skin
    upper_and_thigh_skin = ((y <= 57) | (y >= 109)) & warm_skin & (red >= 146)
    protect = hip_hand | upper_and_thigh_skin
    pixels[np.asarray(garment, dtype=bool) & ~protect] = 0
    pixels[y >= 150] = 0
    body = Image.fromarray(pixels)

    anatomy = Image.new("RGBA", SIZE)
    paint = ImageDraw.Draw(anatomy)
    paint.polygon(register(BODY_EDGE), fill=DEEP_SHADOW)
    for shade, points in BODY_PLANES:
        paint.polygon(register(points), fill=shade)
    paint.line(register(BODY_EDGE[:16]), fill=OUTLINE)
    paint.line(register(BODY_EDGE[23:] + BODY_EDGE[:1]), fill=OUTLINE)
    paint.line(register(((48, 115), (53, 116), (55, 115))), fill=MID_TONE)
    paint.line(register(((67, 115), (71, 116), (75, 115))), fill=MID_TONE)
    # Foreshortening leaves a narrower pigment cluster on the far side.
    paint.line(register(((67, 64), (69, 64))), fill=SHADOW)
    paint.point(register(((68, 65), (71, 53))), fill=MID_SHADOW)
    paint.point(register(((68, 64), (77, 64), (65, 91))), fill=DEEP_SHADOW)
    paint.point(register(((76, 64), (69, 63))), fill=SHADOW)
    paint.line(register(((55, 79), (58, 79), (61, 82), (60, 85), (57, 88))), fill=DEEP_SHADOW)
    _draw_feet(paint, source)
    body.alpha_composite(anatomy)

    # Preserve the foreground hand, neck, and the original lower-thigh ink.
    ink = np.array(source)
    restore = protect & (y < 147) & np.asarray(garment, dtype=bool)
    ink[~restore] = 0
    body.alpha_composite(Image.fromarray(ink))

    # The wrist planes sit between existing arms and hands. Paint only the
    # pixels occupied by the original bracelet and retain the arm contours.
    wrists = Image.new("1", SIZE)
    wrist_paint = ImageDraw.Draw(wrists)
    wrist_paint.polygon(register(((41, 78), (47, 77), (52, 81), (48, 87), (44, 86))), fill=1)
    wrist_paint.polygon(FAR_WRISTS[profile], fill=1)
    bracelet = np.asarray(wrists, dtype=bool) & (blue > green + 5) & (blue > red - 14) & (pixels[:, :, 3] != 0)
    joined = np.array(body)
    joined[bracelet, :3] = MID_SHADOW
    joined[bracelet & (red >= 85), :3] = MID_TONE
    joined[bracelet & (red >= 143), :3] = LIGHT
    body = Image.fromarray(joined)
    return body
