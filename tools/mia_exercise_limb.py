"""Retarget painted skin and clothing along a jointed contour at sprite size."""

from bisect import bisect_right
from math import hypot, sqrt

from PIL import Image

from tools.mia_exercise_pixels import SIZE


# Anatomical contour widths through the deltoid, elbow, forearm and wrist.
ARM_PROFILE = (
    (0, 5.8, 5.5), (.14, 5.65, 5.7), (.28, 4.8, 5.2), (.42, 3.75, 4.0),
    (.50, 3.25, 3.6), (.59, 3.65, 4.2), (.70, 3.85, 4.25), (.85, 2.95, 3.15),
    (1, 2.45, 2.55),
)
# Muscle shading traced from the painted arm-down pose in approved slot 76.
ARM_PAINT = (
    (
        ((42, 74), (49, 76)), ((38, 78), (47, 81)), ((38, 83), (46, 86)),
        ((37, 88), (44, 90)), ((36, 93), (42, 93)), ((35, 96), (43, 97)),
        ((36, 100), (41, 101)), ((37, 104), (40, 105)), ((37, 107), (40, 109)),
    ),
    (
        ((70, 72), (74, 74)), ((72, 76), (76, 80)), ((75, 81), (77, 84)),
        ((75, 86), (77, 90)), ((74, 92), (79, 93)), ((75, 96), (80, 99)),
        ((76, 101), (81, 104)), ((77, 105), (82, 108)), ((78, 109), (83, 111)),
    ),
)


def mix(a, b, amount):
    return tuple(x + (y - x) * amount for x, y in zip(a, b))


def paint_samples(source, bands):
    """Read straightened cross-sections from the painted limb in the source pose."""
    strips = []
    for top, bottom in bands:
        strip = [source.getpixel(tuple(map(round, mix(top, bottom, i / 16)))) for i in range(17)]
        skin = [i for i, (r, g, b, a) in enumerate(strip) if a and r > 115 and r > b + 25 and g > b + 7]
        if not skin:
            raise ValueError(f"Missing painted skin at {top}, {bottom}")
        # Extend the nearest paint through the old outline or equipment. The
        # new pose uses its own outline, so those source pixels never transfer.
        strips.append(tuple(strip[min(skin, key=lambda j: abs(i - j))][:3] for i in range(17)))
    return strips


def center_line(shoulder, elbow, wrist, round_joint):
    before = mix(elbow, shoulder, round_joint)
    after = mix(elbow, wrist, round_joint)
    low = .5 * (1 - round_joint)
    high = .5 * (1 + round_joint)
    # A short quadratic rounds the outside of a bent joint. The long sections
    # still run along the two bones and preserve their longitudinal registration.
    trace = [(shoulder, 0.0)]
    for i in range(7):
        u = i / 6
        trace.append((mix(mix(before, elbow, u), mix(elbow, after, u), u), low + (high - low) * u))
    return [*trace, (wrist, 1.0)]


def limb_layer(joints, paint, widths, *, scale=1.0, exposure=1.0, hem=None, round_joint=.20):
    """Pose a continuous painted limb, including the cuff and the joint's shadow."""
    trace = center_line(*joints, round_joint)
    (x0, y0), (x1, y1), (x2, y2) = joints
    ax, ay = x1 - x0, y1 - y0
    bx, by = x2 - x1, y2 - y1
    bend = (ax * by - ay * bx) / (hypot(ax, ay) * hypot(bx, by))
    segments = []
    for ((x, y), start), ((x2, y2), end) in zip(trace, trace[1:]):
        dx, dy = x2 - x, y2 - y
        length = hypot(dx, dy)
        segments.append((x, y, dx / length, dy / length, length, start, end - start))
    stations = [entry[0] for entry in widths]
    margin = 2 + max(max(a, b) * scale for _, a, b in widths)
    left = max(0, int(min(x for (x, _), _ in trace) - margin))
    right = min(SIZE[0], int(max(x for (x, _), _ in trace) + margin + 1))
    top = max(0, int(min(y for (_, y), _ in trace) - margin))
    bottom = min(SIZE[1], int(max(y for (_, y), _ in trace) + margin + 1))
    layer = Image.new("RGBA", SIZE)

    for y in range(top, bottom):
        for x in range(left, right):
            best = margin * margin
            sample = None
            for px, py, dx, dy, length, start, span in segments:
                vx, vy = x + .5 - px, y + .5 - py
                along = vx * dx + vy * dy
                across = vx * dy - vy * dx
                on_bone = max(0, min(length, along))
                distance = across ** 2 + (along - on_bone) ** 2
                if distance < best:
                    best = distance
                    light = .82 * dx - .56 * dy
                    sample = start + span * on_bone / length, across, light
            if sample is None:
                continue
            t, cross, light = sample
            i = min(len(widths) - 2, bisect_right(stations, t) - 1)
            a, b = widths[i:i + 2]
            u = (t - a[0]) / (b[0] - a[0])
            side = 1 if cross >= 0 else 2
            radius = scale * (a[side] + (b[side] - a[side]) * (u * u * (3 - 2 * u)))
            edge = radius - sqrt(best)
            if edge >= 0:
                lateral = cross / radius
                crease = max(0, 1 - abs(t - .52) * 9) * max(0, -.55 * lateral * bend)
                color = painted_pixel(paint, t, lateral, edge, light, exposure, hem, crease)
                layer.putpixel((x, y), (*map(round, color), 255))
    return layer


def painted_pixel(paint, t, cross, edge, light, exposure, hem, crease):
    # Sample the illustration's pigment across the muscle. A shaped rim and
    # underside shadow keep the new section from reading as a flat cutout.
    band = t * (len(paint) - 1)
    index = min(len(paint) - 2, int(band))
    lit_side = cross * light
    texture_side = max(-1, min(1, lit_side * 1.65))
    lateral = round((1 - texture_side) * 8)
    original = mix(paint[index][lateral], paint[index + 1][lateral], band - index)
    highlight = max(0, 1 - abs(cross - .43 * light) * 2.1)
    shadow = max(0, .13 - lit_side)
    cloth = hem is not None and t < hem + cross * .016
    if cloth:
        color = mix((43, 30, 48), (128, 94, 127), highlight * .74)
        if t > hem + cross * .016 - .035:
            color = mix(color, (155, 117, 145), .38)
        rim = (37, 24, 38)
    else:
        color = mix(original, (255, 209, 148), .29 * highlight)
        color = mix(color, (146, 72, 52), min(.66, .45 * shadow + crease))
        rim = (111, 60, 50) if lit_side > 0 else (80, 40, 41)
    color = mix(rim, color, max(0, min(1, (edge - .10) / .85)))
    return mix((41, 19, 23), color, exposure)
