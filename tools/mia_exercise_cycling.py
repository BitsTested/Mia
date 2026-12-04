"""Rider and equipment layers for the two illustrated cycling clips."""

from math import atan2, cos, degrees, hypot, sin, sqrt, tau

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from tools.mia_exercise_pixels import (SIZE, paint_triangle, polygon_layer, polygon_mask,
                                       pose_segment, shade, turn)


INK = "#241d2c"
DARK = "#3b3046"
MID = "#65556e"
LIGHT = "#aa96ac"
GLINT = "#dac5cf"
CRANK = (57, 137)
FAR_CRANK = (52, 134)

# These cross-sections sample the painted near thigh, knee and shin. The
# darker second leg and the original frame run immediately outside this crop.
LEG_BANDS = (
    ((39, 91), (36, 106)),
    ((51, 93), (46, 102)),
    ((61, 98), (51, 103)),
    ((56, 110), (43, 111)),
    ((47, 123), (39, 122)),
)
LEG_OUTLINE = (
    (36, 92), (41, 90), (51, 92), (58, 95), (61, 98), (61, 103), (58, 109),
    (53, 116), (47, 124), (41, 124), (38, 122), (40, 115), (43, 108),
    (46, 104), (39, 106), (35, 105), (35, 96),
)
SHOE_CONTACT = (49, 138)
SHOE_ANKLE = (42, 124)
NEAR_GRIP, FAR_GRIP = (83, 80), (96, 75)


def rider_leg(source):
    """Extend the painted colors under the new outline, free of old hardware."""
    raw = polygon_layer(source, LEG_OUTLINE)
    keep = {}
    box = (33, 88, 65, 127)
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            r, g, b, a = raw.getpixel((x, y))
            if a and r > 125 and r > b + 27 and g > b + 8:
                keep[x, y] = (r, g, b, a)
    texture = Image.new("RGBA", SIZE)
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            color = keep.get((x, y))
            if color is None:
                nearest = min(keep, key=lambda point: (point[0] - x) ** 2 + (point[1] - y) ** 2)
                color = keep[nearest]
            texture.putpixel((x, y), color)
    return texture


def knee_point(hip, ankle, far):
    dx, dy = ankle[0] - hip[0], ankle[1] - hip[1]
    distance = hypot(dx, dy)
    thigh, shin = (23, 22) if far else (24, 23)
    along = (thigh ** 2 - shin ** 2 + distance ** 2) / (2 * distance)
    rise = sqrt(thigh ** 2 - along ** 2)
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
    x, y = FAR_CRANK if far else CRANK
    return round(x + 12 * cos(phase)), round(y + 11 * sin(phase))


def pedal_leg(pixels, shoe, contact, angle, far):
    hip = (42, 100) if far else (38, 99)
    pitch = 9 * sin(angle + (tau / 2 if far else 0))
    offset = (SHOE_ANKLE[0] - SHOE_CONTACT[0], SHOE_ANKLE[1] - SHOE_CONTACT[1])
    ankle = turn(contact, hypot(*offset), degrees(atan2(offset[1], offset[0])) + pitch)
    knee = knee_point(hip, ankle, far)
    scale = .82 if far else 1
    sections = (
        cross_section(hip, hip, knee, 7.5 * scale),
        cross_section(between(hip, knee, .50), hip, knee, 7.5 * scale),
        cross_section(knee, hip, ankle, 7 * scale),
        cross_section(between(knee, ankle, .56), knee, ankle, 5.5 * scale),
        cross_section(ankle, knee, ankle, 3.8 * scale),
    )
    # Round the calf and kneecap corners inside the painted mesh. The two
    # end sections remain squared because the shorts and shoe cover them.
    contour = []
    for side, bands in ((0, sections), (1, sections[::-1])):
        points = [pair[side] for pair in bands]
        contour.append(points[0])
        for previous, corner, following in zip(points, points[1:], points[2:]):
            contour.extend((between(corner, previous, .24), between(corner, following, .24)))
        contour.append(points[-1])
    outline = polygon_mask(contour)
    painted = Image.new("RGBA", SIZE)
    for (p, q), (r, s), (a, b), (c, d) in zip(LEG_BANDS, LEG_BANDS[1:], sections, sections[1:]):
        paint_triangle(painted, pixels, (p, q, r), (a, b, c))
        paint_triangle(painted, pixels, (q, s, r), (b, d, c))
    # Integer rounding at a folded knee can leave an unsampled texel inside
    # the contour. Use the neighboring paint where those triangle edges meet.
    missing = ImageChops.subtract(outline, painted.getchannel("A"))
    box = missing.getbbox()
    if box:
        for y in range(box[1], box[3]):
            for x in range(box[0], box[2]):
                if missing.getpixel((x, y)):
                    neighbors = [painted.getpixel((x + dx, y + dy))
                                 for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1),
                                                (-1, -1), (1, -1), (-1, 1), (1, 1))]
                    color = next((pixel for pixel in neighbors if pixel[3]), None)
                    if color:
                        painted.putpixel((x, y), color)
    # A continuous warm outline replaces the old edges carried inside the mesh.
    result = Image.new("RGBA", SIZE, "#493129" if far else "#70412d")
    rim = outline.filter(ImageFilter.MaxFilter(3))
    result.putalpha(ImageChops.lighter(outline, ImageChops.offset(rim, 0, 1)))
    painted.putalpha(ImageChops.multiply(painted.getchannel("A"), outline))
    result.alpha_composite(painted)
    result.alpha_composite(pose_segment(shoe, SHOE_CONTACT, SHOE_ANKLE, contact, ankle))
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
    axle = FAR_CRANK if far else CRANK
    draw.line((*axle, x, y), fill=INK, width=4)
    draw.line((*axle, x, y), fill=DARK if far else LIGHT, width=2)
    draw.line((x - 6, y + 1, x + 5, y + 1), fill=INK, width=3)
    draw.line((x - 5, y + 1, x + 4, y + 1), fill=MID if far else LIGHT)


def handlebars():
    """Two separate grip tubes, each passing behind its rider's fingers."""
    bars = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(bars)
    for grip, base, tip in ((FAR_GRIP, (78, 90), (100, 71)),
                            (NEAR_GRIP, (69, 89), (89, 74))):
        bend = (grip[0] - 7, grip[1] + 8)
        for start, end in ((base, bend), (bend, grip), (grip, tip)):
            tube(draw, start, end, 4)
        draw.ellipse((tip[0] - 2, tip[1] - 2, tip[0] + 2, tip[1] + 2), fill=MID, outline=INK)
        draw.point((tip[0] - 1, tip[1] - 1), fill=LIGHT)
    return bars


def seated_rider(source):
    rider = polygon_layer(source, ((0, 0), (111, 0), (111, 66), (81, 71), (75, 76),
                                    (75, 83), (71, 86), (62, 88), (53, 88), (43, 90),
                                    (38, 91), (34, 97), (34, 103), (31, 107), (14, 109), (0, 100)))
    # The near forearm and its wristband come from the seated pose. Give the
    # far forearm its own path to the second grip so the two hands read apart.
    front = polygon_layer(source, ((43, 63), (53, 64), (59, 72), (63, 77), (71, 77),
                                   (77, 78), (79, 82), (77, 85), (69, 88), (58, 88),
                                   (50, 84), (47, 76)))
    arm = polygon_layer(source, ((54, 77), (58, 76), (63, 78), (69, 79), (71, 80), (70, 84),
                                  (65, 85), (58, 85), (54, 83)))
    rider.alpha_composite(shade(pose_segment(arm, (55, 81), (70, 81), (72, 74), FAR_GRIP, .75), .84))
    rider.alpha_composite(handlebars())
    rider.alpha_composite(front)
    draw = ImageDraw.Draw(rider)
    draw.line(((40, 91), (37, 94), (35, 99), (35, 103), (36, 105)), fill="#4b3442")
    for (x, y), colors in ((FAR_GRIP, ("#4e2829", "#ac674d", "#e5a167", "#f5be81")),
                          (NEAR_GRIP, ("#53302c", "#c87c55", "#ffbf7a", "#ffe0a0"))):
        ink, palm_shadow, skin, light = colors
        draw.polygon(((x - 5, y - 1), (x - 2, y - 4), (x + 2, y - 4), (x + 4, y - 2),
                      (x + 4, y + 1), (x + 1, y + 3), (x - 2, y + 3), (x - 5, y + 1)), fill=ink)
        draw.polygon(((x - 4, y - 1), (x - 1, y - 3), (x + 2, y - 3), (x + 3, y - 1),
                      (x + 2, y + 2), (x - 2, y + 2), (x - 4, y + 1)), fill=palm_shadow)
        draw.line((x - 3, y - 1, x + 1, y - 2), fill=skin, width=2)
        draw.point((x + 1, y - 2), fill=light)
        draw.point((x + 2, y), fill=skin)
    return rider


def cycling_clips(cells):
    source = cells[60]
    rider = seated_rider(source)
    shoe = polygon_layer(source, ((38, 123), (42, 122), (46, 123), (49, 127),
                                   (54, 129), (56, 132), (56, 135), (52, 138), (47, 139),
                                   (42, 139), (38, 137), (34, 135), (32, 133), (33, 129)))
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
    far_leg, far_shoe = shade(leg, .67), shade(shoe, .69)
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
            frame.alpha_composite(tubes)
            crank_arm(frame, back, True)
            frame.alpha_composite(pedal_leg(far_leg, far_shoe, back, phase, True))
            crank_arm(frame, front, False)
            frame.alpha_composite(pedal_leg(leg, shoe, front, phase, False))
            frame.alpha_composite(rider)
            frames.append(frame)
        result[clip] = frames
    return result
