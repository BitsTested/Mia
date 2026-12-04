"""Rider and equipment layers for the two illustrated cycling clips."""

from math import atan2, cos, degrees, hypot, sin, sqrt, tau

from PIL import Image, ImageDraw

from mia_character import CLIPS
from tools.mia_exercise_limb import ARM_PAINT, ARM_PROFILE, limb_layer, paint_samples
from tools.mia_exercise_pixels import SIZE, polygon_layer, pose_segment, shade, turn


INK = "#241d2c"
DARK = "#3b3046"
MID = "#65556e"
LIGHT = "#aa96ac"
GLINT = "#dac5cf"
CRANK = (57, 137)
FAR_CRANK = (52, 134)
REAR_HUB, FRONT_HUB = (24, 147), (87, 147)
ROAD_RADIUS = 22
VALVE = "#d7b8a5"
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


def cycling_phase(clip, step):
    # With the bike facing right, clockwise rotation moves the front pedal down.
    direction = 1 if clip == "cycling" else -1
    return direction * tau * step / CLIPS[clip]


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


def road_wheel(draw, hub, phase):
    x, y = hub
    r = ROAD_RADIUS
    draw.ellipse((x - r, y - r, x + r, y + r), fill="#211b28")
    draw.ellipse((x - r + 1, y - r + 1, x + r - 1, y + r - 1), outline="#44384a", width=2)
    draw.ellipse((x - r + 4, y - r + 4, x + r - 4, y + r - 4),
                 fill=(0, 0, 0, 0), outline="#826c81")
    draw.arc((x - r + 3, y - r + 3, x + r - 3, y + r - 3), 204, 288, fill="#ae99a9")
    # Two wheel turns per crank turn. Seven spoke directions keep a visible
    # change between the eight runtime poses instead of repeating one pattern.
    rotation = 2 * degrees(phase)
    for i in range(7):
        rim = tuple(map(round, turn(hub, r - 4, rotation + i * 360 / 7)))
        draw.line((hub, rim), fill="#756477" if i % 2 == 0 else "#52465b")
    valve = tuple(map(round, turn(hub, r - 5, rotation + 30)))
    draw.point(valve, fill=VALVE)
    draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=DARK, outline=INK)


def road_chassis(saddle):
    frame = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(frame)
    seat, clamp, head, crown = (35, 105), (36, 97), (78, 96), (81, 109)
    # The head tube and fork meet on the steering axis. The rear triangle
    # ties the seat tube and bottom bracket to the same axle as the wheel.
    for start, end, width in ((REAR_HUB, seat, 3), (REAR_HUB, CRANK, 3),
                              (seat, head, 4), (seat, CRANK, 5), (crown, CRANK, 5),
                              (seat, clamp, 4), (head, (79, 81), 4), (head, crown, 6)):
        tube(draw, start, end, width)
    fork = (crown, (83, 126), (85, 138), FRONT_HUB)
    draw.line(fork, fill=INK, width=7, joint="curve")
    draw.line(fork, fill=MID, width=5, joint="curve")
    draw.line(tuple((x - 1, y) for x, y in fork), fill=LIGHT)
    draw.line(((80, 110), (81, 118)), fill="#cdb3c4")
    draw.line(((85, 137), (86, 144)), fill="#806b83")
    for x, y in (clamp, FRONT_HUB):
        draw.ellipse((x - 3, y - 2, x + 3, y + 2), fill=DARK, outline=INK)
        draw.point((x, y - 1), fill=GLINT)
    frame.alpha_composite(saddle, RIDER_OFFSET)
    return frame


def road_drivetrain(draw, phase):
    rx, ry = REAR_HUB
    cx, cy = CRANK
    # Chain runs meet both gear rims above and below the axle centers.
    runs = ((rx - 1, ry - 4), (cx - 2, cy - 6)), ((rx + 1, ry + 4), (cx + 2, cy + 6))
    for (start, end), direction in zip(runs, (1, -1)):
        draw.line((start, end), fill=INK, width=3)
        draw.line((start, end), fill="#806e7d")
        slip = round(direction * phase * 8 / tau) % 4
        for x in range(start[0] + slip, end[0], 4):
            y = round(start[1] + (end[1] - start[1]) * (x - start[0]) / (end[0] - start[0]))
            draw.point((x, y), fill="#b19aaa")
    for (x, y), r in ((REAR_HUB, 4), (CRANK, 7)):
        draw.ellipse((x - r, y - r, x + r, y + r), fill=INK, outline="#65556b", width=2)
        if (x, y) == CRANK:
            draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(0, 0, 0, 0))
        draw.arc((x - r + 1, y - r + 1, x + r - 1, y + r - 1), 170, 297, fill=LIGHT)
        for i in range(5):
            pin = tuple(map(round, turn((x, y), r - 2, degrees(phase) + i * 72)))
            draw.line(((x, y), pin), fill=MID)
        draw.ellipse((x - 1, y - 1, x + 1, y + 1), fill=DARK)
        draw.point((x, y), fill=GLINT)


def trainer_tubes(saddle):
    frame = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(frame)
    # Complete the tubes formerly hidden by the static trainer pose.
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


def contact_shadow(surface, foreground):
    """Shade the lower edge of an overlap, in the illustration's upper-left light."""
    result = surface.copy()
    for offset, factor in (((1, 2), .86), ((1, 1), .73)):
        mask = Image.new("L", SIZE)
        mask.paste(foreground.getchannel("A"), offset)
        result.paste(shade(surface, factor), mask=mask)
    return result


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
        tubes = road_chassis(saddle) if road else trainer_tubes(saddle)
        frames = []
        for step in range(CLIPS[clip]):
            phase = cycling_phase(clip, step)
            back, front = pedal_point(phase, True), pedal_point(phase, False)
            far_leg = pedal_leg(leg, far_shoe, phase, True)
            near_leg = pedal_leg(leg, shoe, phase, False)
            if road:
                frame = Image.new("RGBA", SIZE)
                wheels = ImageDraw.Draw(frame)
                road_wheel(wheels, REAR_HUB, phase)
                road_wheel(wheels, FRONT_HUB, phase)
                drivetrain = Image.new("RGBA", SIZE)
                road_drivetrain(ImageDraw.Draw(drivetrain), phase)
                hardware = Image.alpha_composite(tubes, drivetrain)
                # The center plane of the frame belongs between the legs.
                # The far crank and leg sit behind it. The near hip, calf
                # and pedal stay in front of the tube and chainring.
                crank_arm(frame, back, True)
                far_leg = contact_shadow(far_leg, hardware)
                frame.alpha_composite(contact_shadow(far_leg, near_leg))
                frame.alpha_composite(contact_shadow(hardware, near_leg))
            else:
                frame = trainer.copy()
                frame.alpha_composite(tubes)
                crank_arm(frame, back, True)
                frame.alpha_composite(far_leg)
            crank_arm(frame, front, False)
            frame.alpha_composite(near_leg)
            frame.alpha_composite(rider, RIDER_OFFSET)
            frames.append(frame)
        result[clip] = frames
    return result
