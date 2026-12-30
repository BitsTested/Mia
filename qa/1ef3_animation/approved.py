"""Capture the approved four-direction walking cells from native Tk at scale 1."""
import hashlib
import json
import os
import sys
import tempfile
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageDraw, ImageGrab

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mia_character import DIRECTIONS, HEIGHT, WIDTH
from mia_sprite import WalkingSprite


def main(output):
    output.mkdir(parents=True, exist_ok=True)
    os.environ["MIA_WALK_INTERPOLATED"] = "0"
    root = tk.Tk()
    root.title("MIA approved walking — native scale")
    root.geometry("380x270")
    root.configure(bg="#20252e")
    label = tk.Label(root, bg="#20252e")
    label.pack(expand=True)
    status = tk.Label(root, bg="#20252e", fg="white")
    status.pack()
    sprite = WalkingSprite(root, label)
    sprite.divisor = 1
    rows = []
    backgrounds = ("#20252e", "#e2e4e8")
    try:
        with tempfile.TemporaryDirectory(prefix="mia-walk-evidence-") as directory:
            frame = Path(directory) / "frame.png"
            for direction in DIRECTIONS:
                hashes, frames = [], []
                sprite.start(direction)
                sprite.clear_timer()
                count = sprite.cycle.lengths[direction]
                assert count == 10
                for phase in range(count):
                    sprite.cycle.phase = phase
                    sprite.render()
                    assert (sprite.image.width(), sprite.image.height()) == (WIDTH, HEIGHT) == (112, 176)
                    sprite.image.write(str(frame), format="png")
                    hashes.append(hashlib.sha256(frame.read_bytes()).hexdigest())
                    with Image.open(frame) as source:
                        frames.append(source.convert("RGBA"))
                    if phase == 4:
                        status.configure(text=f"{direction} | original frame {phase + 1} of {count}")
                        root.update()
                        x, y = root.winfo_rootx(), root.winfo_rooty()
                        ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(output / f"{direction}-approved-native.png")
                sprite.cycle.advance()
                assert sprite.cycle.current() == (direction, 0)
                sheet = Image.new("RGB", (5 * WIDTH, 2 * (HEIGHT + 16)), backgrounds[0])
                draw = ImageDraw.Draw(sheet)
                for index, source in enumerate(frames):
                    x, y = index % 5 * WIDTH, index // 5 * (HEIGHT + 16)
                    backdrop = Image.new("RGB", (WIDTH, HEIGHT), backgrounds[index // 5])
                    backdrop.paste(source, mask=source.getchannel("A"))
                    sheet.paste(backdrop, (x, y))
                    draw.text((x + 3, y + HEIGHT), f"{direction} {index + 1:02d}", fill="white")
                sheet.save(output / f"{direction}-approved-sheet.png")
                preview = [Image.alpha_composite(Image.new("RGBA", im.size, backgrounds[0]), im).convert("RGB") for im in frames]
                preview[0].save(output / f"{direction}-approved.gif", save_all=True,
                                append_images=preview[1:], duration=120, loop=0)
                rows.append({"direction": direction, "frames": count, "dimensions": [WIDTH, HEIGHT], "sha256": hashes})
                sprite.stop()
    finally:
        root.destroy()
    (output / "approved-native-audit.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
