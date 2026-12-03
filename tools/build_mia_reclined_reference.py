"""Render a neutral reclined mobility study from MIA's existing fictional rig."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_pose_qa import DETAIL_CELL, CELL, composite, content_box, make_pixel_frames
from recover_figure_study import standing_portraits
from render_pose_qa import SIZE, aim, audit_deformation, camera_anchors, evaluated_points, orient_foot
from render_pose_qa import place_studio_lights, render, screen_point, set_camera


VIEW, ANGLE = "three-quarter-front", -35
RAISED_VIEW_DIRECTION = (-.70, -.45, .55)
RAISED_OBLIQUE_WORLD = (-.66, -.43, .62)
OBLIQUE_FILL_WATTS = 35
OBLIQUE_FILL_SIZE_METERS = 2.6
# Saved head landmark for the matching recovered relaxed reference camera.
REFERENCE_HEAD = (231.9043, 80.1251)
BACKDROP = "#252132"


def angle_at(first, joint, last):
    return math.degrees((first - joint).angle(last - joint))


def recline(body, rig, raised):
    for obj in (body, rig):
        obj.animation_data_clear()
        obj.location = (0, 0, 0)
        obj.rotation_euler = (0, 0, 0)
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = Quaternion()
    for side, sign in (("L", 1), ("R", -1)):
        # Rest the arms away from the torso to preserve the axillary creases.
        aim(rig, f"upperarm01.{side}", f"lowerarm01.{side}", (sign * .73, .025, -.69))
        aim(rig, f"lowerarm01.{side}", f"wrist.{side}", (sign * .55, -.05, -.83))
        if raised:
            # Rotate both nearly straight legs up from the hips with a small safe knee bend.
            aim(rig, f"upperleg01.{side}", f"lowerleg01.{side}", (sign * .20, -.978, -.057))
            aim(rig, f"lowerleg01.{side}", f"foot.{side}", (sign * .18, -.976, -.125))
        else:
            aim(rig, f"upperleg01.{side}", f"lowerleg01.{side}", (sign * .13, -.72, -.68))
            aim(rig, f"lowerleg01.{side}", f"foot.{side}", (sign * .025, .85, -.53))
            orient_foot(rig, side, math.radians(sign * 8))
            # After the global recline, keep the foot soles parallel to the table.
            foot = rig.pose.bones[f"foot.{side}"]
            target = Quaternion(Vector((1, 0, 0)), math.pi / 2) @ foot.bone.matrix_local.to_quaternion()
            foot.rotation_quaternion @= foot.matrix.to_quaternion().inverted() @ target
    rotation = Quaternion((1, 0, 0), -math.pi / 2)
    body.rotation_euler = rig.rotation_euler = rotation.to_euler()
    bpy.context.view_layer.update()
    points = evaluated_points(body)
    floor = min(p.z for p in points)
    body.location.z = rig.location.z = -floor
    bpy.context.view_layer.update()
    return rotation


def add_mattress(name, center, dimensions, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    block = bpy.context.object
    block.name = name
    block.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel = block.modifiers.new(name="Soft padded edges", type="BEVEL")
    bevel.width = .042
    bevel.segments = 4
    material = bpy.data.materials.new(name=name + " fabric")
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = .9
    block.data.materials.append(material)
    return block


def set_raised_camera(camera, center, rotation, scale, oblique):
    # The primary camera favors limb silhouette. The off-axis foot-side
    # camera provides a second natural view of the existing shading.
    direction = ((rotation.inverted() @ Vector(RAISED_OBLIQUE_WORLD))
                 if oblique else Vector(RAISED_VIEW_DIRECTION)).normalized()
    camera.location = center + rotation @ (direction * 4)
    camera.rotation_euler = (rotation @ (-direction).to_track_quat("-Z", "Y")).to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = scale
    bpy.context.view_layer.update()


def add_oblique_fill(scene, center):
    light = bpy.data.lights.new("Oblique neutral fill", type="AREA")
    light.energy = OBLIQUE_FILL_WATTS
    light.shape = "DISK"
    light.size = OBLIQUE_FILL_SIZE_METERS
    fill = bpy.data.objects.new(light.name, light)
    scene.collection.objects.link(fill)
    # Offset from the lens to lift shadows while preserving directional cues.
    fill.location = center + Vector((-.95, -.48, 1.18))
    fill.rotation_euler = (center - fill.location).to_track_quat("-Z", "Y").to_euler()


def fit_label(image, size, background=BACKDROP):
    canvas = Image.new("RGBA", size, background)
    crop = image.crop(image.getchannel("A").getbbox())
    crop.thumbnail(size, Image.Resampling.LANCZOS)
    canvas.alpha_composite(crop, ((size[0] - crop.width) // 2, (size[1] - crop.height) // 2))
    return canvas


def export_reference_sheet(output, mattress, sprite, raised, oblique):
    sheet = Image.new("RGBA", (1440, 680), BACKDROP)
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.load_default(size=29)
    regular = ImageFont.load_default(size=20)
    pose_name = "STRAIGHT-LEG RAISE" if raised else "RECLINED POSE"
    study_name = "Straight-leg mobility study" if raised else "Hook-lying mobility study"
    draw.text((24, 20), f"MIA   /   SUPPORTED {pose_name}", font=title, fill="#f3eff8")
    view_label = "Full-body lateral oblique" if oblique else "Three-quarter view"
    draw.text((25, 68), f"Fictional adult character · {study_name} · {view_label}",
              font=regular, fill="#c5b8d2")
    sheet.alpha_composite(fit_label(mattress, (940, 475)), (18, 110))
    sheet.alpha_composite(fit_label(sprite, (462, 475)), (956, 110))
    draw.text((30, 606), "Original polygonal rig and mattress support", font=regular, fill="#ede7f3")
    draw.text((975, 606), "Gen 3-inspired pixel study", font=regular, fill="#ede7f3")
    note = ("Base-mesh head in both views. No matching head illustration is registered for this angle."
            if oblique else "Base-mesh 3D head; the illustrated portrait is composited only in the pixel study.")
    draw.text((29, 640), note, font=regular, fill="#c5b8d2")
    sheet.convert("RGB").save(output / "reclined-reference-board.png")


def verify_frame(image, minimum):
    box = content_box([image])
    margin = min(box[0], box[1], image.width - box[2], image.height - box[3])
    if margin < minimum:
        raise ValueError(f"Insufficient render clearance {margin}px for {image.size}")
    return {"bounds": box, "margin": margin, "size": image.size}


def upright_reclined_view(image, roll):
    if roll is None:
        return image.transpose(Image.Transpose.ROTATE_270)
    return image.rotate(roll, Image.Resampling.BICUBIC, expand=True)


def save_editable_scene(path, scene, camera, rig, roll, source_digest):
    """Save the live armature, surface and supports, with the review camera upright."""
    path = path.resolve()
    if path == Path(bpy.data.filepath).resolve():
        raise ValueError("Choose a new path for the posed reference scene")
    path.parent.mkdir(parents=True, exist_ok=True)
    roll = roll if roll is not None else -90
    rotation = camera.rotation_euler.to_quaternion()
    camera.rotation_euler = (rotation @ Quaternion((0, 0, 1), -math.radians(roll))).to_euler()
    scene.render.filepath = "//reclined-supported.png"
    scene["MIA source rig sha256"] = source_digest
    scene.timeline_markers.clear()
    scene.timeline_markers.new("Supported reference", frame=scene.frame_current)
    for action in list(bpy.data.actions):
        if action.users == 0:
            bpy.data.actions.remove(action)
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--pose", choices=("hook", "raised"), default="hook")
    parser.add_argument("--raised-oblique", action="store_true", help="Render the side view of the raised pose")
    parser.add_argument("--save-scene", type=Path, help="Also save the editable Blender pose")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.raised_oblique and args.pose != "raised":
        parser.error("--raised-oblique requires --pose raised")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)

    scene = bpy.context.scene
    body = bpy.data.objects["MIA body"]
    rig = bpy.data.objects["Character pose"]
    camera = scene.camera
    if (len(body.data.vertices) != 13380 or len(rig.data.bones) != 163
            or "MIA pelvic review contours" not in body.data.shape_keys.key_blocks):
        raise ValueError("Open the verified MIA pose review scene")
    nodes = {node.label: node for node in body.active_material.node_tree.nodes if node.label}
    if nodes["Pixel fitting layer on/off"].inputs[1].default_value != 0:
        raise ValueError("The source scene must be in original bare-skin reference mode")

    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = False
    lights = [(ob, ob.location.copy(), ob.rotation_euler.to_quaternion())
              for ob in scene.objects if ob.type == "LIGHT"]
    raised = args.pose == "raised"
    rotation = recline(body, rig, raised)
    deformation = audit_deformation(body, rig)
    points = evaluated_points(body)
    mins = [min(v[axis] for v in points) for axis in range(3)]
    maxes = [max(v[axis] for v in points) for axis in range(3)]
    center = Vector(tuple((lo + hi) / 2 for lo, hi in zip(mins, maxes)))
    scale = 2.63 if raised else 2.27
    place_studio_lights(lights, center, rotation)
    if raised:
        set_raised_camera(camera, center, rotation, scale, args.raised_oblique)
        if args.raised_oblique:
            add_oblique_fill(scene, center)
    else:
        set_camera(camera, center, rotation, ANGLE, scale)
    frame_anchors = camera_anchors(scene, camera, rig, points, "reclined", scale)
    # Keep true vertical upright in the raised-leg review. Composite the
    # source illustration before camera roll to preserve neck registration.
    roll = None
    if raised:
        cx, cy = screen_point(scene, camera, center)
        vx, vy = screen_point(scene, camera, center + Vector((0, 0, 1)))
        roll = math.degrees(math.atan2(vy - cy, vx - cx)) + 90

    # Save the same bare body both alone for the sprite bake and with its support.
    raw_path = output / "reclined-figure.png"
    raw_memory = output / ".unturned.png"
    render(scene, raw_memory)
    try:
        with Image.open(raw_memory) as raw:
            rotated_raw = upright_reclined_view(raw.convert("RGBA"), roll)
        rotated_raw.save(raw_path)
        if not args.raised_oblique:
            composited = composite(raw_memory, standing_portraits()[VIEW], VIEW, REFERENCE_HEAD, frame_anchors)
    finally:
        raw_memory.unlink(missing_ok=True)
    if args.raised_oblique:
        sprite_source = rotated_raw
    else:
        sprite_source = upright_reclined_view(composited, roll)
        sprite_source.save(output / "reclined-illustrated.png")

    pad_height = .135
    add_mattress("Upholstered examination surface", (center.x, center.y, -.004-pad_height/2),
                 (maxes[0]-mins[0]+.29, maxes[1]-mins[1]+.27, pad_height), (.12,.094,.162,1))
    pillow_height = .047
    head = rig.matrix_world @ rig.pose.bones["head"].head
    head_points = [p for p in points if abs(p.y-head.y)<.105]
    head_bottom = min(p.z for p in head_points)
    add_mattress("Shallow head support", (head.x, head.y+.065, min(head_bottom-.003, .047)-pillow_height/2),
                 (.42, .295, pillow_height), (.205,.165,.254,1))
    mattress_path = output / "reclined-supported.png"
    render(scene, mattress_path)
    with Image.open(mattress_path) as raw:
        mattress = upright_reclined_view(raw.convert("RGBA"), roll)
    mattress.save(mattress_path)

    data = {"bare": verify_frame(rotated_raw, 12), "supported": verify_frame(mattress, 12)}
    if not args.raised_oblique:
        data["illustrated"] = verify_frame(sprite_source, 12)
    sprites = {}
    for label, cell, colors in (("detail", DETAIL_CELL, 84), ("logical", CELL, 36)):
        sprite = make_pixel_frames({"supine":[sprite_source]}, {"supine":scale}, cell=cell, colors=colors)["supine"][0]
        data[label] = verify_frame(sprite, 3)
        sprite.save(output / ("reclined-" + label + ".png"))
        sprites[label] = sprite
    export_reference_sheet(output, mattress, sprites["detail"], raised, args.raised_oblique)

    joints = {}
    head_top = max(p.z for p in head_points)
    for side in ("L", "R"):
        thigh = rig.pose.bones[f"upperleg01.{side}"]
        shank = rig.pose.bones[f"lowerleg01.{side}"]
        foot = rig.pose.bones[f"foot.{side}"]
        knee = rig.matrix_world @ shank.head
        ankle = rig.matrix_world @ foot.head
        joints[side] = {"knee_flexion_degrees": round(180-angle_at(rig.matrix_world @ thigh.head, knee, ankle), 2),
                        "knee_height_m": round(knee.z, 4), "ankle_height_m": round(ankle.z, 4),
                        "ankle_above_head_m": round(ankle.z - head_top, 4)}
    if raised and any(joint["knee_flexion_degrees"] > 12 or joint["ankle_above_head_m"] < .20
                      for joint in joints.values()):
        raise ValueError(f"Raised pose does not keep nearly extended knees above the head: {joints}")
    source = Path(bpy.data.filepath)
    source_digest = hashlib.sha256(source.read_bytes()).hexdigest()
    camera_label = "three-quarter head-side" if raised else ANGLE
    if args.raised_oblique:
        camera_label = "full-body lateral oblique"
    design = ("Base-mesh head in both true-pose outputs. Same bare-skin material and palette treatment."
              if args.raised_oblique else "Base-mesh 3D head; pixel reference uses the matching original illustrated portrait.")
    manifest = {"source": source.name, "source_sha256": source_digest,
                "samples": args.samples, "bone_count": len(rig.data.bones), "mesh_vertices": len(body.data.vertices),
                "pose": "Neutral straight-leg raise" if raised else "Neutral hook-lying mobility study",
                "camera_angle": camera_label,
                "camera_world_direction": tuple(camera.matrix_world.to_3x3().col[2].normalized()),
                "camera_roll_degrees": round(roll, 3) if roll is not None else None,
                "joint_checks": deformation,
                "measured_joints": joints, "renders": data,
                "visual_design": design}
    if args.raised_oblique:
        manifest["neutral_fill"] = {"type": "area disk", "watts": OBLIQUE_FILL_WATTS,
                                    "diameter_m": OBLIQUE_FILL_SIZE_METERS}
    (output / "reclined-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if args.save_scene:
        save_editable_scene(args.save_scene, scene, camera, rig, roll, source_digest)


if __name__ == "__main__":
    main()
