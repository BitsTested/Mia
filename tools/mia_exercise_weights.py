"""Illustrated weight poses with registered shoulders, elbows, and grips."""

from math import cos, radians, sin, sqrt

from PIL import Image, ImageDraw

from tools.mia_exercise_limb import ARM_PAINT, ARM_PROFILE, limb_layer, paint_samples
from tools.mia_exercise_pixels import SIZE, clear_polygon, place, polygon_layer, turn


RAISE_GRIPS = ((12, 72), (98, 73))
CURL_GRIPS = ((38, 112), (84, 112))
CLOSED_GRIPS = ((59, 77), (89, 78))
PHASES = (0, .16, .43, .74, 1, .81, .53, .23)
OVERHEAD_SHOULDERS = ((48, 75, 0), (69, 74, 0))
OVERHEAD_ELBOWS = ((42, 52, 4), (75, 51, -4))
OVERHEAD_FOREARM = 19.5


def arm_layer(paint, joints, far):
    return limb_layer(joints, paint, ARM_PROFILE, scale=.92 if far else 1,
                      exposure=.91 if far else 1, round_joint=.21)


def dumbbell_pose(body, arms, gear, grips, hands, joints, offsets=(0, 0)):
    fists, centers = hands
    wrist = joints[1][-1]
    result = arm_layer(arms[1], joints[1], True)
    place(result, gear[1], grips[1], (wrist[0] + offsets[1], wrist[1]))
    place(result, fists[1], centers[1], wrist)
    result.alpha_composite(body)
    wrist = joints[0][-1]
    result.alpha_composite(arm_layer(arms[0], joints[0], False))
    place(result, gear[0], grips[0], (wrist[0] + offsets[0], wrist[1]))
    place(result, fists[0], centers[0], wrist)
    return result


def extension_joints(flexion):
    """Rotate both forearms in the same plane behind the head."""
    angle = radians(flexion * 126)
    rear = OVERHEAD_FOREARM * sin(angle)
    down = -OVERHEAD_FOREARM * cos(angle)
    # The rearward component is mostly into depth in the illustrated angle.
    across = -.49 * rear
    depth = sqrt(1 - .49 ** 2) * rear
    return [(shoulder, elbow, (elbow[0] + across, elbow[1] + down, elbow[2] + depth))
            for shoulder, elbow in zip(OVERHEAD_SHOULDERS, OVERHEAD_ELBOWS)]


def over_extension(body, arms, hands, plates, flexion):
    projected = [[point[:2] for point in side] for side in extension_joints(flexion)]
    left_wrist, right_wrist = (side[-1] for side in projected)
    left = round(left_wrist[0]) - 16, round(left_wrist[1])
    right = round(right_wrist[0]) + 16, round(right_wrist[1])
    frame = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(frame)
    draw.line((left, right), fill="#2d1e36", width=5)
    draw.line((left, right), fill="#938597", width=2)
    draw.line(((left[0], left[1] - 1), (right[0], right[1] - 1)), fill="#c4a3be")
    place(frame, plates[0], RAISE_GRIPS[0], left)
    place(frame, plates[1], RAISE_GRIPS[1], right)
    frame.alpha_composite(arm_layer(arms[1], projected[1], True))
    place(frame, hands[1], CLOSED_GRIPS[1], right_wrist)
    frame.alpha_composite(body)
    frame.alpha_composite(arm_layer(arms[0], projected[0], False))
    place(frame, hands[0], CLOSED_GRIPS[0], left_wrist)
    return frame


def raise_joints(phase):
    joints = []
    for (x, y), start, end, upper, lower, bend in (
        ((46, 74), 104, 185, 16.5, 14.5, -12),
        ((70, 73), 78, -4, 15.0, 13.3, 12),
    ):
        shoulder = x, y - 1.6 * phase
        angle = start + (end - start) * phase
        elbow = turn(shoulder, upper, angle)
        joints.append((shoulder, elbow, turn(elbow, lower, angle + bend)))
    return joints


def weight_clips(cells):
    extended, resting = cells[78], cells[76]
    body = extended.copy()
    clear_polygon(body, ((0, 61), (42, 65), (49, 67), (50, 71),
                         (49, 78), (45, 82), (0, 83)))
    clear_polygon(body, ((71, 64), (111, 61), (111, 87), (77, 88),
                         (73, 83), (72, 77), (69, 74)))
    # The original relaxed pose supplies the hair behind the extended arm.
    body.alpha_composite(polygon_layer(resting, ((11, 65), (32, 62), (45, 62),
                                                 (44, 67), (41, 72), (38, 77),
                                                 (38, 84), (35, 91), (25, 96), (14, 88))))
    arms = [paint_samples(resting, bands) for bands in ARM_PAINT]
    raise_gear = (
        polygon_layer(extended, ((2, 67), (8, 63), (16, 64), (20, 69),
                                  (20, 75), (15, 81), (8, 81), (3, 77))),
        polygon_layer(extended, ((95, 67), (102, 65), (108, 67), (110, 73),
                                  (108, 80), (104, 84), (99, 83), (96, 79), (94, 74))),
    )
    curl_gear = (
        polygon_layer(cells[44], ((21, 109), (27, 104), (33, 103), (37, 108), (40, 109),
                                  (44, 105), (51, 105), (55, 108), (57, 114), (54, 120),
                                  (48, 121), (42, 118), (37, 117), (29, 120), (23, 117), (21, 114))),
        polygon_layer(cells[44], ((80, 104), (85, 105), (90, 104), (95, 105), (99, 109),
                                  (100, 113), (98, 118), (94, 120), (88, 116), (84, 117), (81, 114))),
    )
    curling_hands = (
        polygon_layer(cells[44], ((35, 105), (41, 105), (43, 108), (42, 111), (42, 116),
                                  (40, 118), (36, 117), (34, 115), (34, 109))),
        polygon_layer(cells[44], ((81, 107), (85, 107), (87, 110), (88, 113),
                                  (87, 116), (83, 116), (81, 115), (81, 112))),
    )
    closed_hands = (
        polygon_layer(cells[68], ((56, 74), (59, 73), (62, 74), (63, 76), (63, 80),
                                  (61, 81), (57, 81), (55, 79), (55, 76))),
        polygon_layer(cells[68], ((87, 74), (90, 74), (93, 76), (93, 79), (92, 81),
                                  (88, 82), (86, 81), (86, 77))),
    )
    plates = [item.copy() for item in raise_gear]
    for plate, (x, y) in zip(plates, RAISE_GRIPS):
        draw = ImageDraw.Draw(plate)
        draw.rectangle((x - 2, y - 2, x + 2, y + 2), fill="#6d3c7a")
        draw.point((x - 1, y - 1), fill="#c7a3d7")
    curls, raises, triceps = [], [], []
    for phase in PHASES:
        curl_joints = (
            ((46, 74), (40, 93), turn((40, 93), 17, 101 + 149 * phase)),
            ((70, 73), (77, 93), turn((77, 93), 17, 78 - 149 * phase)),
        )
        curls.append(dumbbell_pose(body, arms, curl_gear, CURL_GRIPS, (curling_hands, CURL_GRIPS), curl_joints))
        raises.append(dumbbell_pose(body, arms, plates, RAISE_GRIPS, (closed_hands, CLOSED_GRIPS),
                                    raise_joints(phase), (-2, 0)))
        triceps.append(over_extension(body, arms, closed_hands, plates, phase))
    # Keep the original drawn deltoids, hands, and dumbbells at rest, sharing
    # the exact planted stance of the raised poses below the shorts.
    raises[0] = resting.copy()
    raises[0].paste(body.crop((0, 126, SIZE[0], SIZE[1])), (0, 126))
    return {"triceps": triceps, "curls": curls, "lateral_raises": raises}
