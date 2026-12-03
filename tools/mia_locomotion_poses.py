"""Pose the recovered MIA rig for the approved idle, speech and walking beats."""

import math

import bpy
from mathutils import Quaternion, Vector

from render_pose_qa import aim


# Standing rig coordinates put the front in the negative Y direction.
WALK_VIEW = {"down": 0, "up": 180, "left": 85, "right": -85}
# Thigh swing, knee flexion, ankle pitch. Positive swing takes the leg back.
CONTACT = (-.35, .12, -.14)
PUSH_OFF = (.31, .25, .32)
SUPPORT = (-.07, .06, .01)
SWING = (.03, .96, .35)
GAIT = ((CONTACT, PUSH_OFF), (SUPPORT, SWING),
        (PUSH_OFF, CONTACT), (SWING, SUPPORT))
GESTURE_FOREARMS = (
    (.13, -.18, -.98),
    (.71, -.36, .55),
    (.76, -.26, .68),
    (.90, -.32, .28),
)


def orient_ankle(rig, side, yaw, pitch):
    bpy.context.view_layer.update()
    ankle = rig.pose.bones[f"foot.{side}"]
    rest = ankle.bone.matrix_local.to_quaternion()
    target = Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), pitch) @ rest
    ankle.rotation_quaternion @= ankle.matrix.to_quaternion().inverted() @ target


def aim_palm_up(rig, side, direction):
    wrist_name = f"wrist.{side}"
    middle_name = f"finger3-1.{side}"
    aim(rig, wrist_name, middle_name, direction)
    bpy.context.view_layer.update()
    wrist = rig.pose.bones[wrist_name]
    forward = (rig.pose.bones[middle_name].head - wrist.head).normalized()
    across = rig.pose.bones[f"finger5-1.{side}"].head - rig.pose.bones[f"finger2-1.{side}"].head
    thumb_to_little = (across - forward * forward.dot(across)).normalized()
    target = Vector((0, 0, 1)).cross(forward).normalized()
    basis = wrist.matrix.to_quaternion()
    turn = thumb_to_little.rotation_difference(target)
    wrist.rotation_quaternion @= basis.inverted() @ turn @ basis


def relax_fingers(rig, side, sign):
    bpy.context.view_layer.update()
    wrist = rig.pose.bones[f"wrist.{side}"]
    forward = rig.pose.bones[f"finger3-1.{side}"].head - wrist.head
    across = rig.pose.bones[f"finger5-1.{side}"].head - rig.pose.bones[f"finger2-1.{side}"].head
    palm = sign * forward.cross(across).normalized()
    for segment, angle in ((1, .26), (2, .33)):
        bpy.context.view_layer.update()
        for finger in range(2, 6):
            joint = rig.pose.bones[f"finger{finger}-{segment}.{side}"]
            axis = (joint.tail - joint.head).cross(palm).normalized()
            joint.rotation_quaternion @= Quaternion(joint.matrix.to_quaternion().inverted() @ axis, angle)


def walk_pose(rig, clip, phase):
    for (side, sign), (swing, knee, pitch) in zip((("L", 1), ("R", -1)), GAIT[phase]):
        aim(rig, f"upperleg01.{side}", f"lowerleg01.{side}",
            (-sign * .022, math.sin(swing), -math.cos(swing)))
        shank = swing + knee
        aim(rig, f"lowerleg01.{side}", f"foot.{side}",
            (sign * .035, math.sin(shank), -math.cos(shank)))
        orient_ankle(rig, side, sign * .09, pitch)
        # The opposite arm leads the advancing leg. Keep the elbow soft.
        aim(rig, f"upperarm01.{side}", f"lowerarm01.{side}",
            (sign * .51, -swing * .96 - .07, -.86))
        aim(rig, f"lowerarm01.{side}", f"wrist.{side}",
            (sign * .14, -swing * .93 - .34, -.93))
        relax_fingers(rig, side, sign)
    return WALK_VIEW[clip]


def conversation_pose(rig, clip, phase):
    shifted = clip == "idle" and phase == 2
    gesture = phase if clip != "idle" else 0
    # The near hand sits on the hip. The front offset keeps the fingers free.
    aim(rig, "upperarm01.R", "lowerarm01.R", (-.69, .05, -.73))
    aim(rig, "lowerarm01.R", "wrist.R", (.55, -.65, -.49))
    aim(rig, "wrist.R", "finger3-1.R", (.87, -.39, -.30))
    aim(rig, "upperarm01.L", "lowerarm01.L", (.52, -.14, -.86))
    aim(rig, "lowerarm01.L", "wrist.L", GESTURE_FOREARMS[gesture])
    if gesture:
        aim_palm_up(rig, "L", GESTURE_FOREARMS[gesture])
    aim(rig, "upperleg01.R", "lowerleg01.R", (-.21, .05, -.98))
    aim(rig, "lowerleg01.R", "foot.R", (-.13, .05, -.99))
    aim(rig, "upperleg01.L", "lowerleg01.L", (.03, -.16 if shifted else -.11, -.99))
    aim(rig, "lowerleg01.L", "foot.L", (.03, .12 if shifted else .06, -.99))
    orient_ankle(rig, "R", -.25, .02)
    orient_ankle(rig, "L", .15, .01)
    return -35


def locomotion_pose(body, rig, clip, phase):
    """Apply a source-aligned beat after the caller has reset the rig pose."""
    if clip in WALK_VIEW:
        return walk_pose(rig, clip, phase)
    return conversation_pose(rig, clip, phase)
