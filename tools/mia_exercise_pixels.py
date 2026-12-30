"""Raster operations for posing the existing illustrated MIA pixels."""

from math import ceil, cos, floor, radians, sin

from PIL import Image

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


def shade(layer, factor):
    red, green, blue, alpha = layer.split()
    channels = [channel.point(lambda value: round(value * factor)) for channel in (red, green, blue)]
    return Image.merge("RGBA", (*channels, alpha))


def turn(origin, length, degrees):
    theta = radians(degrees)
    return origin[0] + length * cos(theta), origin[1] + length * sin(theta)
