"""Render runtime motion previews with the real Tk frame renderer."""

import argparse
from io import BytesIO
from pathlib import Path
import sys
import tkinter as tk

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_character import CLIPS, DIRECTIONS, GBA_ASSET, GBA_INDEX, HEIGHT, WIDTH
from mia_atlas_cleanup import clean_atlas
from mia_sprite import CharacterArt, FRAME_MS
from tools.build_runtime_sprites import approved_frames, rectangle

BACKGROUND = "#171c24"
PANEL = "#282f3b"
TEXT = "#f0edf6"
ACCENT = "#d5a8ee"


def label(board, x, y, value, size=16, fill=TEXT):
    ImageDraw.Draw(board).text((x, y), value, font=ImageFont.load_default(size=size), fill=fill)


def native_frame(art, clip, phase, scale):
    picture = art.frame("gym", clip, phase, -scale)
    png = picture.tk.call(str(picture), "data", "-format", "png")
    with Image.open(BytesIO(png)) as image:
        return image.convert("RGBA")


def place(board, frame, point):
    board.paste(PANEL, (*point, point[0] + frame.width, point[1] + frame.height))
    board.paste(frame, point, frame)


def loop_preview(output, original, runtime, clips, title, interval):
    width, height = WIDTH * 2, HEIGHT * 2
    pitch = width + 12
    phases = CLIPS[clips[0]]
    frames = []
    for phase in range(phases):
        board = Image.new("RGB", (pitch * len(clips) + 12, 2 * height + 168), BACKGROUND)
        label(board, 12, 10, title, 24)
        label(board, 12, 47, f"Approved source · beat {phase + 1}/{phases}", 17, ACCENT)
        label(board, 12, height + 104, f"Reconciled runtime · beat {phase + 1}/{phases}", 17, ACCENT)
        for column, clip in enumerate(clips):
            x = 12 + column * pitch
            for y, art in ((74, original), (height + 132, runtime)):
                place(board, native_frame(art, clip, phase, 2), (x, y))
            label(board, x + 8, height + 80, clip.capitalize())
        frames.append(board)
    frames[0].save(output, save_all=True, append_images=frames[1:], duration=interval, loop=0)


def contact_sheet(output, art):
    pitch = WIDTH + 12
    row = HEIGHT + 23
    board = Image.new("RGB", (8 * pitch + 104, 5 * row + 58), BACKGROUND)
    label(board, 16, 11, "Reconciled motion in the desktop renderer", 24)
    for r, clip in enumerate((*DIRECTIONS, "jogging")):
        y = 48 + r * row
        label(board, 16, y + 74, clip.capitalize(), 17, ACCENT)
        for phase in range(CLIPS[clip]):
            x = 104 + phase * pitch
            place(board, native_frame(art, clip, phase, 1), (x, y))
            label(board, x + 4, y + HEIGHT + 2, str(phase + 1), 12)
    board.save(output, optimize=True)


def bleed_review(output):
    cleaned, removed = approved_frames()
    with Image.open(GBA_ASSET) as raw:
        original = raw.convert("RGBA")
    boxes = ((33, "Left walk", (70, 142, 106, 174)),
             (39, "Right walk", (9, 143, 45, 175)),
             (54, "Squat", (75, 50, 111, 82)),
             (62, "Stationary cycle", (75, 51, 111, 83)))
    board = Image.new("RGB", (886, 434), BACKGROUND)
    label(board, 16, 12, "Adjacent-sprite bleed", 23)
    label(board, 16, 55, "Source", 16, ACCENT)
    label(board, 16, 227, "Cleaned", 16, ACCENT)
    for column, (slot, action, crop) in enumerate(boxes):
        x = 97 + 194 * column
        label(board, x, 50, f"{action} · cell {slot}", 15)
        for row, atlas in enumerate((original, cleaned)):
            detail = atlas.crop(rectangle(slot)).crop(crop)
            zoom = detail.resize((detail.width * 5, detail.height * 5), Image.Resampling.NEAREST)
            place(board, zoom, (x, 73 + 172 * row))
    label(board, 16, 410, f"{sum(removed.values())} neighboring pixels removed across {len(removed)} source cells", 14)
    board.save(output, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    root = tk.Tk()
    root.withdraw()
    try:
        original, runtime = CharacterArt(root), CharacterArt(root)
        original.gba_data, _ = clean_atlas(GBA_ASSET.read_bytes(), WIDTH, HEIGHT, GBA_INDEX.values())
        loop_preview(args.output / "walk-loops.gif", original, runtime, DIRECTIONS,
                     "MIA walking loops", FRAME_MS)
        loop_preview(args.output / "jog-loop.gif", original, runtime, ("jogging",),
                     "MIA jogging loop", 100)
        contact_sheet(args.output / "motion-contact-sheet.png", runtime)
        bleed_review(args.output / "atlas-bleed.png")
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
