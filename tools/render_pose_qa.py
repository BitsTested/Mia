"""Render the fictional MIA pose study from one editable Blender rig."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from refine_figure_surface import smoothstep
from refine_pelvic_review import refine_pelvic_review


VIEWS = (("front", 0), ("three-quarter-front", -35), ("side", -85),
         ("three-quarter-rear", -137), ("rear", 180))
# Arm, forearm, thigh and shank directions in anatomical standing coordinates.
POSES = {
    "standing": ((.94, -.11, -.32), (.98, -.16, -.12), (.34, -.05, -.94), (.34, .01, -.94)),
    "seated": ((.91, -.13, -.41), (.98, -.17, -.11), (.43, -.90, -.12), (.08, .13, -.99)),
    "supine": ((.95, .02, -.31), (.98, .01, -.14), (.34, -.04, -.94), (.33, .03, -.94)),
}
POSE_FRAMES = {"standing": 1, "seated": 31, "supine": 61}
MOTION_FRAMES = {"standing": 12, "seated": 12, "supine": 12, "shower": 20}
MOTION_DURATION_MS = {"standing": 80, "seated": 80, "supine": 80, "shower": 90}
SHOWER_VIEWS = (VIEWS[1],)
SIZE = (576, 512)
SOURCE_SIZE = (448, 576)
SOURCE_ORTHO = 1.94


def add_review_material(body):
    mesh = body.data
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    normals = np.empty_like(coords)
    mesh.vertices.foreach_get("co", coords)
    mesh.vertices.foreach_get("normal", normals)
    coords = coords.reshape((-1, 3))
    normals = normals.reshape((-1, 3))
    x, y, z = coords.T
    side = np.abs(x)
    # The axillary hollow sits between the anterior and posterior folds.
    axilla = np.hypot((side - .190) / .041, (z - 1.270) / .055)
    ax_depth = 1 - smoothstep(abs(y), .012, .049)
    hollow = (1 - smoothstep(axilla, .09, .85)) * ax_depth
    fold = np.exp(-((axilla - .66) / .18)**2) * (1 - smoothstep(axilla, .78, 1)) * ax_depth
    # Separate the posterior landmark from the existing anterior pelvic layer.
    posterior = np.hypot(x / .015, (y - .028) / .021)
    pelvic = smoothstep(z, .783, .801) * (1 - smoothstep(z, .820, .837))
    recess = (1 - smoothstep(posterior, .03, .59)) * pelvic
    rim = np.exp(-((posterior - .51) / .20)**2) * (1 - smoothstep(posterior, .73, 1)) * pelvic
    displacement = -.0028 * hollow + .0011 * fold - .0028 * recess + .0007 * rim
    key = body.shape_key_add(name="MIA axillary and posterior landmarks", from_mix=False)
    key.data.foreach_set("co", (coords + normals * displacement[:, None]).astype(np.float32).ravel())
    key.value = 1

    tone = mesh.color_attributes.new(name="MIA anatomical landmarks", type="FLOAT_COLOR", domain="POINT")
    values = np.ones((len(coords), 4), np.float32)
    values[:, :3] -= (hollow * .09 + recess * .26 + rim * .10)[:, None] * np.array((.77, 1, .88))
    tone.data.foreach_set("color", values.ravel())
    tree = body.active_material.node_tree
    skin = tree.nodes.get("Principled BSDF").inputs["Base Color"]
    original = skin.links[0].from_socket
    material = tree.nodes.new("ShaderNodeVertexColor")
    material.layer_name = tone.name
    material.label = "Local anatomical shading"
    material.location = (-288, 615)
    landmarks = tree.nodes.new("ShaderNodeMixRGB")
    landmarks.blend_type = "MULTIPLY"
    landmarks.label = "Axillary and posterior detail"
    landmarks.inputs[0].default_value = 1
    landmarks.location = (6, 638)
    tree.links.new(original, landmarks.inputs[1])
    tree.links.new(material.outputs["Color"], landmarks.inputs[2])

    tan = tree.nodes.new("ShaderNodeMixRGB")
    tan.blend_type = "MULTIPLY"
    tan.label = "Warm body tan"
    tan.inputs[0].default_value = .82
    tan.inputs[2].default_value = (.96, .86, .79, 1)
    tan.location = (235, 620)
    tree.links.new(landmarks.outputs[0], tan.inputs[1])
    tree.nodes.get("Principled BSDF").location = (460, 620)
    tree.nodes.get("Material Output").location = (772, 620)

    # Opaque evaluation layer for game-scale frames from the same rig.
    top = ((1 - smoothstep(side, .164, .174))
           * smoothstep(z, 1.047, 1.067) * (1 - smoothstep(z, 1.365, 1.389)))
    shorts = ((1 - smoothstep(side, .245, .261))
              * smoothstep(z, .581, .607) * (1 - smoothstep(z, .985, 1.001)))
    coverage = mesh.attributes.new(name="MIA pixel fitting layer", type="FLOAT", domain="POINT")
    coverage.data.foreach_set("value", np.maximum(top, shorts).astype(np.float32))
    attribute = tree.nodes.new("ShaderNodeAttribute")
    attribute.attribute_name = coverage.name
    attribute.location = (-210, 884)
    gate = tree.nodes.new("ShaderNodeMath")
    gate.operation = "MULTIPLY"
    gate.label = "Pixel fitting layer on/off"
    gate.inputs[1].default_value = 0
    gate.location = (16, 900)
    fitting = tree.nodes.new("ShaderNodeMixRGB")
    fitting.label = "Charcoal training layer"
    fitting.inputs[2].default_value = (.032, .027, .047, 1)
    fitting.location = (237, 896)
    tree.links.new(tan.outputs[0], fitting.inputs[1])
    tree.links.new(attribute.outputs["Fac"], gate.inputs[0])
    tree.links.new(gate.outputs[0], fitting.inputs[0])
    tree.links.new(fitting.outputs[0], skin)
    return gate, {
        "maximum_rest_displacement_mm": round(float(np.max(np.abs(displacement))) * 1000, 3),
        "axillary_vertices": int(np.count_nonzero((hollow + fold) > .001)),
        "posterior_vertices": int(np.count_nonzero((recess + rim) > .001)),
        "body_vertex_count": len(coords),
    }


def aim(rig, bone_name, end_name, direction):
    bpy.context.view_layer.update()
    bone = rig.pose.bones[bone_name]
    current = rig.pose.bones[end_name].head - bone.head
    turn = current.rotation_difference(Vector(direction))
    basis = bone.matrix.to_quaternion()
    bone.rotation_quaternion @= basis.inverted() @ turn @ basis


def orient_foot(rig, side, outward):
    bpy.context.view_layer.update()
    bone = rig.pose.bones["foot." + side]
    basis = bone.matrix.to_quaternion()
    target = Quaternion((0, 0, 1), outward) @ bone.bone.matrix_local.to_quaternion()
    bone.rotation_quaternion @= basis.inverted() @ target


def evaluated_points(body):
    evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [evaluated.matrix_world @ vertex.co for vertex in evaluated.data.vertices]


def audit_deformation(body, rig):
    smoothing = body.modifiers["Surface polish"]
    smoothing.show_viewport = False
    bpy.context.view_layer.update()
    mesh = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    mesh.calc_loop_triangles()
    points = [v.co.copy() for v in mesh.vertices]
    faces = [tuple(t.vertices) for t in mesh.loop_triangles]
    region = {}
    for index, triangle in enumerate(faces):
        x, y, z = sum((body.data.vertices[i].co for i in triangle), Vector()) / 3
        if .132 < abs(x) < .258 and abs(y) < .086 and 1.139 < z < 1.348:
            region[index] = "underarm"
        elif abs(x) < .10 and abs(y) < .113 and .744 < z < .940:
            region[index] = "pelvis"
    tree = BVHTree.FromPolygons(points, faces, all_triangles=True, epsilon=0)
    overlaps = {"underarm": 0, "pelvis": 0}
    for a, b in tree.overlap(tree):
        if a < b and (a in region or b in region) and not set(faces[a]).intersection(faces[b]):
            for area in {region.get(a), region.get(b)} - {None}:
                overlaps[area] += 1
    smoothing.show_viewport = True
    bpy.context.view_layer.update()
    length_error = max(abs((bone.tail - bone.head).length - bone.bone.length) for bone in rig.pose.bones)
    if any(overlaps.values()) or length_error > .0001:
        raise ValueError(f"Pose deformation check failed: {overlaps}, bone length error {length_error}")
    return {"nonadjacent_triangle_intersections": overlaps,
            "bone_length_error_mm": round(length_error * 1000, 6)}


def shower_arms(sign, phase, wash):
    # Lowered hands, valve reach, and hands raised toward the hair.
    lowered = ((sign * .53, -.12, -.85), (sign * .33, -.17, -.93))
    valve = ((.76, -.48, -.43), (.86, -.48, .05)) if sign == 1 else lowered
    gathered = ((sign * .88, -.14, .47), (sign * .32, -.62, .58))
    hair = ((sign * .72, .09, .69), (-sign * .87, -.06, .48))
    schedule = (lowered, valve, valve, gathered, hair, hair, gathered, valve, valve, lowered)
    points = (0, .16, .22, .34, .47, .69, .76, .83, .87, 1)
    step = next(index for index in range(len(points) - 1) if phase <= points[index + 1])
    amount = float(smoothstep(phase, points[step], points[step + 1]))
    arms = [Vector(a).lerp(Vector(b), amount) for a, b in zip(schedule[step], schedule[step + 1])]
    arms[1].y += wash * .16 * math.sin(math.tau * (4 * phase + (sign + 1) / 8))
    arms[1].z += wash * .12 * math.cos(math.tau * (4 * phase + (sign + 1) / 8))
    if sign == 1:
        turn_on = smoothstep(phase, .15, .19) * (1 - smoothstep(phase, .22, .28))
        turn_off = smoothstep(phase, .81, .85) * (1 - smoothstep(phase, .87, .94))
        arms[1].z += .11 * float(turn_on + turn_off)
    return arms


def set_pose(body, rig, name, phase=None):
    body.location = rig.location = (0, 0, 0)
    body.rotation_euler = rig.rotation_euler = (0, 0, 0)
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = (1, 0, 0, 0)
    upper, forearm, thigh, calf = POSES["standing" if name == "shower" else name]
    lift, sweep = 0, 0
    wash = 0
    if name == "shower":
        phase = phase or 0
        wash = float(smoothstep(phase, .36, .50) * (1 - smoothstep(phase, .67, .76)))
        thigh = (.13, -.04, -.99)
        calf = (.13, .02, -.99)
    if phase is not None and name != "shower":
        theta = math.tau * phase
        lift = .225 * math.sin(theta) - .026 * math.sin(2 * theta)
        sweep = .105 * math.cos(theta)
    for side, sign in (("L", 1), ("R", -1)):
        if name == "shower":
            upper_aim, forearm_aim = shower_arms(sign, phase, wash)
        else:
            upper_aim = (sign * upper[0], upper[1] + sign * .35 * sweep, upper[2] + lift)
            forearm_aim = (sign * forearm[0], forearm[1] + .9 * sweep, forearm[2] + .65 * lift)
        aim(rig, f"upperarm01.{side}", f"lowerarm01.{side}", upper_aim)
        aim(rig, f"lowerarm01.{side}", f"wrist.{side}", forearm_aim)
        if wash > 0:
            wrist = f"wrist.{side}"
            finger = f"finger3-1.{side}"
            bpy.context.view_layer.update()
            current = rig.pose.bones[finger].head - rig.pose.bones[wrist].head
            target = Vector((-sign * .91, -.12, .34))
            aim(rig, wrist, finger, current.normalized().lerp(target, .75 * wash))
        aim(rig, f"upperleg01.{side}", f"lowerleg01.{side}", (sign * thigh[0], *thigh[1:]))
        aim(rig, f"lowerleg01.{side}", f"foot.{side}", (sign * calf[0], *calf[1:]))
        orient_foot(rig, side, math.radians(sign * 12))
    angle = -math.pi / 2 if name == "supine" else 0
    body.rotation_euler.x = rig.rotation_euler.x = angle
    bpy.context.view_layer.update()
    base = min(p.z for p in evaluated_points(body))
    body.location.z = rig.location.z = -base
    bpy.context.view_layer.update()
    return Quaternion((1, 0, 0), angle)


def set_camera(camera, center, rotation, angle, scale):
    azimuth = math.radians(angle)
    direction = Vector((math.sin(azimuth), -math.cos(azimuth), .026))
    camera.location = center + rotation @ (direction * 4)
    camera.rotation_euler = (rotation @ (-direction).to_track_quat("-Z", "Y")).to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = scale
    bpy.context.view_layer.update()


def screen_point(scene, camera, point):
    projection = world_to_camera_view(scene, camera, point)
    return (projection.x * scene.render.resolution_x,
            (1 - projection.y) * scene.render.resolution_y)


def camera_anchors(scene, camera, rig, points, view, scale):
    head = rig.matrix_world @ rig.pose.bones["head"].head
    # The camera is orthographic. Transform the points to camera space once
    # and use the same image-plane scale on both axes.
    camera_inverse = camera.matrix_world.inverted()
    aspect = SIZE[0] / SIZE[1]
    projected = [camera_inverse @ p for p in points]
    clip = (min(p.x for p in projected) / scale + .5, min(p.y for p in projected) / scale * aspect + .5,
            max(p.x for p in projected) / scale + .5, max(p.y for p in projected) / scale * aspect + .5)
    if min(clip[:2]) <= .018 or max(clip[2:]) >= .982:
        raise ValueError(f"Crop clearance too small in {view}: {clip}")
    return {"head": screen_point(scene, camera, head), "frame_bounds": clip,
            "portrait_scale": max(SIZE) * SOURCE_ORTHO / (max(SOURCE_SIZE) * scale)}


def render(scene, path):
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def place_studio_lights(lights, center, rotation):
    origin = Vector((0, 0, .85))
    for light, location, orientation in lights:
        light.location = center + rotation @ (location - origin)
        light.rotation_euler = (rotation @ orientation).to_euler()


def save_pose_scene(scene, body, rig, camera, path):
    for name, frame in POSE_FRAMES.items():
        set_pose(body, rig, name)
        scene.timeline_markers.new(name.title(), frame=frame)
        for obj in (body, rig):
            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)
        for bone in rig.pose.bones:
            bone.keyframe_insert(data_path="rotation_quaternion", frame=frame)
    for obj in (body, rig):
        for curve in obj.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = "CONSTANT"
    scene.frame_start, scene.frame_end = 1, 90
    scene.frame_set(1)
    set_camera(camera, Vector((0, -.02, .86)), Quaternion(), 0, 2.21)
    scene.render.filepath = "//"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--motion-samples", type=int, default=8)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    output = args.output.resolve()
    review_folder = output / "pose-source"
    review_folder.mkdir(exist_ok=True, parents=True)
    pixel_folder = output / "pixel-source"
    pixel_folder.mkdir(exist_ok=True)
    scene = bpy.context.scene
    body = bpy.data.objects["MIA body"]
    rig = bpy.data.objects["Character pose"]
    camera = scene.camera
    scene.render.resolution_x, scene.render.resolution_y = SOURCE_SIZE
    ref = {}
    for label, angle in VIEWS:
        angle = math.radians(angle)
        camera.location = (4 * math.sin(angle), -4 * math.cos(angle), .95)
        camera.rotation_euler = (Vector((0, 0, .85)) - camera.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        ref[label] = screen_point(scene, camera, rig.matrix_world @ rig.pose.bones["head"].head)
    _, anatomy = add_review_material(body)
    anatomy.update(refine_pelvic_review(body))
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.cycles.use_denoising = False
    scene.cycles.samples = args.samples
    lights = [(o, o.location.copy(), o.rotation_euler.to_quaternion())
              for o in scene.objects if o.type == "LIGHT"]
    manifest_path = output / "view-anchors.json"
    study = {"source_head": ref, "poses": {}, "pixel": {}, "anatomy": anatomy,
             "pose_frames": POSE_FRAMES, "mesh_qa": {}, "motion_mesh_qa": {},
             "duration_ms": MOTION_DURATION_MS}
    cameras = {}
    for name, count in MOTION_FRAMES.items():
        rotation = set_pose(body, rig, name)
        if name in POSES:
            study["mesh_qa"][name] = audit_deformation(body, rig)
        rest = evaluated_points(body)
        center = Vector(tuple((min(p[k] for p in rest) + max(p[k] for p in rest)) / 2 for k in range(3)))
        high = max((rotation.inverted() @ (p - center)).z for p in rest)
        low = min((rotation.inverted() @ (p - center)).z for p in rest)
        scale = max(1.84, (high - low) * SIZE[0] / SIZE[1] + (.42 if name == "shower" else .23))
        cameras[name] = center, rotation, scale
        place_studio_lights(lights, center, rotation)
        views = SHOWER_VIEWS if name == "shower" else VIEWS
        study["pixel"][name] = {label: [] for label, _ in views}
        study["motion_mesh_qa"][name] = []
        if name == "shower":
            set_pose(body, rig, name, .20)
            set_camera(camera, center, rotation, views[0][1], scale)
            fingertip = rig.matrix_world @ rig.pose.bones["finger3-3.L"].tail
            fixture = screen_point(scene, camera, fingertip)
        for number in range(count):
            set_pose(body, rig, name, number / count)
            print(f"Checking {name} phase {number + 1}/{count}", flush=True)
            study["motion_mesh_qa"][name].append(audit_deformation(body, rig))
            points = evaluated_points(body)
            for view, angle in views:
                set_camera(camera, center, rotation, angle, scale)
                anchors = camera_anchors(scene, camera, rig, points, f"{name}-{view}", scale)
                if name == "shower":
                    anchors["fixture"] = fixture
                study["pixel"][name][view].append(anchors)
    if args.audit_only:
        manifest_path.write_text(json.dumps(study, indent=2) + "\n")
        return
    for name in ("shower", *POSES):
        scene.cycles.samples = max(args.motion_samples, 16) if name == "shower" else args.motion_samples
        center, rotation, scale = cameras[name]
        place_studio_lights(lights, center, rotation)
        views = SHOWER_VIEWS if name == "shower" else VIEWS
        count = MOTION_FRAMES[name]
        for number in range(count):
            set_pose(body, rig, name, number / count)
            for view, angle in views:
                set_camera(camera, center, rotation, angle, scale)
                render(scene, pixel_folder / f"{name}-{view}-{number:02d}.png")
    scene.cycles.samples = args.samples
    for name in POSES:
        center, rotation, scale = cameras[name]
        set_pose(body, rig, name)
        points = evaluated_points(body)
        place_studio_lights(lights, center, rotation)
        study["poses"][name] = {}
        for view, angle in VIEWS:
            set_camera(camera, center, rotation, angle, scale)
            study["poses"][name][view] = camera_anchors(scene, camera, rig, points, view, scale)
            render(scene, review_folder / f"{name}-{view}.png")
    place_studio_lights(lights, Vector((0, 0, .85)), Quaternion())
    save_pose_scene(scene, body, rig, camera, output / "mia-pose-qa.blend")
    manifest_path.write_text(json.dumps(study, indent=2) + "\n")


if __name__ == "__main__":
    main()
