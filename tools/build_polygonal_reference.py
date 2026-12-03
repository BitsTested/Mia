"""Render MIA's polygonal figure, mesh cage, and actual rig in Blender."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont


ANGLES = (
    ("front", 0), ("three-quarter-front", -45), ("side", -90),
    ("three-quarter-rear", -135), ("rear", 180),
)
SIZE = (384, 528)
BACKGROUND = "#1e1b2a"
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
ROOT = Path(__file__).resolve().parents[1]


def copy_neutral_pose(body, rig, neutral):
    """Copy the saved relaxed turntable pose while retaining the current body's data."""
    with bpy.data.libraries.load(str(neutral), link=False) as (source, target):
        if rig.name not in source.objects:
            raise ValueError("The neutral pose file needs the MIA armature")
        target.objects = [rig.name]
    neutral_rig = target.objects[0]
    if set(rig.pose.bones.keys()) != set(neutral_rig.pose.bones.keys()):
        raise ValueError("Mismatched armature names in neutral pose source")
    for obj in (body, rig):
        obj.animation_data_clear()
        obj.location = (0, 0, 0)
        obj.rotation_euler = (0, 0, 0)
    for bone in rig.pose.bones:
        bone.matrix_basis = neutral_rig.pose.bones[bone.name].matrix_basis.copy()
    bpy.data.objects.remove(neutral_rig, do_unlink=True)
    bpy.context.view_layer.update()

    evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    coordinates = [evaluated.matrix_world @ v.co for v in evaluated.data.vertices]
    floor = min(p.z for p in coordinates)
    midpoint = (max(p.z for p in coordinates) - floor) / 2
    body.location.z = rig.location.z = -floor
    bpy.context.view_layer.update()
    return midpoint


def camera_angle(camera, center, angle):
    theta = math.radians(angle)
    direction = Vector((math.sin(theta), -math.cos(theta), .022))
    camera.location = center + 4 * direction
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 1.93
    bpy.context.view_layer.update()


def render_image(scene, path):
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    with Image.open(path) as image:
        if image.mode != "RGBA" or image.size != SIZE:
            raise ValueError(f"Unexpected render format {path}")
        bounds = image.getchannel("A").getbbox()
    if bounds is None or min(bounds[0], bounds[1], SIZE[0] - bounds[2], SIZE[1] - bounds[3]) < 12:
        raise ValueError(f"Insufficient clearance for {path}: {bounds}")
    return bounds


def rig_overlay(source, target, scene, camera, rig):
    """Project the actual posed Blender armature onto its frontal render."""
    image = Image.open(source).convert("RGBA")
    overlay = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(overlay)

    def project(point):
        result = world_to_camera_view(scene, camera, rig.matrix_world @ point)
        return result.x * SIZE[0], (1 - result.y) * SIZE[1]

    segments = []
    for bone in rig.pose.bones:
        tail, head = (project(point) for point in (bone.tail, bone.head))
        length = math.dist(head, tail)
        if length < 0.5:
            continue
        major = length >= 16
        color = (143, 247, 231, 210) if major else (143, 247, 231, 105)
        draw.line((head, tail), fill=color, width=2 if major else 1)
        if major:
            x, y = head
            draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=color)
        segments.append(bone.name)
    image.alpha_composite(overlay)
    image.save(target)
    return len(segments)


def add_wire_cage(body):
    """Show the un-subdivided quad cage using the base mesh's real edges."""
    body.modifiers["Surface polish"].show_render = False
    material = bpy.data.materials.new("Technical wire lines")
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (.010, .018, .026, 1)
    shader.inputs["Roughness"].default_value = .85
    body.data.materials.append(material)
    wire = body.modifiers.new(name="Technical mesh cage", type="WIREFRAME")
    wire.thickness = .00115
    wire.offset = 1
    wire.use_replace = False
    wire.material_offset = len(body.data.materials) - 1


def font(size):
    return ImageFont.truetype(str(FONT), size) if FONT.is_file() else ImageFont.load_default(size=size)


def assemble_board(output):
    tile_w, tile_h = SIZE
    width, height = tile_w * 5 + 64, (tile_h + 78) * 2 + 140
    board = Image.new("RGBA", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(board)
    draw.text((32, 24), "MIA   /   POLYGONAL ANATOMY REFERENCE", font=font(30), fill="#f3ecfa")
    draw.text((32, 72), "Fictional adult character  /  Neutral standing  /  Fixed orthographic views",
              font=font(21), fill="#b9a9c8")

    def panel(file, label, x, y):
        draw.rounded_rectangle((x + 3, y, x + tile_w - 4, y + tile_h + 52),
                               radius=16, fill="#292436", outline="#40364d")
        with Image.open(output / file) as image:
            board.alpha_composite(image.convert("RGBA"), (x, y))
        draw.text((x + tile_w // 2, y + tile_h + 25), label, font=font(21), anchor="mm", fill="#efebf4")

    for index, (name, _) in enumerate(ANGLES):
        panel(name + ".png", name.replace("-", " ").title(), 32 + index * tile_w, 120)
    panels = (("wire-front.png", "Front mesh cage"), ("rig-front.png", "Posed 163-bone armature"),
              ("wire-rear.png", "Rear mesh cage"))
    for index, (file, label) in enumerate(panels, 1):
        panel(file, label, 32 + index * tile_w, 120 + tile_h + 78)
    draw.text((width // 2, height - 22), "13,380 surface vertices  /  Base-mesh head shown  /  Character likeness and hair pending",
              anchor="mm", font=font(18), fill="#b9a9c8")
    board.convert("RGB").save(output / "polygonal-reference-board.png")


def render_turntable(scene, camera, center, output):
    """Keep the neutral pose and light fixed while the camera circles the actual mesh."""
    angles = list(range(0, -360, -10))
    scene.cycles.samples = min(scene.cycles.samples, 8)
    frames = []
    with TemporaryDirectory() as stage:
        for index, angle in enumerate(angles):
            camera_angle(camera, center, angle)
            path = Path(stage) / f"{index:02d}.png"
            render_image(scene, path)
            frame = Image.new("RGBA", SIZE, BACKGROUND)
            with Image.open(path) as figure:
                frame.alpha_composite(figure)
            frames.append(frame.convert("RGB"))
    frames[0].save(output / "shading-turntable.png", save_all=True, append_images=frames[1:],
                   duration=100, loop=0, disposal=0, blend=0)
    return {"angles_degrees": angles, "frame_duration_ms": 100, "samples": scene.cycles.samples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--turntable", action="store_true", help="Also render a 360-degree shading review")
    parser.add_argument(
        "--neutral-source", type=Path,
        default=ROOT / "assets/reference/mia-baseline/recovered/figure-study/editable-athletic-study.blend",
    )
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    body = bpy.data.objects["MIA body"]
    rig = bpy.data.objects["Character pose"]
    if len(body.data.vertices) != 13380 or len(rig.data.bones) != 163:
        raise ValueError("Expected the approved recovered MIA body and rig")
    source_file = Path(bpy.data.filepath)
    midpoint = copy_neutral_pose(body, rig, args.neutral_source)
    center = Vector((0, -.020, midpoint))
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = args.samples
    camera = scene.camera
    bounds = {}
    for name, angle in ANGLES:
        camera_angle(camera, center, angle)
        path = args.output / (name + ".png")
        bounds[path.name] = render_image(scene, path)
    camera_angle(camera, center, 0)
    projected_bones = rig_overlay(args.output / "front.png", args.output / "rig-front.png", scene, camera, rig)
    turntable = None
    if args.turntable:
        turntable = render_turntable(scene, camera, center, args.output)
        scene.cycles.samples = args.samples

    material_names = [m.name for m in body.data.materials]
    shape_keys = [[key.name, key.value] for key in body.data.shape_keys.key_blocks]
    add_wire_cage(body)
    for name, angle in (("front", 0), ("rear", 180)):
        camera_angle(camera, center, angle)
        path = args.output / ("wire-" + name + ".png")
        bounds[path.name] = render_image(scene, path)
    assemble_board(args.output)
    manifest = {
        "body_source": source_file.name,
        "body_sha256": hashlib.sha256(source_file.read_bytes()).hexdigest(),
        "neutral_pose_sha256": hashlib.sha256(args.neutral_source.read_bytes()).hexdigest(),
        "render_size": SIZE, "samples": args.samples, "fixed_angles_degrees": dict(ANGLES),
        "mesh_vertices": len(body.data.vertices), "bones": len(rig.data.bones),
        "projected_bone_segments": projected_bones, "shape_keys": shape_keys,
        "body_materials": material_names, "render_bounds_xyxy": bounds,
    }
    if turntable is not None:
        manifest["turntable"] = turntable
    (args.output / "technical-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
