"""Measure cold Tk frame assembly for the two visible avatar sizes."""
import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys
from time import perf_counter
import tkinter as tk


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("checkpoint")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from mia_character import DIRECTIONS
    from mia_sprite import WalkingSprite

    root = tk.Tk()
    root.withdraw()
    try:
        sprite = WalkingSprite(root, tk.Label(root))
        art = sprite.art
        assert set(art.walk_1ef7_clips) == set(DIRECTIONS)
        frames = [(direction, index) for direction in DIRECTIONS
                  for index in range(sprite.cycle.lengths[direction])]
        for direction, index in frames:
            source, _ = art.source_for_frame("gym", direction, index)
            art.sheet(source)
        samples, pixels = [], {}
        for cycle in range(4):
            art.frames.clear()
            if hasattr(art, "last_cell"):
                art.last_cell = None
            for direction, index in frames:
                started = perf_counter()
                small = art.frame("gym", direction, index, 4)
                native = art.frame("gym", direction, index, 1)
                samples.append((perf_counter() - started) * 1000)
                if cycle == 0:
                    for image, size in ((small, "status"), (native, "native")):
                        data = image.tk.call(str(image), "data", "-format", "png")
                        pixels[f"{direction}/{index}/{size}"] = sha256(data).hexdigest()
        ordered = sorted(samples)
        args.output.write_text(json.dumps({
            "source": args.checkpoint, "tk_version": root.tk.call("info", "patchlevel"),
            "scope": "cold raster assembly at status and native size with decoded atlases",
            "rendered_frame_pairs": len(samples),
            "median_ms": round(median(samples), 4),
            "p95_ms": round(ordered[ceil(.95 * len(ordered)) - 1], 4),
            "max_ms": round(ordered[-1], 4), "pixel_png_sha256": pixels,
        }, indent=2) + "\n", encoding="utf-8")
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
