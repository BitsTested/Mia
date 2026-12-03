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


VIEWS = (("front", 0), ("three-quarter-front", -35), ("side", -85),
         ("three-quarter-rear", -137), ("rear", 180))
# Arm, forearm, thigh and shank directions in anatomical standing coordinates.
POSES = {
    "standing": ((.94, -.11, -.32), (.98, -.16, -.12), (.34, -.05, -.94), (.34, .01, -.94)),
    "seated": ((.91, -.13, -.41), (.98, -.17, -.11), (.43, -.90, -.12), (.08, .13, -.99)),
    "supine": ((.95, .02, -.31), (.98, .01, -.14), (.34, -.04, -.94), (.33, .03, -.94)),
}
POSE_FRAMES = {"standing": 1, "seated": 31, "supine": 61}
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


def set_pose(body, rig, name, phase=0):
    body.location = rig.location = (0, 0, 0)
    body.rotation_euler = rig.rotation_euler = (0, 0, 0)
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = (1, 0, 0, 0)
    upper, forearm, thigh, calf = POSES[name]
    for side, sign in (("L", 1), ("R", -1)):
        aim(rig, f"upperarm01.{side}", f"lowerarm01.{side}",
            (sign * upper[0], upper[1], upper[2] + phase))
        aim(rig, f"lowerarm01.{side}", f"wrist.{side}",
            (sign * forearm[0], forearm[1], forearm[2] + .8 * phase))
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
    gate, anatomy = add_review_material(body)
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.cycles.use_denoising = False
    scene.cycles.samples = args.samples
    lights = [(o, o.location.copy(), o.rotation_euler.to_quaternion())
              for o in scene.objects if o.type == "LIGHT"]
    study = {"source_head": ref, "poses": {}, "pixel": {}, "anatomy": anatomy,
             "pose_frames": POSE_FRAMES, "mesh_qa": {}}
    for name in POSES:
        rotation = set_pose(body, rig, name)
        study["mesh_qa"][name] = audit_deformation(body, rig)
        points = evaluated_points(body)
        dimensions = [(min(p[k] for p in points), max(p[k] for p in points)) for k in range(3)]
        center = Vector(tuple((low + high) / 2 for low, high in dimensions))
        place_studio_lights(lights, center, rotation)
        local = [rotation.inverted() @ (p - center) for p in points]
        span = max(p.z for p in local) - min(p.z for p in local)
        scale = max(1.84, span * SIZE[0] / SIZE[1] + .23)
        review = {}
        for view, angle in VIEWS:
            set_camera(camera, center, rotation, angle, scale)
            review[view] = camera_anchors(scene, camera, rig, points, view, scale)
            render(scene, review_folder / f"{name}-{view}.png")
        study["poses"][name] = review
        set_camera(camera, center, rotation, 0, scale)
        gate.inputs[1].default_value = 1
        scene.cycles.samples = max(4, args.samples // 3)
        pixel = []
        for number, phase in enumerate((-.21, -.105, .055, .16, .055, -.105)):
            set_pose(body, rig, name, phase)
            pixel.append(camera_anchors(scene, camera, rig, evaluated_points(body), name, scale))
            render(scene, pixel_folder / f"{name}-{number:02d}.png")
        study["pixel"][name] = pixel
        gate.inputs[1].default_value = 0
        scene.cycles.samples = args.samples

    place_studio_lights(lights, Vector((0, 0, .85)), Quaternion())
    save_pose_scene(scene, body, rig, camera, output / "mia-pose-qa.blend")
    (output / "view-anchors.json").write_text(json.dumps(study, indent=2) + "\n")


if __name__ == "__main__":
    main()
