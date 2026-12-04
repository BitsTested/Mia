"""Register the illustrated gym frames from the 0.8.1 Ally handoff.

Pillow is used offline. Every opaque pixel comes from the pinned illustrations,
with position, occlusion, and exposure edits where an existing limb needs motion.
"""
import argparse
import hashlib
from pathlib import Path
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_character import (ART, CLIPS, COLUMNS, EXERCISE_FRAMES,
                           EXERCISE_INDEX, GBA_FRAMES, GBA_INDEX, HEIGHT, WIDTH)

SOURCE = {
    "gym-runtime.png": "2b2a315224191ee0c37edba699abed95f6a1232b7a6003347466bdadf8aa8342",
    "gym-exercises.png": "05c727218e73a33ac6f245dd13093ec05b9be9fc34eb912973b42a0c5973494b",
}
FLOOR = 171  # Exclusive bottom boundary of a grounded shoe.
MOUTH = (60, 38, 69, 44)
SIZE = WIDTH, HEIGHT
FLIP = Image.Transpose.FLIP_LEFT_RIGHT
NEAREST = Image.Resampling.NEAREST


def read_atlas(path, index, expected=None):
    if hashlib.sha256(path.read_bytes()).hexdigest() != (expected or SOURCE[path.name]):
        raise ValueError(f"Unexpected illustrated source: {path.name}")
    with Image.open(path) as png:
        sheet = png.convert("RGBA")
    frames = {}
    for key, slot in index.items():
        x, y = slot % COLUMNS * WIDTH, slot // COLUMNS * HEIGHT
        frames[key] = sheet.crop((x, y, x + WIDTH, y + HEIGHT))
    return frames


def atlas(frames, order):
    result = Image.new("RGBA", (WIDTH * COLUMNS, HEIGHT * ((len(order) + COLUMNS - 1) // COLUMNS)))
    for slot, key in enumerate(order):
        result.paste(frames[key], (slot % COLUMNS * WIDTH, slot // COLUMNS * HEIGHT))
    return result


def progress(y, top, bottom):
    return max(0, min(1, (y - top) / (bottom - top)))


def pose_arms(frame, swing, profile=False):
    """Keep the head and hips fixed while moving the painted forearm and wrist."""
    result = frame.copy()
    for y in range(64, 109):
        weight = progress(y, 65, 94) * (1 - progress(y, 98, 109))
        dx = swing * weight
        # Taper the displacement over the existing sleeve/torso junction.
        if profile:
            anchors = (0, 58, 76, WIDTH)
            offsets = (0, 0, dx, 0)
        else:
            anchors = (0, 32, 48, 65, 81, WIDTH)
            offsets = (0, dx, 0, 0, dx, 0)
        for a, b, left, right in zip(anchors, anchors[1:], offsets, offsets[1:]):
            start, end = round(a + left), round(b + right)
            pixels = frame.crop((a, y, b, y + 1)).resize((end - start, 1), NEAREST)
            result.paste(pixels, (start, y))
    return result


def seam_at(points, y):
    for (top, first), (bottom, last) in zip(points, points[1:]):
        if y <= bottom:
            return round(first + (last - first) * progress(y, top, bottom))
    return points[-1][1]


def split_legs(frame, seam):
    rear, lead = Image.new("RGBA", SIZE), Image.new("RGBA", SIZE)
    for y in range(seam[0][0], HEIGHT):
        x = seam_at(seam, y)
        rear.paste(frame.crop((0, y, x, y + 1)), (0, y))
        lead.paste(frame.crop((x, y, WIDTH, y + 1)), (x, y))
    return rear, lead


def shift_foot(leg, dx, hem, lift=0):
    result = Image.new("RGBA", SIZE)
    for y in range(hem, HEIGHT):
        bend = progress(y, hem, 144)
        sy = y + round(lift * bend)
        if sy < HEIGHT:
            result.paste(leg.crop((0, sy, WIDTH, sy + 1)), (round(dx * bend), y))
    return result


def in_shadow(leg):
    r, g, b, alpha = leg.split()
    return Image.merge("RGBA", (r.point(lambda v: round(v * .85)),
                                 g.point(lambda v: round(v * .85)),
                                 b.point(lambda v: round(v * .91)), alpha))


# Three contacts per half stride in right-facing coordinates. Each side uses its
# own original hair, profile, and clothing. The seam follows the thigh overlap.
PROFILE_SEAMS = {
    "right": (
        ((108, 66), (119, 65), (132, 62), (150, 57)),
        ((109, 65), (121, 65), (140, 61), (154, 60)),
        ((109, 68), (120, 66), (128, 65), (136, 60), (153, 53)),
    ),
    "left": (
        ((105, 65), (119, 65), (138, 62), (151, 58)),
        ((107, 65), (121, 65), (140, 61), (155, 58)),
        ((106, 67), (120, 63), (128, 62), (136, 57), (150, 53)),
    ),
}


def profile_walk(source, direction):
    # Heel strike, load, and pass. In each half the supporting foot tracks back
    # under the hips. The advancing knee goes through instead of lifting in place.
    phases = []
    for near_support in (False, True):
        for phase, (rear_dx, lead_dx, arm_dx) in enumerate(((4, -3, 9), (9, -9, 1), (29, -13, -8))):
            frame = source[direction, phase]
            if direction == "left":
                frame = frame.transpose(FLIP)
            seam = PROFILE_SEAMS[direction][phase]
            rear, lead = split_legs(frame, seam)
            rear = shift_foot(rear, rear_dx, seam[0][0], lift=5 if phase == 2 else 0)
            lead = shift_foot(lead, lead_dx, seam[0][0])
            behind, ahead = (rear, lead) if near_support else (lead, rear)
            result = in_shadow(behind)
            result.alpha_composite(ahead)
            upper = pose_arms(frame, arm_dx if near_support else -arm_dx, profile=True)
            result.paste(upper.crop((0, 0, WIDTH, seam[0][0])), (0, 0))
            phases.append(result if direction == "right" else result.transpose(FLIP))
    return phases


def turn_step(frame, axis, hem):
    """Exchange support legs below the shorts without reversing her face or hair."""
    result = frame.copy()
    result.paste((0, 0, 0, 0), (0, hem, WIDTH, HEIGHT))
    for y in range(hem, HEIGHT):
        row = frame.crop((0, y, WIDTH, y + 1))
        span = row.getbbox()
        if span:
            mirror = round(span[0] + span[2] - 1 + (axis - (span[0] + span[2] - 1)) * progress(y, hem, hem + 9))
            result.paste(row.transpose(FLIP), (mirror - WIDTH + 1, y))
    return result


def axial_walk(source, direction):
    """Pair heel-strike, load, and pass poses with the opposite support foot."""
    result = []
    for opposite in (False, True):
        for phase in range(3):
            frame = source[direction, phase]
            if opposite:
                axis, hem = (117, 94) if direction == "down" else (112, 104)
                frame = turn_step(frame, axis, hem)
            swing = (1, 0, -2)[phase] * (-1 if opposite else 1)
            result.append(pose_arms(frame, swing))
    return result


def register_voice(source, output):
    # The source speaking gestures move the head as well as the arm. Keep the
    # illustrated standing poses, with the real four mouth shapes over each.
    for index in range(CLIPS["idle"]):
        standing = source["idle", index]
        ground_shift = FLOOR - standing.getbbox()[3]
        body = Image.new("RGBA", SIZE)
        body.paste(standing, (0, ground_shift))
        output["idle", index] = body
        for viseme in range(4):
            clip = f"talk{viseme}"
            frame = body.copy()
            frame.paste(source[clip, 0].crop(MOUTH), MOUTH[:2])
            output[clip, index] = frame


def exercise_scale(frame, clip):
    # The weight studies had extra headroom from their proof-sheet layout.
    # Restore the standing body's visual height while locking the sole pixels.
    if clip in ("triceps", "curls", "lateral_raises", "squats"):
        result = frame.copy()
        top, sole = 12, 151
        height = 148 if clip == "triceps" else 151
        body = frame.crop((0, top, WIDTH, sole)).resize((WIDTH, height), NEAREST)
        result.paste(body, (0, sole - height))
        if clip == "squats":
            # Tuck the illuminated outer plates in toward their collars.
            # Grip, shaft and body pixels are in the untouched center band.
            for edge, collar in ((0, 25), (WIDTH, 87)):
                left, right = sorted((edge, collar))
                plate = result.crop((left, 0, right, HEIGHT))
                narrower = round(plate.width * .84)
                result.paste((0, 0, 0, 0), (left, 0, right, HEIGHT))
                result.paste(plate.resize((narrower, HEIGHT), NEAREST),
                             (collar - narrower if edge == 0 else collar, 0))
        return result
    if clip == "cycling":
        result = Image.new("RGBA", SIZE)
        result.paste(frame, (0, FLOOR - frame.getbbox()[3]))
        return result
    return frame


def reconcile():
    source = read_atlas(ART / "gym-runtime.png", GBA_INDEX)
    active = source.copy()
    register_voice(source, active)
    for direction in ("down", "up", "left", "right"):
        poses = axial_walk(source, direction) if direction in ("down", "up") else profile_walk(source, direction)
        for phase, frame in enumerate(poses):
            active[direction, phase] = frame
    # Bring the leading shoulder forward with the opposing knee. The original
    # eight poses provide the contacts and both flight phases.
    for phase, swing in enumerate((2, 3, 1, 0, -2, -3, -1, 0)):
        active["jogging", phase] = pose_arms(source["jogging", phase], swing)
    exercise_source = read_atlas(ART / "gym-exercises.png", EXERCISE_INDEX)
    exercise = {key: exercise_scale(frame, key[0]) for key, frame in exercise_source.items()}
    trainer_strip = Path(__file__).parent / "art" / "stationary-cycling.png"
    trainer_frames = {("stationary_cycling", step): step for step in range(CLIPS["stationary_cycling"])}
    exercise.update(read_atlas(trainer_strip, trainer_frames,
                    "15fc2e9ee6fa0bdf7587b7d922da2641401a2fbb7e3f91c9012286bc4c84a2ed"))
    return active, exercise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    destination = parser.parse_args().directory
    destination.mkdir(parents=True, exist_ok=True)
    active, exercise = reconcile()
    atlas(active, GBA_FRAMES).save(destination / "gym-registered.png", optimize=True)
    atlas(exercise, EXERCISE_FRAMES).save(destination / "gym-registered-exercises.png", optimize=True)


if __name__ == "__main__":
    main()
