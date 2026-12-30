"""Author the opt-in walking artwork from the Director-approved pixel atlas.

The offline authoring tools preserve the rear exposures and reconstruct the
other cycles. The application uses the rendered PNG without these libraries.
"""

from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import mia_animation_084 as approved
from mia_character import HEIGHT, WIDTH
from targeted_walk import tile_position, read_cell

PRIOR_INDEX_SHA256 = "0ddb7cddb2ecb8c27ff5bbb15bc52558d838ee58032b745744f12c1895adde62"
FRAME_COUNT = 20
# Align each new side pose to the face center of the existing optical
# registration. This preserves the actor's anchor when changing direction.
SIDE_REGISTRATION_X = {"left": -3, "right": 6}
SIZE = (WIDTH, HEIGHT)
Y, X = np.indices((HEIGHT, WIDTH))
GRID = np.stack((X, Y), axis=-1)


def check_digest(raw, expected):
    if sha256(raw).hexdigest() != expected:
        raise ValueError("The source artwork differs from its reviewed version")


@lru_cache(maxsize=1)
def original_cells():
    check_digest(approved.ASSET.read_bytes(), approved.ATLAS_SHA256)
    with Image.open(approved.ASSET) as image:
        return {name: [read_cell(image, index) for index in approved.SLOTS[name]]
                for name in ("down", "left", "right")}


# Left and right source cells use separate painted artwork. The polygons
# below isolate the visible sections used to recover their original texture.
DATA = {'left': {'anchor': (55, 109),
          'far': (7, (63, 114), (67, 133), (80, 153),
                  [(56, 111), (66, 112), (71, 117), (75, 124), (73, 129), (75, 133), (86, 148),
                   (94, 150), (96, 169), (68, 173), (68, 161), (74, 154), (72, 147), (62, 135),
                   (56, 128), (59, 117)]),
          'near': (7, (53, 113), (46, 134), (39, 154),
                   [(43, 109), (55, 110), (61, 115), (61, 120), (57, 128), (53, 134), (52, 145),
                    (45, 154), (42, 172), (16, 172), (15, 148), (33, 148), (38, 138), (39, 128),
                    (42, 116)])},
 'right': {'anchor': (52, 108),
           'far': (7, (60, 114), (64, 134), (73, 155),
                   [(57, 111), (64, 112), (69, 116), (70, 131), (71, 139), (80, 149), (95, 150),
                    (97, 161), (78, 171), (67, 170), (65, 158), (61, 148), (56, 137), (54, 130),
                    (56, 125), (55, 119)]),
           'near': (7, (51, 113), (40, 133), (29, 153),
                    [(39, 109), (52, 109), (58, 116), (58, 123), (54, 129), (50, 132), (44, 139),
                     (36, 149), (35, 156), (43, 164), (43, 173), (13, 173), (15, 151), (24, 147),
                     (24, 139), (29, 129), (36, 126), (39, 114)])}}

def masked(original, polygon):
    mask = Image.new('L', original.size)
    ImageDraw.Draw(mask).polygon(polygon, fill=255)
    a = np.array(original)
    a[..., 3] = np.minimum(a[..., 3], np.asarray(mask))
    return Image.fromarray(a)

def unit(v):
    return v / np.linalg.norm(v)

def normal(v):
    return np.array([-v[1], v[0]])

def multiply_alpha(image):
    a = np.array(image, dtype=np.float32)
    a[:, :, :3] *= a[:, :, 3:] / 255
    return a

def as_image(a):
    out = a.copy()
    alpha = a[..., 3:]
    out[..., :3] = np.divide(a[..., :3] * 255, alpha, out=np.zeros_like(a[..., :3]), where=alpha > 0)
    return Image.fromarray(out.round().clip(0, 255).astype('uint8'))

def warp(mesh, tex, old_edge, new_edge):
    """Map painted color inside each anatomical section of the target limb."""
    for i in range(len(old_edge) - 1):
        src_quad = np.vstack([old_edge[i], old_edge[i + 1]])
        dst_quad = np.vstack([new_edge[i], new_edge[i + 1]])
        for pick in ([0, 1, 2], [1, 3, 2]):
            a = dst_quad[pick]
            b = src_quad[pick]
            low = np.floor(a.min(axis=0)).astype(int).clip([0, 0], [WIDTH - 1, HEIGHT - 1])
            high = np.ceil(a.max(axis=0)).astype(int).clip([0, 0], [WIDTH - 1, HEIGHT - 1])
            xy = GRID[low[1]:high[1] + 1, low[0]:high[0] + 1]
            tx = np.linalg.inv((a[1:] - a[0]).T)
            weights = (xy - a[0]) @ tx.T
            inside = (weights >= -1e-06).all(axis=-1) & (weights.sum(axis=-1) <= 1.000001)
            output = xy[inside]
            source = weights[inside] @ (b[1:] - b[0]) + b[0]
            rgba = np.stack([map_coordinates(tex[:, :, c], source.T[::-1], order=1, mode='constant') for c in range(4)], axis=-1)
            existing = mesh[output[:, 1], output[:, 0]]
            mesh[output[:, 1], output[:, 0]] = np.where((rgba[:, 3] >= existing[:, 3])[:, None], rgba, existing)

def ring(center, axis, width):
    return np.array([center - width * normal(axis), center + width * normal(axis)])

def bend(hip, knee, ankle):
    a = unit(knee - hip)
    b = unit(ankle - knee)
    offsets = [-8, 0, 0.36, 0.72, 1, 1.36, 1.68, 2, 2.15]
    centers = [hip + off * a if off < 0 else hip + (knee - hip) * off if off <= 1 else knee + (ankle - knee) * (off - 1) for off in offsets]
    axes = [a, a, a, unit(a * 0.8 + b * 0.2), unit(a + b), unit(a * 0.13 + b * 0.87), b, b, b]
    widths = (7.2, 9.2, 8.9, 6.6, 4.8, 6.4, 5.5, 3.6, 3.1)
    return np.array([ring(center, axis, width) for center, axis, width in zip(centers, axes, widths)])

def paint_leg(texture, h, k, a, hip, knee, target):
    tex = np.array(texture, dtype=float)
    al = tex[:, :, 3]
    good = al > 180
    indices = distance_transform_edt(~good, return_distances=False, return_indices=True)
    tex = tex[tuple(indices)]
    tex[..., 3] = 255
    mesh = np.zeros((HEIGHT, WIDTH, 4))
    out = bend(hip, knee, target)
    old = bend(h, k, a)
    warp(mesh, tex, old, out)
    alpha = gaussian_filter(mesh[..., 3], 0.56, mode='constant')
    _, indices = distance_transform_edt(mesh[..., 3] == 0, return_indices=True)
    mesh = mesh[tuple(indices)]
    mesh[..., :3] *= alpha[..., None] / 255
    mesh[..., 3] = alpha
    return as_image(mesh)

def knee_for(hip, ankle, length_a, length_b, direction):
    v = ankle - hip
    reach = min(float(np.linalg.norm(v)), length_a + length_b - 0.05)
    u = unit(v)
    mid = (length_a ** 2 - length_b ** 2 + reach ** 2) / (2 * reach)
    return hip + mid * u - direction * normal(u) * math.sqrt(max(0, length_a ** 2 - mid ** 2))
# The first 60% is stance. The opposite leg enters contact halfway through,
# giving the side cycles overlapping support instead of an airborne reset.
T = (0, 0.1, 0.27, 0.43, 0.6, 0.68, 0.78, 0.89, 0.95, 1)

def cyclic_curve(values):
    return PchipInterpolator([t - 1 for t in T[:-1]] + list(T) + [t + 1 for t in T[1:]], list(values[:-1]) + list(values) + list(values[1:]))
STEP = cyclic_curve((16, 10, 0, -9, -17, -16, -8, 5, 12, 16))
LIFT = cyclic_curve((0, 0, 0, 0, 0, 4, 9, 7, 3, 0))
PITCH = cyclic_curve((13, 0, 0, -3, -25, -28, -19, -2, 10, 13))

def transform_sprite(image, pivot, target, angle):
    a = multiply_alpha(image)
    c, s = (math.cos(angle), math.sin(angle))
    where = (GRID - target) @ np.array([[c, -s], [s, c]]) + pivot
    xy = where.transpose(2, 0, 1)[::-1]
    rgba = np.stack([map_coordinates(a[:, :, k], xy, order=1, mode='constant') for k in range(4)], axis=-1)
    return as_image(rgba)

@lru_cache(maxsize=None)
def side_parts(d, role):
    slot, h, k, a, mask = DATA[d][role]
    donor = masked(original_cells()[d][slot], mask)
    skin = np.array(donor)
    rr, gg, bb, al = skin.astype(float).transpose(2, 0, 1)
    shoe_color = (rr - bb < 43) & (bb >= rr * 0.65) & (Y >= a[1] - 8)
    skin[shoe_color | (Y >= a[1] + 5), 3] = 0
    return (Image.fromarray(skin), [np.array(v, float) for v in (h, k, a)])

@lru_cache(maxsize=None)
def flat_shoe(d, role):
    slot, x, y, lo, hi = {'left': (8, 42, 157, 23, 55), 'right': (5, 64, 157, 55, 85)}[d]
    a = np.array(original_cells()[d][slot])
    r, g, b, alpha = a.astype(int).transpose(2, 0, 1)
    keep = (X >= lo) & (X < hi) & (Y >= y - 4) & ((r - b < 47) | (Y >= y + 3))
    a[~keep, 3] = 0
    if role == 'far':
        a[:, :, :3] = (a[:, :, :3].astype(float) * 0.92).astype(np.uint8)
    return (Image.fromarray(a), np.array([x, y], float))

def build_leg(d, role, phase, hip):
    skin, points = side_parts(d, role)
    shoe, shoe_pivot = flat_shoe(d, role)
    h, k, a = points
    sign = 1 if d == 'right' else -1
    target = hip + np.array([sign * float(STEP(phase)), 44.5])
    rendered = transform_sprite(shoe, shoe_pivot, target, -sign * math.radians(PITCH(phase)))
    y = rendered.getbbox()[3]
    target[1] += 169 - float(LIFT(phase)) - y
    rendered = transform_sprite(shoe, shoe_pivot, target, -sign * math.radians(PITCH(phase)))
    knee = knee_for(hip, target, 23.8, 23.1, sign)
    leg = paint_leg(skin, h, k, a, hip, knee, target)
    leg.alpha_composite(rendered)
    return leg
ARM = {'left': (7, (59, 79),
          [(52, 73), (59, 71), (67, 77), (68, 83), (70, 94), (73, 103), (73, 110), (76, 113),
           (76, 121), (68, 122), (64, 119), (64, 112), (63, 105), (60, 96), (56, 90), (53, 85)]),
 'right': (0, (59, 79),
           [(55, 72), (66, 75), (67, 80), (65, 85), (62, 91), (61, 101), (64, 108), (67, 111),
            (66, 118), (62, 119), (52, 115), (50, 109), (49, 103), (49, 93), (51, 84)])}
GARMENT = {'left': ((86, 89, 93, 98, 104, 109, 114, 118), (45, 47, 49, 49, 46, 45, 47, 51),
          (68, 67, 65, 66, 69, 70, 67, 60)),
 'right': ((86, 89, 93, 98, 104, 109, 114, 117), (42, 43, 42, 40, 37, 38, 40, 46),
           (63, 62, 61, 60, 64, 65, 66, 56))}
HAIR = {'left': [(70, 72), (91, 70), (91, 98), (74, 99), (72, 94), (69, 89), (69, 83)],
 'right': [(17, 72), (40, 73), (43, 81), (43, 87), (38, 94), (31, 96), (17, 94)]}

def side_body(d):
    """Paint the fabric previously hidden by the arm at its source phase."""
    base = original_cells()[d][7]
    q = np.array(base)
    reference = np.asarray(base)
    texture = np.asarray(original_cells()[d][0])
    pos, lo, hi = GARMENT[d]
    q[119:, :, 3] = 0
    for y in range(87, 119):
        start = int(round(np.interp(y, pos, lo)))
        end = int(round(np.interp(y, pos, hi)))
        q[y, :, 3] = 0
        if y > pos[-1]:
            continue
        rgba = reference[y]
        fallback = texture[min(y, 110)]

        def fabric(row):
            r, g, b, a = row.astype(int).T
            return (a >= 200) & (r - b < 35) & (b - g > 7) & (b >= 30)
        usable = np.flatnonzero(fabric(rgba) & (X[y] >= start) & (X[y] < end))
        clean = np.flatnonzero(fabric(fallback))
        if len(clean) < 4:
            clean = np.flatnonzero(fabric(reference[107]))
            fallback = reference[107]
        for x in range(start, end):
            rel = (x - start) / (end - start)
            pick = usable[np.argmin(abs(usable - x))] if len(usable) > 0 else -99
            fill = fallback[clean[min(int(rel * len(clean)), len(clean) - 1)]].copy()
            if abs(pick - x) < 3:
                fill = rgba[pick].copy()
            if x in (start, end - 1):
                fill[:3] = (fill[:3] * 0.72).astype(int)
                fill[3] = 178
            q[y, x] = fill
    shape = Image.fromarray(q)
    shape.alpha_composite(masked(base, HAIR[d]))
    return shape

def render_side(d):
    seq = []
    data = DATA[d]
    torso = side_body(d)
    slot, pivot, poly = ARM[d]
    pivot = np.array(pivot, float)
    fore = masked(original_cells()[d][slot], poly)
    a = np.array(fore)
    a[:, :, :3] = (a[:, :, :3].astype(float) * 0.8).astype(np.uint8)
    far = Image.fromarray(a)
    sign = 1 if d == 'right' else -1
    side_offset = (-9, 0) if d == 'right' else (0, 0)
    for f in range(FRAME_COUNT):
        phase = f / FRAME_COUNT
        lift = round(1.1 * math.cos(4 * math.pi * (phase + 0.03)))
        base = np.array(data['anchor'], float) + [0, lift]
        out = Image.new('RGBA', SIZE)
        swing = math.radians(21) * math.cos(2 * math.pi * (phase + 0.035)) * sign
        arm_base = pivot + np.array(side_offset) + [0, lift]
        out.alpha_composite(transform_sprite(far, pivot, arm_base + [sign * 5, 1], -swing))
        for role, delta in (('far', 0.5), ('near', 0)):
            hip = base + np.array([1 if role == 'far' else -1, 0])
            out.alpha_composite(build_leg(d, role, (phase + delta) % 1, hip))
        out.alpha_composite(torso, (0, lift))
        out.alpha_composite(transform_sprite(fore, pivot, arm_base, swing))
        seq.append(out)
    return seq

def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)

def arms(source, phase):
    palm = abs(X - 56)
    side = np.where(X < 56, 1, -1) * math.cos(2 * math.pi * phase)
    adjustable = smoothstep((palm - 12) / 7) * smoothstep((Y - 90) / 13)
    dx = np.sign(X - 56) * (-1.3 * adjustable * side)
    dy = -4.8 * adjustable * side
    weights = (GRID - np.stack((dx, dy), axis=-1)).transpose(2, 0, 1)[::-1]
    raw = multiply_alpha(source)
    out = np.stack([map_coordinates(raw[:, :, c], weights, order=1, mode='constant') for c in range(4)], axis=-1)
    return as_image(out)

def run_bounds(row, start, end):
    visible = np.flatnonzero(row[start:end, 3] > 100)
    return (start + int(visible[0]), start + int(visible[-1])) if len(visible) > 1 else None

def thighs(original, revised, y_offset):
    """Join each thigh to the original suit below its painted hem."""
    canvas = np.array(revised)
    top = np.asarray(original)
    seam = 120 + y_offset
    canvas[:seam] = top[:seam]
    for y in range(seam, seam + 14):
        progress = float(smoothstep((y - seam) / 14))
        for left, right in ((38, 56), (56, 76)):
            fixed = run_bounds(top[y], left, right)
            current = run_bounds(canvas[y], left, right)
            if fixed is None or current is None:
                continue
            a, b = np.rint(np.array(fixed) * (1 - progress) + np.array(current) * progress).astype(int)
            if b <= a:
                continue
            count = b - a + 1
            sampling = np.linspace(0, 1, count)
            colors = []
            for reference, (first, last) in ((top, fixed), (canvas, current)):
                points = np.rint(np.linspace(first, last, count)).astype(int)
                colors.append(reference[y, points].copy().astype(float))
            canvas[y, left:right, 3] = 0
            colors = (1 - progress) * colors[0] + progress * colors[1]
            canvas[y, a:b + 1] = np.rint(colors).astype('uint8')
    return Image.fromarray(canvas)

def render_front(seq):
    donor = original_cells()['down'][0]
    output = []
    for i, foot in enumerate(seq):
        phase = i / FRAME_COUNT
        dy = round(math.cos(4 * math.pi * (phase + 0.035)))
        top = Image.new('RGBA', SIZE)
        top.alpha_composite(arms(donor, phase), (0, dy))
        corrected = thighs(top, foot, dy)
        assert corrected.crop((46, 73 + dy, 70, 92 + dy)).tobytes() == donor.crop((46, 73, 70, 92)).tobytes()
        output.append(corrected)
    return output


def aligned_side(direction):
    frames = render_side(direction)
    offset = SIDE_REGISTRATION_X[direction]
    output = []
    for frame in frames:
        if offset > 0:
            assert frame.getbbox()[2] + offset <= WIDTH
        else:
            assert frame.getbbox()[0] + offset >= 0
        aligned = Image.new("RGBA", SIZE)
        aligned.paste(frame, (offset, 0))
        output.append(aligned)
    return output


def build(output):
    assets = approved.ASSET.parent
    source = assets / "gym-walk-targeted.png"
    baseline_index = source.with_suffix(".json").read_bytes()
    check_digest(baseline_index, PRIOR_INDEX_SHA256)
    index = json.loads(baseline_index)
    check_digest(source.read_bytes(), index["atlas_sha256"])

    clips = index["clips"]
    with Image.open(source) as atlas:
        # The accepted rear's slots, durations and actual RGBA bytes are retained.
        cells = [read_cell(atlas, slot) for slot in range(index["cells"])]
        down = [cells[slot] for _, slot in clips["down"]["frames"]]

    for direction, frames in (("down", render_front(down)),
                              ("left", aligned_side("left")),
                              ("right", aligned_side("right"))):
        assert len(frames) == len(clips[direction]["frames"])
        for (kind, slot), frame in zip(clips[direction]["frames"], frames):
            assert kind == "addition"
            cells[slot] = frame

    sheet = Image.new("RGBA", (8 * WIDTH, ((len(cells) + 7) // 8) * HEIGHT))
    for slot, frame in enumerate(cells):
        sheet.paste(frame, tile_position(slot))

    output.mkdir(parents=True, exist_ok=True)
    bundle = output / "gym-walk-grounded.png"
    sheet.save(bundle, optimize=True)
    index["targeted_index_sha256"] = PRIOR_INDEX_SHA256
    index["atlas_sha256"] = sha256(bundle.read_bytes()).hexdigest()
    index["rgba_sha256"] = [sha256(frame.tobytes()).hexdigest() for frame in cells]
    assert len(set(index["rgba_sha256"])) == len(cells)
    bundle.with_suffix(".json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
