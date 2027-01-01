"""Reconcile the three gym weight clips around painted wrist and grip landmarks."""
from math import cos, hypot, radians, sin

from PIL import Image, ImageDraw

from tools.mia_exercise_limb import ARM_PAINT, ARM_PROFILE, limb_layer, paint_samples
from tools.mia_exercise_pixels import SIZE, clear_polygon, polygon_layer, shade, turn

PHASES = (0, .16, .43, .74, 1, .81, .53, .23)
NEAREST = Image.Resampling.NEAREST
INK = '#2d2031'
METAL = '#928298'
GLINT = '#c7b6cc'


def tangent(proximal, distal):
    dx, dy = distal[0] - proximal[0], distal[1] - proximal[1]
    length = hypot(dx, dy)
    return dx / length, dy / length


def wrist_and_grip(elbow, wrist, far=False):
    dx, dy = tangent(elbow, wrist)
    length = 2.65 if far else 3.25
    return wrist[0] + length * dx, wrist[1] + length * dy


def painted_hand(elbow, wrist, *, far, thumb_side):
    """Draw a wrist, curled fingers and opposing thumb in forearm coordinates."""
    dx, dy = tangent(elbow, wrist)
    size = .84 if far else 1

    def point(u, v):
        v *= thumb_side
        return round(wrist[0] + size * (u * dx - v * dy)), round(wrist[1] + size * (u * dy + v * dx))

    hand = Image.new('RGBA', SIZE)
    draw = ImageDraw.Draw(hand)
    outline = ((-2,-2), (0,-3), (3,-4), (5,-3.5), (7,-2), (7,1),
               (6,2.5), (4.5,3), (2,3), (0,2.5), (-2,2))
    draw.polygon([point(*p) for p in outline], fill='#663a39')
    palm = ((-2,-1), (-.5,-2), (2,-3), (4,-3), (5.8,-1.5), (6.1,1),
            (4.7,2), (2.6,2.2), (0,1.7), (-2,1.3))
    draw.polygon([point(*p) for p in palm], fill='#ca8059')
    draw.polygon([point(*p) for p in ((-.7,-1.7), (2.5,-2.5), (4.5,-2.1),
                  (5.3,-.6), (4.2,1.2), (2.4,1.2), (.2,.6))], fill='#f5b578')
    # Curled finger ridge and a separate thumb pad cross the shaft. At this
    # size a short crease and two highlights read better than five thin lines.
    draw.line((point(5,-2.2), point(5.8,-.4), point(5.3,1.2)), fill='#ffd49a')
    draw.line((point(1.5,2), point(2.8,.5), point(4,.3)), fill='#ffe1ad')
    draw.point(point(4.8,1.6), fill='#9d5647')
    return shade(hand, .88) if far else hand


def layer_plate(frame, source, center, size, *, back=False):
    plate = source.resize(size, NEAREST)
    if back:
        plate = shade(plate, .78)
    x, y = center
    frame.alpha_composite(plate, (round(x - (size[0] - 1) / 2), round(y - (size[1] - 1) / 2)))


def shaft(draw, left, right):
    draw.line((left, right), fill=INK, width=5)
    draw.line((left, right), fill=METAL, width=3)
    draw.line(((left[0], left[1] - 1), (right[0], right[1] - 1)), fill=GLINT)


def plate_centers(grip, tilt, far):
    reach = 6.7 if far else 8.1
    return tuple(tuple(map(round, turn(grip, reach, tilt + side))) for side in (180, 0))


def dumbbell(plate, grip, tilt, *, far):
    """Keep both painted end plates and the handle in the same object layer."""
    left, right = plate_centers(grip, tilt, far)
    equipment = Image.new('RGBA', SIZE)
    shaft(ImageDraw.Draw(equipment), left, right)
    layer_plate(equipment, plate, left, (8, 10) if far else (10, 11), back=True)
    layer_plate(equipment, plate, right, (9, 11) if far else (11, 12))
    return equipment


def body_and_paint(source):
    # Source frames are the illustrated lateral-raise extension and rest.
    body, resting = source['lateral_raises', 2].copy(), source['lateral_raises', 0]
    clear_polygon(body, ((0,61), (42,65), (49,67), (50,71), (49,78), (45,82), (0,83)))
    clear_polygon(body, ((71,64), (111,61), (111,87), (77,88), (73,83), (72,77), (69,74)))
    body.alpha_composite(polygon_layer(resting, ((11,65), (32,62), (45,62), (44,67),
                                               (41,72), (38,77), (38,84), (35,91), (25,96), (14,88))))
    return body, tuple(paint_samples(resting, bands) for bands in ARM_PAINT)


def weight_pose(phase, clip):
    if clip == 'curls':
        return (((46, 74), (41, 91), turn((41, 91), 15.6, 101 + 149 * phase)),
                ((70, 73), (76, 91), turn((76, 91), 15.2, 78 - 149 * phase)))
    result = []
    for shoulder, start, end, upper, lower, bend in (
        ((47, 74), 106, 179, 15.6, 12.5, -12),
        ((70, 73), 77, 4, 14.2, 11.5, 12),
    ):
        angle = start + (end - start) * phase
        elbow = turn(shoulder, upper, angle)
        result.append((shoulder, elbow, turn(elbow, lower, angle + bend)))
    return tuple(result)


def painted_arm(joints, pigment, far):
    return limb_layer(joints, pigment, ARM_PROFILE, scale=.92 if far else 1,
                      exposure=.91 if far else 1, round_joint=.24)


def weight_tilt(clip, phase):
    if clip == 'curls':
        return -10 + 16 * phase, 16 - 17 * phase
    return -18 + 9 * phase, 15 - 7 * phase


def dumbbell_pose(body, pigment, plate, clip, phase):
    assembled = Image.new('RGBA', SIZE)
    joints = weight_pose(phase, clip)
    tilt = weight_tilt(clip, phase)
    for side in (1, 0):
        arm = joints[side]
        far = side == 1
        grip = wrist_and_grip(*arm[1:], far=far)
        assembled.alpha_composite(painted_arm(arm, pigment[side], far))
        assembled.alpha_composite(dumbbell(plate, grip, tilt[side], far=far))
        assembled.alpha_composite(painted_hand(*arm[1:], far=far, thumb_side=1 if far else -1))
        if far:
            assembled.alpha_composite(body)
    return assembled


def barbell_contacts(phase):
    # The elbows stay high. The shared bar follows the forearms behind the head.
    angle = radians(phase * 121)
    gx, gy = round(42 - 9.2 * sin(angle)), round(52 - 22 * cos(angle))
    return ((gx, gy), (gx + 33, gy)), ((gx - 15, gy), (gx + 48, gy))


def overhead_pose(body, pigment, plate, phase):
    grips, ends = barbell_contacts(phase)
    assembled = Image.new('RGBA', SIZE)
    shaft(ImageDraw.Draw(assembled), *ends)
    layer_plate(assembled, plate, ends[0], (15, 17))
    layer_plate(assembled, plate, ends[1], (15, 17), back=True)
    for side in (1, 0):
        shoulder, elbow = ((48, 75), (43, 52)) if side == 0 else ((69, 74), (75, 51))
        grip = grips[side]
        fx, fy = tangent(elbow, grip)
        wrist = grip[0] - 3 * fx, grip[1] - 3 * fy
        assembled.alpha_composite(painted_arm((shoulder, elbow, wrist), pigment[side], side == 1))
        assembled.alpha_composite(painted_hand(elbow, wrist, far=side == 1, thumb_side=1 if side else -1))
        if side == 1:
            assembled.alpha_composite(body)
    return assembled


def reconcile_grips(source, earlier):
    body, paint = body_and_paint(source)
    # The last two columns of the old plate crop carried skin-colored pixels.
    plate = earlier['triceps', 0].crop((17, 23, 33, 41))
    return {
        (clip, i): overhead_pose(body, paint, plate, phase) if clip == 'triceps'
        else dumbbell_pose(body, paint, plate, clip, phase)
        for clip in ('curls', 'triceps', 'lateral_raises')
        for i, phase in enumerate(PHASES)
    }
