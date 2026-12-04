"""Rider and equipment layers for the two illustrated cycling clips."""

from math import cos, hypot, sin, sqrt, tau

from PIL import Image, ImageDraw, ImageFilter

from tools.mia_exercise_pixels import SIZE, paint_triangle, place, polygon_layer


INK = "#241d2c"
DARK = "#3b3046"
MID = "#65556e"
LIGHT = "#aa96ac"
GLINT = "#dac5cf"
CRANK = (57, 137)

# The source-side cross-sections follow the painted thigh, knee and shin.
# Pair ordering keeps the highlighted side continuous through the bend.
LEG_BANDS = (
    ((36, 89), (34, 108)),
    ((50, 89), (45, 111)),
    ((64, 97), (47, 110)),
    ((56, 116), (40, 110)),
    ((47, 126), (36, 121)),
)
LEG_OUTLINE = (
    (36, 91), (43, 90), (51, 91), (57, 93), (62, 97), (64, 101), (63, 106),
    (59, 112), (54, 119), (48, 126), (41, 126), (36, 123), (38, 117), (42, 112),
    (44, 107), (38, 106), (34, 103), (34, 98),
)
SHOE_CONTACT = (44, 135)


def rider_leg(source):
    """Keep the painted muscle and outline while excluding the old drive train."""
    raw = polygon_layer(source, LEG_OUTLINE)
    rgba = raw.tobytes()
    pixels = [tuple(rgba[i:i + 4]) for i in range(0, len(rgba), 4)]
    skin = Image.new("L", SIZE)
    skin.putdata([255 if a and r > 105 and r > b + 27 and g > b + 8 else 0
                  for r, g, b, a in pixels])
    edge = skin.filter(ImageFilter.MaxFilter(3))
    leg = Image.new("RGBA", SIZE)
    leg.putdata([((73, 34, 33, a) if not skin_pixel and r < b + 7 else (r, g, b, a))
                 if keep else (0, 0, 0, 0)
                 for (r, g, b, a), skin_pixel, keep in zip(pixels, skin.tobytes(), edge.tobytes())])
    return leg


def shadow(layer):
    channels = layer.split()
    colors = tuple(channel.point(lambda value: round(value * .78)) for channel in channels[:3])
    return Image.merge("RGBA", (*colors, channels[3]))


def knee_point(hip, ankle):
    dx, dy = ankle[0] - hip[0], ankle[1] - hip[1]
    distance = hypot(dx, dy)
    length = 24
    along = min(length - 1, distance / 2)
    rise = sqrt(length * length - along * along)
    x, y = dx / distance, dy / distance
    return hip[0] + along * x + rise * y, hip[1] + along * y - rise * x


def cross_section(origin, start, end, width):
    dx, dy = end[0] - start[0], end[1] - start[1]
    scale = width / hypot(dx, dy)
    x, y = origin
    return (x + dy * scale, y - dx * scale), (x - dy * scale, y + dx * scale)


def between(start, end, amount):
    return tuple(a + (b - a) * amount for a, b in zip(start, end))


def pedal_point(angle, far):
    phase = angle + (tau / 2 if far else 0)
    return CRANK[0] + 13 * cos(phase) + far, CRANK[1] + 12 * sin(phase) - 3 * far


def pedal_leg(pixels, shoe, contact, far):
    hip = (36, 99) if far else (41, 99)
    ankle = (contact[0] - 3, contact[1] - 12)
    knee = knee_point(hip, ankle)
    scale = .87 if far else 1
    sections = (
        cross_section(hip, hip, knee, 8 * scale),
        cross_section(between(hip, knee, .48), hip, knee, 9 * scale),
        cross_section(knee, hip, ankle, 7.5 * scale),
        cross_section(between(knee, ankle, .57), knee, ankle, 6 * scale),
        cross_section(ankle, knee, ankle, 4.3 * scale),
    )
    result = Image.new("RGBA", SIZE)
    for (p, q), (r, s), (a, b), (c, d) in zip(LEG_BANDS, LEG_BANDS[1:], sections, sections[1:]):
        paint_triangle(result, pixels, (p, q, r), (a, b, c))
        paint_triangle(result, pixels, (q, s, r), (b, d, c))
    place(result, shoe, SHOE_CONTACT, contact)
    return result


def tube(draw, start, end, width):
    draw.line((start, end), fill=INK, width=width + 2)
    draw.line((start, end), fill=MID, width=width)
    draw.line(((start[0] - 1, start[1] - 1), (end[0] - 1, end[1] - 1)), fill=LIGHT)


def wheel(draw, x, y, radius, phase):
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=INK)
    draw.ellipse((x - radius + 1, y - radius + 1, x + radius - 1, y + radius - 1),
                 outline=DARK, width=2)
    draw.ellipse((x - radius + 3, y - radius + 3, x + radius - 3, y + radius - 3),
                 fill=(0, 0, 0, 0), outline=MID, width=2)
    draw.arc((x - radius + 2, y - radius + 2, x + radius - 2, y + radius - 2), 191, 302, fill=LIGHT)
    for i in range(8):
        angle = phase + i * tau / 8
        dx, dy = round((radius - 5) * cos(angle)), round((radius - 5) * sin(angle))
        draw.line((x, y, x + dx, y + dy), fill=MID if i % 3 == 0 else DARK)
    draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=DARK, outline=INK)
    draw.point((x - 1, y - 1), fill=GLINT)


def frame_tubes(road, saddle):
    frame = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(frame)
    if road:
        front, seat, rear = (80, 106), (34, 108), (23, 150)
        for start, end, width in (((85, 84), front, 4), (front, (88, 149), 4),
                                  (front, CRANK, 5), (front, seat, 5), (seat, CRANK, 5),
                                  (seat, rear, 3), (rear, CRANK, 3)):
            tube(draw, start, end, width)
        draw.line((24, 148, 55, 132), fill="#554458", width=2)
        draw.line((25, 152, 57, 140), fill="#a18197")
        draw.rectangle((30, 108, 38, 114), fill=DARK)
        frame.alpha_composite(saddle)
    else:
        # Extend the source trainer's tubes through the area hidden by
        # the old unmoving shoe and thigh.
        tube(draw, (31, 107), CRANK, 7)
        tube(draw, (29, 146), CRANK, 5)
        tube(draw, CRANK, (73, 129), 4)
    x, y = CRANK
    draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=INK, outline=MID, width=2)
    draw.arc((x - 4, y - 4, x + 4, y + 4), 180, 300, fill=LIGHT)
    return frame


def crank_arm(frame, contact, far):
    x, y = map(round, contact)
    draw = ImageDraw.Draw(frame)
    draw.line((*CRANK, x, y), fill=INK, width=4)
    draw.line((*CRANK, x, y), fill=DARK if far else LIGHT, width=2)
    draw.line((x - 5, y, x + 5, y), fill=INK, width=3)
    draw.line((x - 4, y, x + 4, y), fill=MID if far else LIGHT)


def cycling_clips(cells):
    source = cells[60]
    rider = polygon_layer(source, ((0, 0), (111, 0), (111, 85), (74, 92), (56, 91),
                                    (43, 92), (37, 96), (36, 104), (31, 107), (14, 109), (0, 100)))
    shoe = polygon_layer(source, ((38, 121), (44, 120), (48, 123), (49, 127),
                                   (51, 130), (52, 133), (48, 138), (40, 139),
                                   (35, 136), (32, 132), (33, 127)))
    saddle = polygon_layer(source, ((10, 102), (33, 102), (39, 105), (41, 110),
                                     (32, 113), (11, 113), (7, 109), (7, 105)))
    trainer = polygon_layer(source, ((7, 101), (31, 104), (35, 111), (33, 121),
                                      (31, 127), (30, 132), (28, 135), (31, 142),
                                      (63, 142), (76, 151), (79, 157), (12, 170), (0, 170), (0, 146)))
    trainer.alpha_composite(polygon_layer(source, (
        (70, 92), (83, 94), (86, 105), (88, 111), (96, 115), (104, 129),
        (106, 145), (103, 156), (106, 161), (107, 166), (102, 170), (83, 171),
        (77, 164), (77, 157), (60, 154), (60, 150), (65, 140), (72, 133),
        (73, 121), (67, 117), (71, 110),
    )))
    leg = rider_leg(source)
    far_leg, far_shoe = shadow(leg), shadow(shoe)
    result = {}
    for road, clip in ((False, "stationary_cycling"), (True, "cycling")):
        tubes = frame_tubes(road, saddle)
        frames = []
        for step in range(8):
            phase = -tau * step / 8
            if road:
                frame = Image.new("RGBA", SIZE)
                draw = ImageDraw.Draw(frame)
                wheel(draw, 23, 150, 19, phase)
                wheel(draw, 88, 149, 20, phase)
            else:
                frame = trainer.copy()
            back, front = pedal_point(phase, True), pedal_point(phase, False)
            crank_arm(frame, back, True)
            frame.alpha_composite(pedal_leg(far_leg, far_shoe, back, True))
            frame.alpha_composite(tubes)
            frame.alpha_composite(rider)
            crank_arm(frame, front, False)
            frame.alpha_composite(pedal_leg(leg, shoe, front, False))
            frames.append(frame)
        result[clip] = frames
    return result
