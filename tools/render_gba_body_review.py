"""Render shared MIA body poses for a separately reviewed 84-slot sprite atlas."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Quaternion, Vector
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
from mia_character import GBA_CLIPS, GBA_FRAMES, HEIGHT, WIDTH
from render_pose_qa import evaluated_points, place_studio_lights


SCALE = 4
RENDER_SIZE = (WIDTH * SCALE, HEIGHT * SCALE)
WALK_PHASES = (0, 1, 2, 3, 2, 1)
EXERCISE_PHASES = (0, 1, 2, 2, 1, 3, 3, 0)
EXERCISES = ("curls", "squats", "stationary_cycling", "jogging", "lateral_raises")
DIRECTIONS = ("down", "up", "left", "right")


def pose_key(clip, step):
    if clip == "idle":
        return clip, step - step % 2
    if clip.startswith("talk"):
        return ("talk0", step) if step else ("idle", 0)
    if clip in DIRECTIONS:
        return clip, WALK_PHASES[step]
    return clip, EXERCISE_PHASES[step]


def clear_pose(body, rig):
    for obj in (body, rig):
        obj.location = (0, 0, 0)
        obj.rotation_euler = (0, 0, 0)
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = (1, 0, 0, 0)
        bone.location = (0, 0, 0)
        bone.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def pixel_point(scene, camera, point):
    location = world_to_camera_view(scene, camera, point)
    return Vector((location.x * WIDTH, (1 - location.y) * HEIGHT))


def setup_camera(scene, camera, rig, points, angle, grounded):
    yaw = math.radians(angle)
    view = Vector((math.sin(yaw), -math.cos(yaw), .19))
    center = Vector((0, -.025, .89))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.02
    camera.location = center + view * 4
    camera.rotation_euler = (-view).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()

    # Register the root horizontally and the sole or equipment floor vertically.
    # An asymmetrical gesture may need more space on the extended-hand side.
    projected = [pixel_point(scene, camera, point) for point in points]
    left, right_edge = min(p.x for p in projected), max(p.x for p in projected)
    if right_edge - left > WIDTH - 12:
        camera.data.ortho_scale *= (right_edge - left) / (WIDTH - 12)
        bpy.context.view_layer.update()
        projected = [pixel_point(scene, camera, point) for point in points]
        left, right_edge = min(p.x for p in projected), max(p.x for p in projected)
    right = camera.matrix_world.to_quaternion() @ Vector((1, 0, 0))
    up = camera.matrix_world.to_quaternion() @ Vector((0, 1, 0))
    screen_center = pixel_point(scene, camera, center)
    world_to_pixel = (pixel_point(scene, camera, center + right) - screen_center).length
    root = rig.matrix_world @ rig.pose.bones["root"].head
    floor = max(p.y for p in projected) if grounded else pixel_point(
        scene, camera, Vector((0, 0, 0))).y
    preferred = pixel_point(scene, camera, root).x - WIDTH / 2
    shift = min(max(preferred, right_edge - (WIDTH - 6)), left - 6)
    camera.location += right * (shift / world_to_pixel)
    camera.location += up * ((HEIGHT - 10 - floor) / world_to_pixel)
    bpy.context.view_layer.update()


def pose_scene(scene, body, rig, camera, lights, head_indices, key):
    clip, phase = key
    clear_pose(body, rig)
    if clip in EXERCISES:
        from mia_training_poses import exercise_pose
        activity = exercise_pose(body, rig, clip, phase)
    else:
        from mia_locomotion_poses import locomotion_pose
        activity = {"angle": locomotion_pose(body, rig, clip, phase), "grounded": True}
    bpy.context.view_layer.update()

    points = evaluated_points(body)
    grounding = Vector((0, 0, 0))
    if activity.get("grounded", True):
        floor = min(point.z for point in points)
        grounding.z = -floor
        body.location += grounding
        rig.location += grounding
        bpy.context.view_layer.update()
        points = evaluated_points(body)
    angle = activity["angle"]
    place_studio_lights(lights, Vector((0, -.02, .87)), Quaternion((0, 0, 1), math.radians(angle)))
    setup_camera(scene, camera, rig, points, angle, activity.get("grounded", True))

    neck_bone = next((rig.pose.bones.get(name) for name in ("neck01", "neck", "head")
                      if rig.pose.bones.get(name) is not None))
    neck = pixel_point(scene, camera, rig.matrix_world @ neck_bone.head)
    bald_head = [pixel_point(scene, camera, points[index]) for index in head_indices]
    top = min(point.y for point in bald_head)
    crown = tuple(pixel_point(scene, camera, rig.matrix_world @ rig.pose.bones["head"].tail))
    error = max(abs((bone.tail - bone.head).length - bone.bone.length) for bone in rig.pose.bones)
    if error > .0001:
        raise ValueError(f"Bone length changed in {clip}/{phase}: {error}")
    equipment = activity.get("equipment")
    if equipment:
        def project(coordinate):
            return tuple(pixel_point(scene, camera, Vector(coordinate) + grounding))

        equipment = {**equipment, "grips": [project(point) for point in equipment["grips"]]}
        if equipment["kind"] == "stationary_bike":
            # The bike points are already in room space at the fixed saddle height.
            equipment.update({name: tuple(pixel_point(scene, camera, Vector(equipment[name])))
                              for name in ("seat", "axle")})
            equipment["pedals"] = [tuple(pixel_point(scene, camera, Vector(point)))
                                   for point in equipment["pedals"]]
    return {"crown": (crown[0], top), "neck": tuple(neck), "angle": angle,
            "equipment": equipment, "bone_length_error_mm": round(error * 1000, 6)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--clip", action="append", choices=GBA_CLIPS)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    body, rig = (bpy.data.objects[name] for name in ("MIA body", "Character pose"))
    if len(body.data.vertices) != 13380 or len(rig.data.bones) != 163:
        raise ValueError("Use the original MIA figure and rig")
    for obj in (body, rig):
        obj.animation_data_clear()
    head_indices = [v.index for v in body.data.vertices if v.co.z >= 1.53 and abs(v.co.x) <= .125]
    scene, camera = bpy.context.scene, bpy.context.scene.camera
    lights = [(lamp, lamp.location.copy(), lamp.rotation_euler.to_quaternion())
              for lamp in scene.objects if lamp.type == "LIGHT"]
    scene.render.resolution_x, scene.render.resolution_y = RENDER_SIZE
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = False

    frames = [(index, clip, step, pose_key(clip, step)) for index, (clip, step) in enumerate(GBA_FRAMES)
              if not args.clip or clip in args.clip]
    keys = dict.fromkeys(key for _, _, _, key in frames)
    manifest = {
        "body_sha256": sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
        "poses": {},
        "frames": [{"index": index, "clip": clip, "step": step, "pose": f"{key[0]}-{key[1]}"}
                   for index, clip, step, key in frames],
    }
    for key in keys:
        slug = f"{key[0]}-{key[1]}"
        print(f"Rendering {slug}", flush=True)
        record = pose_scene(scene, body, rig, camera, lights, head_indices, key)
        path = args.output / f"{slug}.png"
        scene.render.filepath = str(path.resolve())
        bpy.ops.render.render(write_still=True)
        with Image.open(path) as image:
            bounds = image.getchannel("A").point(lambda color: 255 if color >= 128 else 0).getbbox()
        if bounds is None or min(bounds[0], bounds[1], RENDER_SIZE[0] - bounds[2],
                                 RENDER_SIZE[1] - bounds[3]) < 4:
            raise ValueError(f"Clipped or empty figure in {slug}: {bounds}")
        record["bounds"] = bounds
        manifest["poses"][slug] = record
    (args.output / "body-source.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
