"""Pose two independently tracked legs using the illustrated gym sprite pixels."""
from math import pi, sin

from PIL import Image, ImageDraw

from mia_character import HEIGHT, REGISTERED_CLIPS, WIDTH

SIZE = WIDTH, HEIGHT
FLOOR = 171  # Exclusive bottom edge of a shoe in contact with the floor.
FLIP = Image.Transpose.FLIP_LEFT_RIGHT

# Donor outlines isolate a complete planted leg, including its original shoe.
# Coordinates for each side-view donor are in the direction of travel.
DONORS = {
    "right": ((69, 106), (76, 129), (79, 150),
              ((63, 105), (78, 105), (85, 122), (86, 146), (105, 150),
               (105, 172), (71, 172), (70, 148), (65, 132), (65, 119))),
    "left": ((66, 107), (69, 130), (74, 151),
             ((59, 106), (74, 106), (79, 125), (80, 145), (102, 149),
              (102, 172), (66, 172), (65, 150), (59, 131), (58, 119))),
    "down": ((50, 106), (52, 130), (53, 151),
             ((40, 105), (59, 105), (60, 126), (60, 146), (64, 153),
              (64, 173), (42, 173), (42, 147), (42, 130), (39, 114))),
    "up": ((64, 107), (64, 131), (62, 151),
           ((55, 105), (76, 105), (74, 125), (71, 143), (72, 153),
            (73, 173), (49, 173), (51, 152), (55, 143), (55, 125))),
}

# The far leg follows the same contacts half a cycle later. The foot reaches
# forward, carries weight back past the hip, then rises and passes through.
STRIDE = ((21, 0), (15, 0), (8, 0), (1, 0), (-6, 0), (-14, 0),
          (-21, 4), (-18, 10), (-10, 15), (0, 18), (11, 13), (18, 6))
BOB = (0, 1, 1, 0, -1, -1)
ARM_SWING = (8, 9, 6, 2, -2, -6, -8, -9, -6, -2, 2, 6)


def cut_leg(frame, outline):
    mask = Image.new("L", SIZE)
    ImageDraw.Draw(mask).polygon(outline, fill=255)
    painted = Image.new("RGBA", SIZE)
    painted.paste(frame, (0, 0), mask)
    return painted


def reflected(point):
    return WIDTH - 1 - point[0], point[1]


def shade(leg, strength):
    red, green, blue, alpha = leg.split()
    return Image.merge("RGBA", (red.point(lambda v: round(v * strength)),
                                 green.point(lambda v: round(v * strength)),
                                 blue.point(lambda v: round(v * (strength + .04))), alpha))


def deform_leg(painted, source, dest):
    """Warp the existing painted leg around a smooth knee path, keeping the shoe intact."""
    original_hip, original_knee, original_ankle = source
    hip, knee_x, ankle = dest
    result = Image.new("RGBA", SIZE)
    original_mid = (original_hip[0] + original_ankle[0]) / 2
    dest_mid = (hip[0] + ankle[0]) / 2
    knee_offset = (knee_x - dest_mid) - (original_knee[0] - original_mid)
    for y in range(hip[1], ankle[1]):
        fraction = (y - hip[1]) / (ankle[1] - hip[1])
        sy = round(original_hip[1] + (original_ankle[1] - original_hip[1]) * fraction)
        # The donor knee is registered by its painted midpoint. Bend the
        # offset smoothly through that midpoint to keep the outline continuous.
        offset = (hip[0] - original_hip[0]) * (1 - fraction) + (ankle[0] - original_ankle[0]) * fraction
        offset += knee_offset * sin(pi * fraction)
        result.paste(painted.crop((0, sy, WIDTH, sy + 1)), (round(offset), y))
    sole = painted.crop((0, original_ankle[1], WIDTH, HEIGHT))
    result.paste(sole, (ankle[0] - original_ankle[0], ankle[1]))
    return result


def walk_frames(source, direction, pose_arms):
    """Yield the composite, each leg's pixels, and its sole height for visual QA."""
    side = direction in ("left", "right")
    flip = direction == "left"
    base = source[direction, 0]
    if flip:
        base = base.transpose(FLIP)
    hip, knee, ankle, outline = DONORS[direction]
    painted = cut_leg(base, outline)
    other = shade(painted, .83 if side else .92)
    other_points = hip, knee, ankle
    if not side:
        other = other.transpose(FLIP)
        other_points = tuple(map(reflected, other_points))
    top = hip[1]
    base_ankle_y = FLOOR - (painted.getbbox()[3] - ankle[1])
    step_count = REGISTERED_CLIPS[direction]
    for phase in range(step_count):
        bob = BOB[phase % len(BOB)]
        swing = ARM_SWING[phase] if side else round(ARM_SWING[phase] / 3)
        torso = pose_arms(base, swing, profile=side).crop((0, 0, WIDTH, top + 3))
        hips = ((51, 65) if direction == "right" else (47, 60)) if side else (
                 (49, 68) if direction == "down" else (63, 47))
        legs = []
        for number, (pixels, points) in enumerate(((painted, (hip, knee, ankle)), (other, other_points))):
            phase_offset = phase + number * (step_count // 2)
            reach, lift = STRIDE[phase_offset % step_count]
            root = hips[number], top + bob
            if side:
                center = 58 if direction == "right" else 53
                end = center + 2 * number + reach, base_ankle_y - lift
                bend = round((root[0] + end[0]) / 2) + 3 + lift // 2
            else:
                # An axial stride is projected mostly into depth. Keep one clear
                # lane for each shoe and foreshorten the raised calf.
                side_sign = -1 if root[0] < 56 else 1
                end = root[0] + side_sign * (round(reach / 12) + (2 if lift else 0)), base_ankle_y - lift
                bend = root[0] + side_sign * (2 + lift // 7 if lift else 0)
            legs.append((deform_leg(pixels, points, (root, bend, end)), lift))
        near, far = legs
        back, front = (far[0], near[0]) if side or far[1] >= near[1] else (near[0], far[0])
        frame = Image.alpha_composite(back, front)
        frame.alpha_composite(torso, (0, bob))
        if flip:
            frame = frame.transpose(FLIP)
            legs = [(layer.transpose(FLIP), lift) for layer, lift in legs]
        yield frame, legs
