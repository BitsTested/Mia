"""Rider and equipment layers for the two illustrated cycling clips."""

from math import atan2, cos, degrees, hypot, sin, sqrt, tau

from PIL import Image, ImageDraw

from tools.mia_exercise_limb import ARM_PAINT, ARM_PROFILE, limb_layer, paint_samples
from tools.mia_exercise_pixels import SIZE, polygon_layer, pose_segment, shade, turn


INK = "#241d2c"
DARK = "#3b3046"
MID = "#65556e"
LIGHT = "#aa96ac"
GLINT = "#dac5cf"
CRANK = (57, 137)
FAR_CRANK = (52, 134)
# Place the seated art higher over the same bottom bracket so the rider can
# extend through the lower part of the stroke without locking either knee.
RIDER_OFFSET = (2, -9)

# Cross-sections through the illustrated quads, patella, calf and ankle.
LEG_PAINT = (
    ((38, 93), (37, 104)), ((43, 92), (42, 103)), ((49, 94), (47, 102)),
    ((55, 96), (52, 105)), ((60, 99), (50, 109)), ((57, 107), (46, 110)),
    ((53, 113), (43, 114)), ((49, 119), (40, 119)), ((45, 122), (41, 122)),
)
LEG_PROFILE = (
    (0, 7.9, 8.5), (.13, 8.8, 9.3), (.25, 8.4, 8.6), (.36, 7.1, 7.2),
    (.48, 5.7, 4.6), (.54, 5.6, 4.7), (.61, 5.0, 6.7), (.71, 4.6, 7.1),
    (.83, 3.9, 5.4), (.93, 3.1, 3.8), (1, 3.1, 3.4),
)
HIPS = ((36, 97), (40, 96))
LEG_LENGTHS = ((25.5, 23.5), (24, 22.5))
SHOE_CONTACT = (49, 138)
SHOE_ANKLE = (42, 124)
NEAR_GRIP, FAR_GRIP = (83, 80), (96, 75)


def knee_point(hip, ankle, lengths):
    dx, dy = ankle[0] - hip[0], ankle[1] - hip[1]
    distance = hypot(dx, dy)
    thigh, shin = lengths
    along = (thigh ** 2 - shin ** 2 + distance ** 2) / (2 * distance)
    rise = sqrt(thigh ** 2 - along ** 2)
    x, y = dx / distance, dy / distance
    return hip[0] + along * x + rise * y, hip[1] + along * y - rise * x


def pedal_point(angle, far):
    phase = angle + (tau / 2 if far else 0)
    x, y = FAR_CRANK if far else CRANK
    return round(x + 12 * cos(phase)), round(y + 11 * sin(phase))


def pedal_joints(angle, far):
    contact = pedal_point(angle, far)
    hip = tuple(a + b for a, b in zip(HIPS[far], RIDER_OFFSET))
    pitch = 9 * sin(angle + (tau / 2 if far else 0))
    offset = (SHOE_ANKLE[0] - SHOE_CONTACT[0], SHOE_ANKLE[1] - SHOE_CONTACT[1])
    ankle = turn(contact, hypot(*offset), degrees(atan2(offset[1], offset[0])) + pitch)
    return (hip, knee_point(hip, ankle, LEG_LENGTHS[far]), ankle), contact


def pedal_leg(paint, shoe, angle, far):
    joints, contact = pedal_joints(angle, far)
    result = limb_layer(joints, paint, LEG_PROFILE, scale=.88 if far else 1,
                        exposure=.69 if far else 1, hem=.19, round_joint=.28)
    result.alpha_composite(pose_segment(shoe, SHOE_CONTACT, SHOE_ANKLE, contact, joints[-1]))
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
        front, seat, rear = (80, 106), (36, 99), (23, 150)
        for start, end, width in (((87, 75), front, 4), (front, (88, 149), 4),
                                  (front, CRANK, 5), (front, seat, 5), (seat, CRANK, 5),
                                  (seat, rear, 3), (rear, CRANK, 3)):
            tube(draw, start, end, width)
        draw.line((24, 148, 55, 132), fill="#554458", width=2)
        draw.line((25, 152, 57, 140), fill="#a18197")
        draw.rectangle((32, 99, 40, 105), fill=DARK)
    else:
        # Extend the source trainer's tubes through the area hidden by
        # the old unmoving shoe and thigh.
        tube(draw, (34, 100), (30, 121), 5)
        tube(draw, (80, 81), (79, 106), 5)
        tube(draw, (31, 107), CRANK, 7)
        tube(draw, (29, 146), CRANK, 5)
        tube(draw, CRANK, (73, 129), 4)
    x, y = CRANK
    draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=INK, outline=MID, width=2)
    draw.arc((x - 4, y - 4, x + 4, y + 4), 180, 300, fill=LIGHT)
    frame.alpha_composite(saddle, RIDER_OFFSET)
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


def seated_rider(source, paint):
    # Preserve the illustrated near shoulder, elbow and wristband. The other
    # arm curves from behind the torso to the farther bar in a single piece.
    arm_joints = (58, 68), (75, 76.5), (93.5, 75)
    rider = limb_layer(arm_joints, paint, ARM_PROFILE, scale=.83, exposure=.78)
    core = polygon_layer(source, ((0, 0), (111, 0), (111, 64), (76, 64), (66, 67), (63, 74),
                                   (65, 80), (66, 85), (62, 88), (53, 88), (43, 90),
                                   (38, 91), (34, 97), (34, 103), (31, 107), (14, 109), (0, 100)))
    front = polygon_layer(source, ((43, 63), (53, 64), (59, 72), (63, 77), (71, 77),
                                   (77, 78), (79, 82), (77, 85), (69, 88), (58, 88),
                                   (50, 84), (47, 76)))
    rider.alpha_composite(core)
    rider.alpha_composite(handlebars())
    rider.alpha_composite(front)
    draw = ImageDraw.Draw(rider)
    for (x, y), colors in ((FAR_GRIP, ("#4e2829", "#ac674d", "#e5a167", "#f5be81")),
                          (NEAR_GRIP, ("#53302c", "#c87c55", "#ffbf7a", "#ffe0a0"))):
        ink, palm_shadow, skin, light = colors
        draw.polygon(((x - 5, y - 1), (x - 2, y - 4), (x + 2, y - 4), (x + 4, y - 2),
                      (x + 4, y + 1), (x + 1, y + 3), (x - 2, y + 3), (x - 5, y + 1)), fill=ink)
        draw.polygon(((x - 4, y - 1), (x - 1, y - 3), (x + 2, y - 3), (x + 3, y - 1),
                      (x + 2, y + 2), (x - 2, y + 2), (x - 4, y + 1)), fill=palm_shadow)
        draw.line((x - 3, y - 1, x + 1, y - 2), fill=skin, width=2)
        draw.point((x + 1, y - 2), fill=light)
        draw.line((x + 1, y + 1, x + 2, y), fill=skin)
    return rider


def cycling_clips(cells):
    source = cells[60]
    rider = seated_rider(source, paint_samples(cells[76], ARM_PAINT[1]))
    shoe = polygon_layer(source, ((38, 123), (42, 122), (46, 123), (49, 127),
                                   (54, 129), (56, 132), (56, 135), (52, 138), (47, 139),
                                   (42, 139), (38, 137), (34, 135), (32, 133), (33, 129)))
    saddle = polygon_layer(source, ((10, 102), (33, 102), (39, 105), (41, 110),
                                     (32, 113), (11, 113), (7, 109), (7, 105)))
    trainer = polygon_layer(source, ((12, 114), (33, 114), (33, 121),
                                      (31, 127), (30, 132), (28, 135), (31, 142),
                                      (63, 142), (76, 151), (79, 157), (12, 170), (0, 170), (0, 146)))
    trainer.alpha_composite(polygon_layer(source, (
        (77, 102), (85, 103), (86, 105), (88, 111), (96, 115), (104, 129),
        (106, 145), (103, 156), (106, 161), (107, 166), (102, 170), (83, 171),
        (77, 164), (77, 157), (60, 154), (60, 150), (65, 140), (72, 133),
        (73, 121), (67, 117), (71, 110),
    )))
    leg = paint_samples(source, LEG_PAINT)
    far_shoe = shade(shoe, .69)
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
            frame.alpha_composite(pedal_leg(leg, far_shoe, phase, True))
            crank_arm(frame, front, False)
            frame.alpha_composite(pedal_leg(leg, shoe, phase, False))
            frame.alpha_composite(rider, RIDER_OFFSET)
            frames.append(frame)
        result[clip] = frames
    return result
