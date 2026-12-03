"""Refine the closed pelvic surface on the original fictional MIA review rig."""

import argparse
from pathlib import Path
import sys

import bpy
import numpy as np


KEY = "MIA pelvic review contours"
PROJECTION = "MIA pelvic review projection"
TEXTURE = "MIA pelvic review relief"
X_EDGE = .036
Y_RANGE = (-.096, .059)


def smoothstep(value, start, stop):
    unit = np.clip((value - start) / (stop - start), 0, 1)
    return unit * unit * (3 - 2 * unit)


def anatomical_fields(x, y):
    """Return separate, smoothly tapered profiles on either side of the perineum."""
    anterior_taper = smoothstep(y, -.087, -.071) * (1 - smoothstep(y, -.038, -.019))
    side = np.where(x < 0, 1., -1.)
    center = .0096 + .0026 * np.sin(np.pi * smoothstep(y, -.084, -.020)) + .0007 * side
    outer_center = center + .007
    inner = np.exp(-((np.abs(x) - center) / .0037)**2) * anterior_taper
    outer = np.exp(-((np.abs(x) - outer_center) / .0053)**2) * anterior_taper
    anterior_groove = np.exp(-(x / .0048)**2) * anterior_taper

    # The posterior landmark follows the local closed surface, with a soft
    # recessed center and gently uneven radial folds around its perimeter.
    u = x / .008
    v = (y - .027) / .010
    angle = np.arctan2(v, u)
    radius = np.hypot(u, v) / (1 + .08 * np.cos(4 * angle + .5))
    posterior_taper = (1 - smoothstep(radius, .87, 1.48)) * smoothstep(y, .007, .016)
    recess = (1 - smoothstep(radius, .12, .58)) * posterior_taper
    rim = np.exp(-((radius - .67) / .25)**2) * posterior_taper
    return inner, outer, anterior_groove, recess, rim


def packed_relief():
    size = 384
    yy, xx = np.mgrid[0:size, 0:size] / (size - 1)
    inner, outer, groove, recess, rim = anatomical_fields(
        (xx * 2 - 1) * X_EDGE, Y_RANGE[0] + yy * (Y_RANGE[1] - Y_RANGE[0]))
    height = .58 * inner + .27 * outer + .71 * rim
    tint = .33 * inner + .13 * outer + .32 * groove + .71 * recess + .19 * rim
    pixels = np.stack((height, tint, np.zeros_like(height), np.ones_like(height)), axis=-1)
    image = bpy.data.images.new(TEXTURE, width=size, height=size, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(pixels.astype(np.float32).ravel())
    image.pack()
    return image


def connect_material(tree, image):
    nodes, links = tree.nodes, tree.links
    shader = nodes.get("Principled BSDF")
    previous_normal = shader.inputs["Normal"].links[0].from_socket
    fitting = next((n for n in nodes if n.label == "Charcoal training layer"), None)
    skin_input = fitting.inputs[1] if fitting is not None else shader.inputs["Base Color"]
    previous_color = skin_input.links[0].from_socket

    coordinates = nodes.new("ShaderNodeAttribute")
    coordinates.attribute_name = PROJECTION
    coordinates.label = "Pelvic review rest coordinates"
    coordinates.location = (-1000, -680)
    components = nodes.new("ShaderNodeSeparateXYZ")
    components.location = (-760, -925)
    links.new(coordinates.outputs["Vector"], components.inputs[0])
    texture = nodes.new("ShaderNodeTexImage")
    texture.image, texture.extension = image, "CLIP"
    texture.location = (-760, -660)
    links.new(coordinates.outputs["Vector"], texture.inputs["Vector"])
    channels = nodes.new("ShaderNodeSeparateColor")
    channels.location = (-500, -665)
    links.new(texture.outputs["Color"], channels.inputs[0])

    # Existing pose review materials keep the local surface detail on bare skin.
    visibility = components.outputs["Z"]
    if fitting is not None:
        exposed = nodes.new("ShaderNodeMath")
        exposed.operation = "SUBTRACT"
        exposed.inputs[0].default_value = 1
        exposed.location = (-755, -1100)
        links.new(fitting.inputs[0].links[0].from_socket, exposed.inputs[1])
        mask = nodes.new("ShaderNodeMath")
        mask.operation = "MULTIPLY"
        mask.location = (-510, -935)
        links.new(components.outputs["Z"], mask.inputs[0])
        links.new(exposed.outputs[0], mask.inputs[1])
        visibility = mask.outputs[0]

    masks = {}
    for channel, y_position in (("Red", -685), ("Green", -855)):
        multiply = nodes.new("ShaderNodeMath")
        multiply.operation = "MULTIPLY"
        multiply.location = (-265, y_position)
        links.new(channels.outputs[channel], multiply.inputs[0])
        links.new(visibility, multiply.inputs[1])
        masks[channel] = multiply.outputs[0]

    bump = nodes.new("ShaderNodeBump")
    bump.label = "Pelvic review surface detail"
    bump.inputs["Strength"].default_value = .39
    bump.inputs["Distance"].default_value = .0017
    bump.location = (-25, -680)
    links.new(previous_normal, bump.inputs["Normal"])
    links.new(masks["Red"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])

    tint = nodes.new("ShaderNodeMixRGB")
    tint.label = "Pelvic review local shading"
    tint.blend_type = "MULTIPLY"
    tint.inputs[2].default_value = (.77, .66, .67, 1)
    tint.location = (-25, -890)
    links.new(masks["Green"], tint.inputs[0])
    links.new(previous_color, tint.inputs[1])
    links.new(tint.outputs["Color"], skin_input)


def refine_pelvic_review(body):
    mesh = body.data
    if (len(mesh.vertices) != 13380 or mesh.shape_keys is None
            or "MIA surface contours" not in mesh.shape_keys.key_blocks
            or "MIA labial projection" not in mesh.attributes):
        raise ValueError("Open the original refined MIA study")
    if KEY in mesh.shape_keys.key_blocks or PROJECTION in mesh.attributes:
        raise ValueError("This scene already contains the pelvic review refinement")

    def vectors(field):
        data = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get(field, data)
        return data.reshape((-1, 3))

    coords, normals = vectors("co"), vectors("normal")
    x, y, z = coords.T
    if not np.allclose(coords[[4372, 4267]],
                       [[0, -.05591, .78606], [0, .02411, .80969]], atol=.0001):
        raise ValueError("Expected the original MIA pelvic landmarks")

    # The mesh surface turns upward toward the posterior gluteal cleft.
    center_z = np.interp(y, [-.096, -.067, -.056, -.024, .003, .020, .028, .042, .059],
                         [.816, .789, .786, .790, .788, .795, .814, .829, .858])
    depth = (1 - smoothstep(np.abs(z - center_z), .011, .029))
    lower_face = smoothstep(-normals[:, 2], .10, .67)
    weight = depth * lower_face
    inner, outer, groove, recess, rim = anatomical_fields(x, y)
    anterior = (.00125 * inner + .00075 * outer - .00058 * groove) * weight
    posterior = (.00078 * rim - .00112 * recess) * weight
    displacement = anterior + posterior
    if np.any((np.abs(anterior) > 1e-6) & (np.abs(posterior) > 1e-6)):
        raise ValueError("Anterior and posterior refinement regions overlap")

    key = body.shape_key_add(name=KEY, from_mix=False)
    shaped = coords + normals * displacement[:, None]
    key.data.foreach_set("co", shaped.astype(np.float32).ravel())
    key.value = 1

    projection = mesh.attributes.new(name=PROJECTION, type="FLOAT_VECTOR", domain="POINT")
    planar = np.column_stack(((x + X_EDGE) / (2 * X_EDGE),
                              (y - Y_RANGE[0]) / (Y_RANGE[1] - Y_RANGE[0]), weight))
    projection.data.foreach_set("vector", planar.astype(np.float32).ravel())
    connect_material(body.active_material.node_tree, packed_relief())
    return {
        "anterior_vertices": int(np.count_nonzero(np.abs(anterior) > 1e-6)),
        "posterior_vertices": int(np.count_nonzero(np.abs(posterior) > 1e-6)),
        "maximum_pelvic_refinement_mm": round(float(np.max(np.abs(displacement))) * 1000, 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    result = refine_pelvic_review(bpy.data.objects["MIA body"])
    print(result)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))


if __name__ == "__main__":
    main()
