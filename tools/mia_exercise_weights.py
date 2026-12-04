"""Native gym arm poses made from the approved illustrated limb and grip pixels."""

from PIL import Image, ImageDraw

from tools.mia_exercise_pixels import SIZE, clear_polygon, place, polygon_layer, pose_segment, shade, turn


# The horizontal pose in approved cell 78 exposes the arms. The masks include
# a short overlap at each shoulder, elbow and wrist for an unbroken contour.
ARM_OUTLINES = (
    (
        ((33, 68), (43, 68), (47, 67), (50, 68), (52, 74), (50, 79),
         (48, 80), (44, 79), (36, 77), (33, 76), (31, 74), (31, 71)),
        ((14, 69), (18, 66), (29, 67), (34, 68), (35, 71), (35, 75),
         (33, 77), (22, 77), (18, 75), (14, 74)),
        ((46, 74), (33, 73), (15, 72)),
    ),
    (
        ((66, 68), (70, 67), (77, 67), (84, 69), (85, 71), (86, 73), (84, 76),
         (81, 78), (74, 77), (68, 77), (65, 76)),
        ((81, 69), (90, 67), (96, 69), (100, 70), (100, 76), (95, 79),
         (85, 78), (81, 76)),
        ((70, 72), (83, 73), (98, 74)),
    ),
)
RAISE_GRIPS = ((12, 72), (98, 73))
CURL_GRIPS = ((38, 112), (84, 112))
CLOSED_GRIPS = ((59, 77), (89, 78))
PHASES = (0, .16, .43, .74, 1, .81, .53, .23)


def arm_layer(donor, shoulder, elbow, wrist, width, *, forearm_behind=False):
    upper, forearm, (original_shoulder, original_elbow, original_wrist) = donor
    upper = pose_segment(upper, original_shoulder, original_elbow, shoulder, elbow, width)
    forearm = pose_segment(forearm, original_elbow, original_wrist, elbow, wrist, width)
    result, front = (forearm, upper) if forearm_behind else (upper, forearm)
    result.alpha_composite(front)
    return result


def dumbbell_pose(body, arms, gear, grips, hands, joints, offsets=(0, 0)):
    fists, centers = hands
    shoulder, elbow, wrist = joints[1]
    result = arm_layer(arms[1], shoulder, elbow, wrist, .90)
    place(result, gear[1], grips[1], (wrist[0] + offsets[1], wrist[1]))
    place(result, fists[1], centers[1], wrist)
    result.alpha_composite(body)
    shoulder, elbow, wrist = joints[0]
    result.alpha_composite(arm_layer(arms[0], shoulder, elbow, wrist, 1))
    place(result, gear[0], grips[0], (wrist[0] + offsets[0], wrist[1]))
    place(result, fists[0], centers[0], wrist)
    return result


def over_extension(body, arms, hands, plates, depth):
    # Both elbows stay above the shoulders while the wrists travel through
    # the same arc behind the head. The projected arc is foreshortened.
    shoulders = (45, 74), (70, 73)
    elbows = (38, 52), (80 - 2 * depth, 54 + 3 * depth)
    offset = turn((0, 0), 20, -94 - 121 * depth)
    wrists = [(x + lean + .54 * offset[0], y + offset[1]) for (x, y), lean in zip(elbows, (-1, 2))]
    left = round(wrists[0][0]) - 12, round(wrists[0][1])
    right = round(wrists[1][0]) + 11, round(wrists[1][1])
    frame = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(frame)
    draw.line((left, right), fill="#2d1e36", width=5)
    draw.line((left, right), fill="#938597", width=2)
    draw.line(((left[0], left[1] - 1), (right[0], right[1] - 1)), fill="#c4a3be")
    place(frame, plates[0], RAISE_GRIPS[0], left)
    place(frame, plates[1], RAISE_GRIPS[1], right)
    far_arm = arm_layer(arms[1], shoulders[1], elbows[1], wrists[1], .85, forearm_behind=True)
    frame.alpha_composite(shade(far_arm, .92))
    place(frame, hands[1], CLOSED_GRIPS[1], wrists[1])
    frame.alpha_composite(body)
    near_arm = arm_layer(arms[0], shoulders[0], elbows[0], wrists[0], 1, forearm_behind=True)
    frame.alpha_composite(near_arm)
    place(frame, hands[0], CLOSED_GRIPS[0], wrists[0])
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
        raise_joints = []
        for shoulder, start, end, upper, lower, bend in (
            ((46, 74), 101, 183, 16, 14, 4),
            ((70, 73), 78, 3, 15, 11, -5),
        ):
            angle = start + (end - start) * phase
            elbow = turn(shoulder, upper, angle)
            raise_joints.append((shoulder, elbow, turn(elbow, lower, angle + bend)))
        raises.append(dumbbell_pose(body, arms, plates, RAISE_GRIPS, (closed_hands, CLOSED_GRIPS),
                                    raise_joints, (-3, 2)))
        triceps.append(over_extension(body, arms, closed_hands, plates, phase))
    return {"triceps": triceps, "curls": curls, "lateral_raises": raises}
