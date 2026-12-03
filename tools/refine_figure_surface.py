"""Add editable surface detail to the fictional MIA Blender study."""
import argparse
import math
from pathlib import Path
import sys

import bpy
import numpy as np


SHAPE = "MIA surface contours"
TINT = "MIA areola pigment"
PROJECTION = "MIA labial projection"
TEXTURE = "MIA labial relief and tint"
PELVIC_X = 0.038
PELVIC_Y = (-0.093, -0.018)


def smoothstep(value, start, end):
    amount = np.clip((value - start) / (end - start), 0, 1)
    return amount * amount * (3 - 2 * amount)


def breast_detail(coords, baseline, anchors):
    colors = baseline.copy()
    relief = np.zeros(len(coords))
    for side, center in enumerate(anchors):
        dx = (coords[:, 0] - center[0]) / (.031 if side == 0 else .029)
        dz = (coords[:, 2] - center[2]) / (.026 if side == 0 else .025)
        angle = np.arctan2(dz, dx)
        radius = np.hypot(dx, dz) / (1 + .045 * np.cos(3 * angle + side)
                                   + .026 * np.sin(5 * angle - side))
        depth = np.abs(coords[:, 1] - center[1])
        surface = 1 - smoothstep(depth, .012, .044)
        edge = (1 - smoothstep(radius, .78, 1.16)) * surface
        core = (1 - smoothstep(radius, .16, .41)) * surface
        # Replace the inherited broad blush locally with a graded pigment edge.
        support = (1 - smoothstep(radius, 1.12, 1.63)) * surface
        base_tan = np.array((.445, .189, .079))
        outer_pigment = np.array((.288, .101, .060))
        core_pigment = np.array((.258, .077, .048))
        rgb = colors[:, :3]
        rgb += (base_tan - rgb) * (.88 * support[:, None])
        rgb += (outer_pigment - rgb) * (.87 * edge[:, None])
        rgb += (core_pigment - rgb) * (.6 * core[:, None])
        relief -= .0009 * core
    return colors, relief


def labial_profile(x, y):
    t = (y - PELVIC_Y[0]) / (PELVIC_Y[1] - PELVIC_Y[0])
    taper = smoothstep(t, .06, .30) * (1 - smoothstep(t, .68, .95))
    side = np.where(x < 0, 1., -1.)
    # Both folds follow the rest surface, with slightly different curvatures.
    inner_center = .0075 + .0035 * np.sin(math.pi * np.clip(t, 0, 1)) + .001 * side
    outer_center = .017 + .0022 * np.cos(math.pi * np.clip(t, 0, 1))
    ax = np.abs(x)
    inner = np.exp(-((ax - inner_center) / .0034)**2)
    outer = np.exp(-((ax - outer_center) / .0065)**2)
    edge = 1 - smoothstep(ax, .025, .034)
    height = (.48 * inner + .25 * outer) * taper * edge
    tint = (.53 * inner + .17 * outer + .24 * np.exp(-(ax / .008)**2)) * taper * edge
    return height, tint


def add_labial_shader(tree, tint_socket):
    # Project a packed microrelief texture from rest coordinates so fine detail
    # deforms with the rig even where the original surface has few vertices.
    resolution = 256
    yy, xx = np.mgrid[0:resolution, 0:resolution] / (resolution - 1)
    height, tint = labial_profile((2 * xx - 1) * PELVIC_X,
                                  PELVIC_Y[0] + yy * (PELVIC_Y[1] - PELVIC_Y[0]))
    rgba = np.stack((height, tint, np.zeros_like(height), np.ones_like(height)), axis=-1)
    image = bpy.data.images.new(TEXTURE, width=resolution, height=resolution, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(rgba.astype(np.float32).ravel())
    image.pack()

    nodes, links = tree.nodes, tree.links
    projection = nodes.new("ShaderNodeAttribute")
    projection.attribute_name = PROJECTION
    projection.label = "Rig-attached labial projection"
    projection.location = (-940, -90)
    xyz = nodes.new("ShaderNodeSeparateXYZ")
    xyz.location = (-725, -340)
    links.new(projection.outputs["Vector"], xyz.inputs[0])

    texture = nodes.new("ShaderNodeTexImage")
    texture.image, texture.extension = image, "CLIP"
    texture.label = "Editable packed relief and tint"
    texture.location = (-735, -70)
    links.new(projection.outputs["Vector"], texture.inputs["Vector"])
    channels = nodes.new("ShaderNodeSeparateColor")
    channels.location = (-465, -70)
    links.new(texture.outputs["Color"], channels.inputs[0])

    height_mask = nodes.new("ShaderNodeMath")
    height_mask.operation = "MULTIPLY"
    height_mask.location = (-255, -125)
    links.new(channels.outputs["Red"], height_mask.inputs[0])
    links.new(xyz.outputs["Z"], height_mask.inputs[1])
    bump = nodes.new("ShaderNodeBump")
    bump.label = "Labial surface relief"
    bump.inputs["Strength"].default_value = .42
    bump.inputs["Distance"].default_value = .0016
    bump.location = (-30, -125)
    links.new(height_mask.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], nodes.get("Principled BSDF").inputs["Normal"])

    tint_mask = nodes.new("ShaderNodeMath")
    tint_mask.operation = "MULTIPLY"
    tint_mask.location = (-255, 95)
    links.new(channels.outputs["Green"], tint_mask.inputs[0])
    links.new(xyz.outputs["Z"], tint_mask.inputs[1])
    tint = nodes.new("ShaderNodeMixRGB")
    tint.label = "Labial pigment blend"
    tint.location = (-30, 110)
    tint.inputs[2].default_value = (.302, .103, .061, 1)
    links.new(tint_mask.outputs[0], tint.inputs[0])
    links.new(tint_socket, tint.inputs[1])
    links.new(tint.outputs["Color"], nodes.get("Principled BSDF").inputs["Base Color"])


def refine(body):
    mesh = body.data
    if (len(mesh.vertices) != 13380 or mesh.shape_keys is None
            or "MIA illustrated athletic proportions" not in mesh.shape_keys.key_blocks):
        raise ValueError("Open the recovered editable athletic MIA study")
    if SHAPE in mesh.shape_keys.key_blocks:
        raise ValueError("This study already has a surface layer")

    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape((-1, 3))
    pigments = mesh.color_attributes["Pigment"]
    baseline = np.empty(len(mesh.vertices) * 4, dtype=np.float32)
    pigments.data.foreach_get("color", baseline)
    baseline = baseline.reshape((-1, 4))
    anchors = coords[[1779, 8451]]
    if not np.allclose(anchors, [[-.11709, -.18987, 1.22702], [.11709, -.18987, 1.22702]], atol=.001):
        raise ValueError("Expected original MIA breast landmarks")
    colors, breast_relief = breast_detail(coords, baseline, anchors)
    pigment = mesh.color_attributes.new(name=TINT, type="FLOAT_COLOR", domain="POINT")
    pigment.data.foreach_set("color", colors.ravel())

    x, y, z = coords.T
    pelvic_surface = smoothstep(z, .762, .782) * (1 - smoothstep(z, .801, .829))
    height, _ = labial_profile(x, y)
    shape_coords = coords.copy()
    shape_coords[:, 1] += breast_relief
    shape_coords[:, 2] -= .0025 * height * pelvic_surface
    shape = body.shape_key_add(name=SHAPE, from_mix=False)
    shape.data.foreach_set("co", shape_coords.ravel())
    shape.value = 1.0

    projection = mesh.attributes.new(name=PROJECTION, type="FLOAT_VECTOR", domain="POINT")
    uv_rest = np.column_stack(((x + PELVIC_X) / (2 * PELVIC_X),
                               (y - PELVIC_Y[0]) / (PELVIC_Y[1] - PELVIC_Y[0]), pelvic_surface))
    projection.data.foreach_set("vector", uv_rest.astype(np.float32).ravel())

    tree = body.active_material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    shader.location = (215, 322)
    tree.nodes.get("Material Output").location = (525, 322)
    base_input = shader.inputs["Base Color"]
    inherited = base_input.links[0].from_socket
    inherited.node.location = (-950, 310)
    new_color = tree.nodes.new("ShaderNodeVertexColor")
    new_color.layer_name = TINT
    new_color.label = "Graded areola pigment"
    new_color.location = (-750, 310)
    controls = tree.nodes.new("ShaderNodeMixRGB")
    controls.label = "Areola tint amount"
    controls.location = (-460, 310)
    controls.inputs[0].default_value = 1
    tree.links.new(inherited, controls.inputs[1])
    tree.links.new(new_color.outputs["Color"], controls.inputs[2])
    add_labial_shader(tree, controls.outputs["Color"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    refine(bpy.data.objects["MIA body"])
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))


if __name__ == "__main__":
    main()
