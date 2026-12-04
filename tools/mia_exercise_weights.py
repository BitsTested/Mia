"""Native gym arm poses made from the approved illustrated limb and grip pixels."""

from PIL import Image, ImageDraw

from tools.mia_exercise_pixels import SIZE, clear_polygon, place, polygon_layer, pose_segment, turn


# The horizontal pose in approved cell 78 exposes the arms. The masks include
# a short overlap at each shoulder, elbow and wrist for an unbroken contour.
ARM_OUTLINES = (
    (
        ((32, 68), (43, 68), (47, 67), (50, 68), (52, 74), (50, 79),
         (48, 80), (44, 79), (36, 77), (32, 76)),
        ((14, 69), (18, 66), (29, 67), (34, 68), (35, 71), (35, 75),
         (33, 77), (22, 77), (18, 75), (14, 74)),
        ((46, 74), (33, 73), (15, 72)),
    ),
    (
        ((66, 68), (70, 67), (77, 67), (84, 69), (85, 71), (85, 76),
         (81, 78), (74, 77), (68, 77), (65, 76)),
        ((81, 69), (90, 67), (96, 69), (100, 70), (100, 76), (95, 79),
         (85, 78), (81, 76)),
        ((70, 72), (83, 73), (98, 74)),
    ),
)
RAISE_GRIPS = ((12, 72), (98, 73))
CURL_GRIPS = ((38, 112), (84, 112))
PHASES = (0, .16, .43, .74, 1, .81, .53, .23)


def arm_layer(donor, shoulder, elbow, wrist, width):
    upper, forearm, (original_shoulder, original_elbow, original_wrist) = donor
    result = pose_segment(upper, original_shoulder, original_elbow, shoulder, elbow, width)
    result.alpha_composite(pose_segment(forearm, original_elbow, original_wrist, elbow, wrist, width))
    return result


def dumbbell_pose(body, arms, gear, grips, joints):
    shoulder, elbow, wrist = joints[1]
    result = arm_layer(arms[1], shoulder, elbow, wrist, .90)
    place(result, gear[1], grips[1], wrist)
    result.alpha_composite(body)
    shoulder, elbow, wrist = joints[0]
    result.alpha_composite(arm_layer(arms[0], shoulder, elbow, wrist, 1))
    place(result, gear[0], grips[0], wrist)
    return result


def over_extension(body, arms, palms, plates, depth):
    # Both elbows stay above the shoulders while the wrists travel through
    # the same arc behind the head. The grips stay on a single short bar.
    shoulders = (46, 73), (69, 72)
    elbows = (40, 51), (70, 51)
    wrists = [turn(elbow, 18, -83 - 146 * depth) for elbow in elbows]
    y = round(wrists[0][1])
    left, right = round(wrists[0][0]) - 10, round(wrists[1][0]) + 10
    frame = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(frame)
    draw.line((left, y, right, y), fill="#2d1e36", width=5)
    draw.line((left, y, right, y), fill="#938597", width=2)
    draw.line((left, y - 1, right, y - 1), fill="#c4a3be")
    place(frame, plates[0], RAISE_GRIPS[0], (left, y))
    place(frame, plates[1], RAISE_GRIPS[1], (right, y))
    frame.alpha_composite(arm_layer(arms[1], shoulders[1], elbows[1], wrists[1], .93))
    place(frame, palms[1], RAISE_GRIPS[1], wrists[1])
    frame.alpha_composite(body)
    frame.alpha_composite(arm_layer(arms[0], shoulders[0], elbows[0], wrists[0], 1))
    place(frame, palms[0], RAISE_GRIPS[0], wrists[0])
    return frame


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
    arms = [(polygon_layer(extended, upper), polygon_layer(extended, forearm), joints)
            for upper, forearm, joints in ARM_OUTLINES]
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
    palms = (
        polygon_layer(extended, ((10, 68), (15, 68), (17, 71), (16, 74), (12, 75), (9, 73))),
        polygon_layer(extended, ((95, 69), (99, 69), (102, 72), (101, 76), (98, 77), (95, 75))),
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
        curls.append(dumbbell_pose(body, arms, curl_gear, CURL_GRIPS, curl_joints))
        raise_joints = []
        for shoulder, start, end, upper, lower, bend in (
            ((46, 74), 101, 183, 17, 16, 4),
            ((70, 73), 78, 3, 15, 13, -5),
        ):
            angle = start + (end - start) * phase
            elbow = turn(shoulder, upper, angle)
            raise_joints.append((shoulder, elbow, turn(elbow, lower, angle + bend)))
        raises.append(dumbbell_pose(body, arms, raise_gear, RAISE_GRIPS, raise_joints))
        triceps.append(over_extension(body, arms, palms, plates, phase))
    return {"triceps": triceps, "curls": curls, "lateral_raises": raises}
