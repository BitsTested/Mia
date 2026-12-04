"""Raster operations for posing the existing illustrated MIA pixels."""

from math import ceil, cos, floor, hypot, radians, sin

from PIL import Image, ImageChops

from mia_character import HEIGHT, WIDTH


SIZE = WIDTH, HEIGHT
TRANSPARENT = (0, 0, 0, 0)


def polygon_mask(outline):
    """Rasterize the crop, including pixels on its contour."""
    points = [(int(x), int(y)) for x, y in outline]
    edges = tuple(zip(points, points[1:] + points[:1]))
    pixels = bytearray(WIDTH * HEIGHT)
    for y in range(max(0, min(p[1] for p in points)), min(HEIGHT, max(p[1] for p in points) + 1)):
        intersections = []
        segments = []
        for (ax, ay), (bx, by) in edges:
            if ay == by == y:
                segments.append((min(ax, bx), max(ax, bx)))
            elif min(ay, by) <= y <= max(ay, by) and ay != by:
                x = ax + (y - ay) * (bx - ax) / (by - ay)
                if y < max(ay, by):
                    intersections.append(x)
                if x.is_integer():
                    segments.append((int(x), int(x)))
        intersections.sort()
        segments.extend((ceil(a), floor(b)) for a, b in zip(intersections[::2], intersections[1::2]))
        for start, end in segments:
            left, right = max(0, start), min(WIDTH - 1, end)
            if left <= right:
                pixels[y * WIDTH + left:y * WIDTH + right + 1] = bytes((255,)) * (right - left + 1)
    return Image.frombytes("L", SIZE, pixels)


def polygon_layer(image, outline):
    result = Image.new("RGBA", SIZE)
    result.paste(image, (0, 0), polygon_mask(outline))
    return result


def clear_polygon(image, outline):
    image.paste(TRANSPARENT, (0, 0, WIDTH, HEIGHT), polygon_mask(outline))


def place(image, layer, anchor, point):
    image.alpha_composite(layer, (round(point[0] - anchor[0]), round(point[1] - anchor[1])))


def shade(layer, factor):
    red, green, blue, alpha = layer.split()
    channels = [channel.point(lambda value: round(value * factor)) for channel in (red, green, blue)]
    return Image.merge("RGBA", (*channels, alpha))


def turn(origin, length, degrees):
    theta = radians(degrees)
    return origin[0] + length * cos(theta), origin[1] + length * sin(theta)


def sample_pixels(image, inverse, box=(0, 0, WIDTH, HEIGHT)):
    """Sample pixel centers with fixed rounding across Pillow versions."""
    a, b, c, d, e, f = (round(value, 10) for value in inverse)
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    source = image.tobytes()
    result = bytearray(width * height * 4)
    for y in range(top, bottom):
        row_x = b * (y + .5) + c + 1e-8
        row_y = e * (y + .5) + f + 1e-8
        for x in range(left, right):
            sx = floor(a * (x + .5) + row_x)
            sy = floor(d * (x + .5) + row_y)
            if 0 <= sx < WIDTH and 0 <= sy < HEIGHT:
                start = (sy * WIDTH + sx) * 4
                end = ((y - top) * width + x - left) * 4
                result[end:end + 4] = source[start:start + 4]
    return Image.frombytes("RGBA", (width, height), result)


def pose_segment(image, source_start, source_end, start, end, width=1.0):
    """Sample the painted limb along the new joint axis with nearest pixels."""
    px, py = source_start
    qx, qy = source_end
    ax, ay = start
    bx, by = end
    original_length = hypot(qx - px, qy - py)
    length = hypot(bx - ax, by - ay)
    sx, sy = (qx - px) / original_length, (qy - py) / original_length
    dx, dy = (bx - ax) / length, (by - ay) / length
    scale = original_length / length
    a = sx * dx * scale + sy * dy / width
    b = sx * dy * scale - sy * dx / width
    d = sy * dx * scale - sx * dy / width
    e = sy * dy * scale + sx * dx / width
    inverse = (a, b, px - a * ax - b * ay, d, e, py - d * ax - e * ay)
    return sample_pixels(image, inverse)


def paint_triangle(image, layer, source, target):
    """Warp an illustrated texture across one part of an articulated limb."""
    (x, y), (x2, y2), (x3, y3) = target
    (u, v), (u2, v2), (u3, v3) = source
    dx, dy = x2 - x, y2 - y
    ex, ey = x3 - x, y3 - y
    determinant = dx * ey - dy * ex
    if abs(determinant) < 0.2:
        return
    du, dv = u2 - u, v2 - v
    eu, ev = u3 - u, v3 - v
    a = (du * ey - eu * dy) / determinant
    b = (eu * dx - du * ex) / determinant
    d = (dv * ey - ev * dy) / determinant
    e = (ev * dx - dv * ex) / determinant
    inverse = (a, b, u - a * x - b * y, d, e, v - d * x - e * y)
    mask = polygon_mask(target)
    box = mask.getbbox()
    if box is not None:
        warped = sample_pixels(layer, inverse, box)
        warped.putalpha(ImageChops.multiply(warped.getchannel("A"), mask.crop(box)))
        image.alpha_composite(warped, box[:2])
