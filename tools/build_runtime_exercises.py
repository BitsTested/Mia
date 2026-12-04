"""Build the gym exercise review atlas from the approved illustrated source."""

import argparse
from hashlib import sha256
from pathlib import Path
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_character import CLIPS, COLUMNS, EXERCISE_CLIPS, EXERCISE_FRAMES, GBA_FRAMES, HEIGHT, WIDTH
from tools.build_runtime_sprites import approved_frames, rectangle
from tools.mia_exercise_cycling import cycling_clips
from tools.mia_exercise_squats import squat_clip
from tools.mia_exercise_weights import weight_clips


def opaque_components(alpha):
    solid = {(i % WIDTH, i // WIDTH) for i, value in enumerate(alpha.tobytes()) if value}
    sizes = []
    while solid:
        group = [solid.pop()]
        for x, y in group:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    point = x + dx, y + dy
                    if point in solid:
                        solid.remove(point)
                        group.append(point)
        sizes.append(len(group))
    return sizes


def validate_frame(frame, clip, phase):
    if frame.mode != "RGBA" or frame.size != (WIDTH, HEIGHT):
        raise ValueError(f"{clip} {phase} has the wrong canvas")
    alpha = frame.getchannel("A")
    bounds = alpha.getbbox()
    if bounds is None or not (2 <= bounds[0] and 2 <= bounds[1]
                              and bounds[2] <= WIDTH - 2 and bounds[3] <= HEIGHT - 2):
        raise ValueError(f"{clip} {phase} is empty or crosses its transparent border: {bounds}")
    if set(alpha.tobytes()) != {0, 255}:
        raise ValueError(f"{clip} {phase} contains alpha fringe")
    groups = opaque_components(alpha)
    if len(groups) != 1:
        raise ValueError(f"{clip} {phase} has disconnected pixels: {sorted(groups)}")
    return bounds


def exercise_frames():
    source, _ = approved_frames()
    cells = tuple(source.crop(rectangle(index)) for index in range(len(GBA_FRAMES)))
    clips = weight_clips(cells)
    clips["squats"] = squat_clip(cells)
    clips.update(cycling_clips(cells))
    for clip in EXERCISE_CLIPS:
        frames = clips[clip]
        if len(frames) != CLIPS[clip] or len({frame.tobytes() for frame in frames}) != CLIPS[clip]:
            raise ValueError(f"{clip} needs {CLIPS[clip]} distinct frames for this atlas")
        for i, frame in enumerate(frames):
            validate_frame(frame, clip, i)
    return clips


def build_atlas():
    clips = exercise_frames()
    rows = (len(EXERCISE_FRAMES) + COLUMNS - 1) // COLUMNS
    atlas = Image.new("RGBA", (WIDTH * COLUMNS, HEIGHT * rows))
    for i, (clip, step) in enumerate(EXERCISE_FRAMES):
        atlas.paste(clips[clip][step], rectangle(i)[:2])
    return atlas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    atlas = build_atlas()
    atlas.save(args.output, optimize=True)
    print(f"{len(EXERCISE_FRAMES)} exercise frames · SHA-256 {sha256(args.output.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
