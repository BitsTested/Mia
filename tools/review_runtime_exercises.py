"""Export individual cells, contact sheets and loops from MIA's Tk renderer."""

import argparse
from pathlib import Path
import sys
import tkinter as tk

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_atlas_cleanup import clean_atlas
from mia_character import CLIPS, EXERCISE_CLIPS, GBA_ASSET, GBA_INDEX, HEIGHT, WIDTH
from mia_sprite import CharacterArt, FRAME_MS
from tools.review_runtime_sprites import ACCENT, BACKGROUND, label, native_frame, place


TITLES = {
    "triceps": "Overhead triceps extension",
    "curls": "Biceps curls",
    "lateral_raises": "Lateral raises",
    "squats": "Barbell squats",
    "stationary_cycling": "Stationary cycling",
    "cycling": "Bicycle pedaling",
    "jogging": "Previously reconciled jogging",
}


def contact_sheet(output, title, runtime, earlier=()):
    cell_pitch = WIDTH + 12
    row_pitch = HEIGHT + 39
    board = Image.new("RGB", (cell_pitch * len(runtime) + 12, 52 + row_pitch * (1 + bool(earlier))), BACKGROUND)
    label(board, 12, 10, title, 23)
    rows = (("Earlier runtime", earlier), ("Exercise review", runtime)) if earlier else (("Runtime frames", runtime),)
    for row, (heading, frames) in enumerate(rows):
        y = 48 + row * row_pitch
        label(board, 12, y - 4, heading, 14, ACCENT)
        for i, frame in enumerate(frames):
            x = 12 + cell_pitch * i
            place(board, frame, (x, y + 18))
            label(board, x + 2, y + HEIGHT + 20, str(i + 1), 12)
    board.save(output, optimize=True)


def export_clip(directory, clip, runtime, earlier):
    destination = directory / clip
    frames = destination / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    current = [native_frame(runtime, clip, i, 1) for i in range(CLIPS[clip])]
    previous = [native_frame(earlier, clip, i, 1) for i in range(CLIPS[clip])]
    for i, frame in enumerate(current):
        frame.save(frames / f"{i:02d}.png", optimize=True)
    contact_sheet(destination / "contact.png", TITLES[clip], current)
    contact_sheet(destination / "before-after.png", TITLES[clip], current, previous)
    loop = []
    for i in range(CLIPS[clip]):
        board = Image.new("RGB", (WIDTH * 2, HEIGHT * 2), BACKGROUND)
        place(board, native_frame(runtime, clip, i, 2), (0, 0))
        loop.append(board)
    loop[0].save(destination / "loop.gif", save_all=True, append_images=loop[1:],
                 duration=FRAME_MS, loop=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = tk.Tk()
    root.withdraw()
    try:
        runtime, previous, original = (CharacterArt(root) for _ in range(3))
        for art in (runtime, previous, original):
            art.approved_clips = {}
        if runtime.exercise_data is None:
            raise ValueError("The reviewed exercise atlas failed runtime verification")
        previous.exercise_data = None
        original.gba_data, _ = clean_atlas(GBA_ASSET.read_bytes(), WIDTH, HEIGHT, GBA_INDEX.values())
        for clip in EXERCISE_CLIPS:
            export_clip(args.output, clip, runtime, previous)
        export_clip(args.output, "jogging", runtime, original)
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
