"""Pose the editable MIA rig at the four distinct beats of each exercise."""

import math

import bpy
from mathutils import Quaternion, Vector

from render_pose_qa import aim, orient_foot


SIDES = (("L", 1), ("R", -1))
ARM = ("upperarm01", "lowerarm01", "wrist")
LEG = ("upperleg01", "lowerleg01", "foot")


def joints(chain, side):
    return tuple(f"{joint}.{side}" for joint in chain)


def aim_chain(rig, chain, side, first, second):
    start, mid, last = joints(chain, side)
    aim(rig, start, mid, first)
    aim(rig, mid, last, second)


def chain_target(rig, chain, side, target, bend):
    """Aim a two-segment limb with its elbow or knee on the requested bend side."""
    start, mid, last = joints(chain, side)
    origin = rig.pose.bones[start].head.copy()
    upper = (rig.data.bones[mid].head_local - rig.data.bones[start].head_local).length
    lower = (rig.data.bones[last].head_local - rig.data.bones[mid].head_local).length
    reach = Vector(target) - origin
    axis = reach.normalized()
    distance = min(upper + lower - .001, max(abs(upper - lower) + .001, reach.length))
    projected = (upper * upper - lower * lower + distance * distance) / (2 * distance)
    rise = math.sqrt(max(0, upper * upper - projected * projected))
    normal = Vector(bend) - axis * axis.dot(bend)
    joint = origin + axis * projected + normal.normalized() * rise
    aim_chain(rig, chain, side, joint - origin, origin + axis * distance - joint)


def lean(rig, degrees):
    radians = math.radians(degrees)
    aim(rig, "spine04", "neck01", (0, -math.sin(radians), math.cos(radians)))


def set_feet(rig, side, sign, pitch=0):
    orient_foot(rig, side, math.radians(sign * 7))
    if pitch:
        bpy.context.view_layer.update()
        bone = rig.pose.bones[f"foot.{side}"]
        axis = bone.matrix.to_quaternion().inverted() @ Vector((1, 0, 0))
        bone.rotation_quaternion @= Quaternion(axis, math.radians(pitch))


def gripping_point(rig, side):
    """The prop anchor follows the articulated palm between wrist and fingers."""
    wrist = rig.pose.bones[f"wrist.{side}"].head
    knuckle = rig.pose.bones[f"finger3-1.{side}"].head
    return tuple(rig.matrix_world @ wrist.lerp(knuckle, .68))


def close_grip(rig, side, sign, amount=.82):
    """Curl the fingers inward around the held prop without moving its anchor."""
    rest = rig.data.bones
    # Mirrored hands use opposite bend directions about their knuckle rows.
    across = (rest[f"finger5-1.{side}"].head_local - rest[f"finger2-1.{side}"].head_local).normalized()
    for finger in range(2, 6):
        for joint, degrees in enumerate((27, 44, 21), 1):
            bone = rig.pose.bones[f"finger{finger}-{joint}.{side}"]
            axis = bone.bone.matrix_local.to_quaternion().inverted() @ across
            bone.rotation_quaternion @= Quaternion(axis, math.radians(sign * amount * degrees))


def pose_dumbbells(rig, clip, phase):
    curl_angles = (12, 51, 132, 20)
    raise_angles = (33, 52, 82, 36)
    for side, sign in SIDES:
        aim_chain(rig, LEG, side, (sign * .11, -.07, -.99), (sign * .03, .03, -.99))
        set_feet(rig, side, sign)
        if clip == "curls":
            flex = math.radians(curl_angles[phase])
            aim_chain(rig, ARM, side, (sign * .54, -.12, -.835),
                      (sign * .11, -math.sin(flex), -math.cos(flex)))
        else:
            swing = math.radians(raise_angles[phase])
            forearm = swing - math.radians(5)
            aim_chain(rig, ARM, side, (sign * math.sin(swing), -.07, -math.cos(swing)),
                      (sign * math.sin(forearm), -.19, -math.cos(forearm)))
        close_grip(rig, side, sign)
    bpy.context.view_layer.update()
    return {"kind": "dumbbells", "grips": [gripping_point(rig, side) for side, _ in SIDES]}


def pose_squat(rig, phase):
    hip_flexion = math.radians((9, 51, 73, 14)[phase])
    shank = math.radians((3, 19, 28, 5)[phase])
    lean(rig, (5, 18, 29, 7)[phase])
    for side, sign in SIDES:
        aim_chain(rig, LEG, side, (sign * .27, -math.sin(hip_flexion), -math.cos(hip_flexion)),
                  (sign * .015, math.sin(shank), -math.cos(shank)))
        set_feet(rig, side, sign)
        aim_chain(rig, ARM, side, (sign * .60, -.66, -.45), (sign * .21, .54, .81))
        close_grip(rig, side, sign)
    bpy.context.view_layer.update()
    return {"kind": "barbell", "grips": [gripping_point(rig, side) for side, _ in SIDES]}


def pose_jog(rig, phase):
    lean(rig, (8, 12, 9, 11)[phase])
    leading = 1 if phase < 2 else -1
    lead_angles = ((27, 19), (57, 43), (32, 21), (46, 30))
    trail_angles = ((5, 21), (30, 36), (11, 29), (22, 48))
    for side, sign in SIDES:
        if sign == leading:
            thigh, shank = map(math.radians, lead_angles[phase])
            aim_chain(rig, LEG, side, (sign * .10, -math.sin(thigh), -math.cos(thigh)),
                      (sign * .03, math.sin(shank), -math.cos(shank)))
            set_feet(rig, side, sign, 8)
            aim_chain(rig, ARM, side, (sign * .57, .55, -.61), (sign * .10, -.92, .38))
        else:
            thigh, shank = map(math.radians, trail_angles[phase])
            aim_chain(rig, LEG, side, (sign * .09, math.sin(thigh), -math.cos(thigh)),
                      (sign * .03, math.sin(shank), -math.cos(shank)))
            set_feet(rig, side, sign, 19)
            aim_chain(rig, ARM, side, (sign * .58, -.49, -.64), (sign * .05, -.76, .65))
        close_grip(rig, side, sign, .78)


def pose_cycle(body, rig, phase):
    # Keep the saddle and crank fixed through the loop. The rider's wrists stay
    # at the bar while each foot follows its opposing pedal.
    rig.location.z = body.location.z = .015
    lean(rig, 36)
    bpy.context.view_layer.update()
    axle = Vector((0, -.39, .34))
    pedal_radius = .127
    crank = math.radians((108, 198, 288, 18)[phase])
    pedal_points = []
    for side, sign in SIDES:
        pedal = axle + Vector((sign * .14, -sign * pedal_radius * math.cos(crank),
                               sign * pedal_radius * math.sin(crank)))
        # The ankle sits above and behind the pedal's forefoot contact.
        ankle = pedal + Vector((0, .125, .05)) - rig.location
        chain_target(rig, LEG, side, ankle, Vector((sign * .38, -1, 0)))
        set_feet(rig, side, sign, 4)
        handle = Vector((sign * .20, -.64, 1.22)) - rig.location
        chain_target(rig, ARM, side, handle, Vector((sign * .72, .05, -1)))
        close_grip(rig, side, sign)
        pedal_points.append(tuple(pedal))
    bpy.context.view_layer.update()
    return {
        "kind": "stationary_bike", "seat": (0, .025, .817), "axle": tuple(axle),
        "pedals": pedal_points, "grips": [gripping_point(rig, side) for side, _ in SIDES],
    }


def exercise_pose(body, rig, clip, phase):
    """Apply one source-inspired exercise pose and return its framing and props."""
    if phase not in range(4):
        raise ValueError("Exercise phase must be one of the four distinct atlas beats")
    if clip in ("curls", "lateral_raises"):
        equipment = pose_dumbbells(rig, clip, phase)
    elif clip == "squats":
        equipment = pose_squat(rig, phase)
    elif clip == "jogging":
        pose_jog(rig, phase)
        equipment = None
    elif clip == "stationary_cycling":
        equipment = pose_cycle(body, rig, phase)
        return {"angle": -68, "grounded": False, "equipment": equipment}
    else:
        raise ValueError(f"Unknown exercise clip {clip}")
    return {"angle": -38, "grounded": True, "equipment": equipment}
