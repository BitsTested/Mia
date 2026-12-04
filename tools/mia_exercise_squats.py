"""Register the illustrated squat key poses against a fixed floor."""

from PIL import Image

from tools.mia_exercise_pixels import SIZE


# Horizontal guides through the head, bar, torso, knees and shoes in cells
# 57 (upright) and 54 (deep). The shoe and floor guides stay registered.
UP_Y = (0, 31, 52, 66, 91, 103, 116, 132, 147, 155, 171, 176)
DOWN_Y = (0, 64, 81, 100, 119, 124, 132, 143, 150, 156, 171, 176)
UP_X = (
    (0, 35, 55, 73, 90, 112), (0, 35, 55, 73, 90, 112),
    (0, 24, 50, 72, 89, 112), (0, 24, 49, 70, 89, 112),
    (0, 35, 52, 67, 83, 112), (0, 36, 53, 65, 78, 112),
    (0, 36, 54, 65, 78, 112), (0, 37, 52, 67, 75, 112),
    (0, 36, 50, 66, 76, 112), (0, 35, 52, 65, 79, 112),
    (0, 35, 51, 63, 85, 112), (0, 35, 51, 63, 85, 112),
)
DOWN_X = (
    (0, 35, 55, 73, 90, 112), (0, 34, 55, 72, 89, 112),
    (0, 26, 51, 72, 89, 112), (0, 25, 49, 73, 89, 112),
    (0, 35, 48, 71, 83, 112), (0, 33, 50, 68, 85, 112),
    (0, 29, 49, 68, 85, 112), (0, 28, 48, 65, 81, 112),
    (0, 28, 46, 63, 76, 112), (0, 29, 47, 65, 79, 112),
    (0, 27, 47, 63, 85, 112), (0, 27, 47, 63, 85, 112),
)
SOLE_TOP = 153
DEPTHS = (0, .18, .45, .76, 1, .84, .60, .26)


def interpolate(start, end, amount):
    return start + (end - start) * amount


def squat_pose(upright, deep, depth):
    destination_y = [round(interpolate(a, b, depth)) for a, b in zip(UP_Y, DOWN_Y)]
    destination_x = [tuple(interpolate(a, b, depth) for a, b in zip(top, bottom))
                     for top, bottom in zip(UP_X, DOWN_X)]
    destination_x[-3:] = UP_X[-3:]
    frame = Image.new("RGBA", SIZE)
    # The face, barbell and hands move down as one registered piece. Keep
    # their painted shape when the lower body switches to the bent-knee art.
    upper_end = UP_Y[4]
    drop = destination_y[1] - UP_Y[1]
    destination_y[2:5] = [y + drop for y in UP_Y[2:5]]
    destination_x[:5] = UP_X[:5]
    frame.paste(upright.crop((0, 0, SIZE[0], upper_end)), (0, drop))
    donor, source_y, source_x = (upright, UP_Y, UP_X) if depth <= .52 else (deep, DOWN_Y, DOWN_X)
    for band, (start, end) in enumerate(zip(destination_y, destination_y[1:])):
        for y in range(max(start, upper_end + drop), min(end, SOLE_TOP)):
            amount = (y - start) / (end - start)
            row = round(interpolate(source_y[band], source_y[band + 1], amount))
            old = [round(interpolate(a, b, amount)) for a, b in zip(source_x[band], source_x[band + 1])]
            new = [round(interpolate(a, b, amount))
                   for a, b in zip(destination_x[band], destination_x[band + 1])]
            for a, b, left, right in zip(old, old[1:], new, new[1:]):
                strip = donor.crop((a, row, b, row + 1)).resize((right - left, 1), Image.Resampling.NEAREST)
                frame.paste(strip, (left, y))
    # The soles use the same painted pixels throughout the loaded squat.
    frame.paste(upright.crop((0, SOLE_TOP, SIZE[0], SIZE[1])), (0, SOLE_TOP))
    return frame


def squat_clip(cells):
    return [squat_pose(cells[57], cells[54], depth) for depth in DEPTHS]
