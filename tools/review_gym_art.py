"""Export labeled 0.8.2-dev contact sheets and GIFs from the shipped art."""
import argparse
from pathlib import Path
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mia_character import (ACTIVITIES, CLIPS, DIRECTIONS, EXERCISE_INDEX, EXERCISE_REVIEW_ASSET,
                           EXERCISE_REVIEW_SHA256, GBA_INDEX, GBA_REGISTERED_ASSET,
                           GBA_REGISTERED_SHA256, GBA_RUNTIME_ASSET, HEIGHT, WIDTH)
from tools.reconcile_gym_art import FLOOR, MOUTH, read_atlas

STANDING = ("idle", "talk0", "talk1", "talk2", "talk3")
BACKGROUND = "#263041"


def checked_frame(frame, label):
    alpha = frame.getchannel("A")
    left, top, right, bottom = alpha.getbbox()
    assert 2 <= left < right <= WIDTH - 2 and 2 <= top < bottom <= HEIGHT - 2, (label, alpha.getbbox())
    assert sum(alpha.histogram()[1:255]) == 0, (label, "Transparency fringe")
    pixels = {(i % WIDTH, i // WIDTH) for i, value in enumerate(alpha.tobytes()) if value}
    frontier = [pixels.pop()]
    for x, y in frontier:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                position = x + dx, y + dy
                if position in pixels:
                    pixels.remove(position)
                    frontier.append(position)
    assert not pixels, (label, "Detached pixels", len(pixels))


def validate(active, review):
    clips = (*STANDING, *DIRECTIONS, *ACTIVITIES)
    for clip in clips:
        frames = [(review if (clip, i) in review else active)[clip, i] for i in range(CLIPS[clip])]
        for index, frame in enumerate(frames):
            checked_frame(frame, (clip, index))
        if clip in (*DIRECTIONS, *ACTIVITIES):
            assert len({frame.tobytes() for frame in frames}) == len(frames), (clip, "Repeated motion cell")
    for index in range(CLIPS["idle"]):
        standing = active["idle", index]
        assert standing.getbbox()[3] == FLOOR
        for clip in STANDING[1:]:
            speaking = active[clip, index].copy()
            speaking.paste(standing.crop(MOUTH), MOUTH[:2])
            assert speaking.tobytes() == standing.tobytes(), (clip, index, "Body shifted during speech")
    print("Checked 44 live cells and 56 workout review cells for margins, alpha and disconnected pixels.")


def contact_sheet(rows, destination):
    cell_w, cell_h = WIDTH + 10, HEIGHT + 29
    width = max(len(row) for row in rows) * cell_w
    result = Image.new("RGB", (width, cell_h * len(rows)), "#161d29")
    draw = ImageDraw.Draw(result)
    for y, row in enumerate(rows):
        for x, (label, frame) in enumerate(row):
            px, py = x * cell_w, y * cell_h
            draw.rectangle((px + 2, py + 2, px + cell_w - 3, py + cell_h - 3), fill=BACKGROUND)
            result.paste(frame, (px + 5, py + 14), frame)
            draw.text((px + 6, py + HEIGHT + 13), label, fill="#e4e9f1")
    result.save(destination, optimize=True)


def gif(frames, path, duration):
    rendered = []
    for frame in frames:
        background = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
        background.paste(frame, (0, 0), frame)
        rendered.append(background.resize((WIDTH * 2, HEIGHT * 2), Image.Resampling.NEAREST))
    rendered[0].save(path, save_all=True, append_images=rendered[1:], duration=duration, loop=0, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    output = parser.parse_args().directory
    output.mkdir(parents=True, exist_ok=True)
    source_before = read_atlas(GBA_RUNTIME_ASSET, GBA_INDEX)
    active = read_atlas(GBA_REGISTERED_ASSET, GBA_INDEX, GBA_REGISTERED_SHA256)
    exercise = read_atlas(EXERCISE_REVIEW_ASSET, EXERCISE_INDEX, EXERCISE_REVIEW_SHA256)
    validate(active, exercise)
    combined = active | exercise
    for name, clips in (("walking", DIRECTIONS), ("standing-and-speaking", STANDING), ("workout-review", ACTIVITIES)):
        rows = [[(f"{clip} {i + 1}", combined[clip, i]) for i in range(CLIPS[clip])] for clip in clips]
        contact_sheet(rows, output / (name + ".png"))
        for clip, row in zip(clips, rows):
            if not clip.startswith("talk"):
                gif([frame for _, frame in row], output / (clip + ".gif"), 420 if clip == "idle" else 140)
    gif([active[f"talk{i}", 0] for i in (0, 1, 2, 3, 2, 1)], output / "mouth-shapes.gif", 160)
    comparison = (("Idle", "idle", 0), ("Speaking", "talk2", 2), ("Forward", "down", 5), ("Rear", "up", 4), ("Right", "right", 5))
    contact_sheet([[(f"{version} {label}", frames[clip, index]) for label, clip, index in comparison]
                   for version, frames in (("0.8.1", source_before), ("0.8.2", active))], output / "before-after.png")


if __name__ == "__main__":
    main()
