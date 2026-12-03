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
CONTOUR_TONE = "MIA body contour tone"
PELVIC_X = 0.038
PELVIC_Y = (-0.093, -0.018)


def smoothstep(value, start, end):
    amount = np.clip((value - start) / (end - start), 0, 1)
    return amount * amount * (3 - 2 * amount)


def areola_profile(coords, center, side):
    dx = (coords[:, 0] - center[0]) / (.031 if side == 0 else .029)
    dz = (coords[:, 2] - center[2]) / (.026 if side == 0 else .025)
    angle = np.arctan2(dz, dx)
    radius = np.hypot(dx, dz) / (1 + .045 * np.cos(3 * angle + side)
                               + .026 * np.sin(5 * angle - side))
    surface = 1 - smoothstep(np.abs(coords[:, 1] - center[1]), .012, .044)
    return radius, surface


def breast_detail(coords, baseline, anchors):
    colors = baseline.copy()
    relief = np.zeros(len(coords))
    for side, center in enumerate(anchors):
        radius, surface = areola_profile(coords, center, side)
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


def body_contour_gain(coords, normals):
    x, _, z = coords.T
    x = np.abs(x)
    front = smoothstep(-normals[:, 1], .18, .76)
    back = smoothstep(normals[:, 1], .22, .76)

    def patch(horizontal, vertical, width, length):
        radius = np.hypot((x - horizontal) / width, (z - vertical) / length)
        return 1 - smoothstep(radius, .1, 1)

    # Broad tonal patches follow the existing sculpt in rest space.
    midline = patch(0, 1.073, .024, .107)
    abdominal_wall = patch(.047, 1.062, .046, .103)
    shoulder = patch(.178, 1.360, .044, .089)
    thigh = patch(.115, .658, .049, .137)
    outer_thigh = patch(.157, .678, .037, .121)
    upper_back = patch(.088, 1.249, .087, .107)
    back_midline = patch(0, 1.154, .026, .138)
    return (1 + front * (.028 * abdominal_wall - .039 * midline + .028 * shoulder
                         + .033 * thigh - .022 * outer_thigh)
            + back * (.027 * upper_back - .027 * back_midline))


def finish_contours(body):
    mesh = body.data
    if CONTOUR_TONE in mesh.color_attributes:
        raise ValueError("This study already has the contour finish")
    tree = body.active_material.node_tree
    labial_tint = tree.nodes.get("Principled BSDF").inputs["Base Color"].links[0].from_node
    if labial_tint.label != "Labial pigment blend":
        raise ValueError("Expected the editable MIA labial material")
    skin_input = labial_tint.inputs[1]
    skin_output = skin_input.links[0].from_socket
    vertex_count = len(mesh.vertices)
    coords = np.empty(vertex_count * 3, dtype=np.float32)
    normals = np.empty_like(coords)
    mesh.vertices.foreach_get("co", coords)
    mesh.vertices.foreach_get("normal", normals)
    coords = coords.reshape((-1, 3))
    normals = normals.reshape((-1, 3))

    pigment = mesh.color_attributes[TINT]
    colors = np.empty(vertex_count * 4, dtype=np.float32)
    pigment.data.foreach_get("color", colors)
    colors = colors.reshape((-1, 4))
    for side, center in enumerate(coords[[1779, 8451]]):
        radius, surface = areola_profile(coords, center, side)
        core = (1 - smoothstep(radius, .16, .39)) * surface
        colors[:, :3] -= core[:, None] * np.array((.0138, .0072, .0036))
    pigment.data.foreach_set("color", colors.ravel())

    gain = body_contour_gain(coords, normals).astype(np.float32)
    tone = mesh.color_attributes.new(name=CONTOUR_TONE, type="FLOAT_COLOR", domain="POINT")
    values = np.ones((vertex_count, 4), dtype=np.float32)
    values[:, :3] = gain[:, None]
    tone.data.foreach_set("color", values.ravel())
    contour = tree.nodes.new("ShaderNodeVertexColor")
    contour.layer_name = CONTOUR_TONE
    contour.label = "Body contour tone"
    contour.location = (-470, 580)
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.label = "Body contour definition"
    mix.inputs[0].default_value = 1
    mix.location = (-235, 320)
    tree.links.new(skin_output, mix.inputs[1])
    tree.links.new(contour.outputs["Color"], mix.inputs[2])
    tree.links.new(mix.outputs["Color"], skin_input)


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
    body = bpy.data.objects["MIA body"]
    if body.data.shape_keys is None or SHAPE not in body.data.shape_keys.key_blocks:
        refine(body)
    finish_contours(body)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))


if __name__ == "__main__":
    main()
