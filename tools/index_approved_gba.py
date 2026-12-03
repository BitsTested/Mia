"""Index the approved illustrated cells for a separate 2D body-layer redraw."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mia_atlas_cleanup import clean_atlas
from mia_character import COLUMNS, GBA_ASSET, GBA_FRAMES, GBA_INDEX, GBA_SHA256, HEIGHT, WIDTH


FACE_BAND_HEIGHT = 48
SOURCE_REVISION = "2abf2ea472049e196681a5c51a4bb926a0d9aa08"


def index_frames():
    source = GBA_ASSET.read_bytes()
    if hashlib.sha256(source).hexdigest() != GBA_SHA256:
        raise ValueError("The illustrated atlas does not match the approved source")
    cleaned, _ = clean_atlas(source, WIDTH, HEIGHT, range(len(GBA_FRAMES)))
    with Image.open(BytesIO(cleaned)) as png:
        atlas = png.convert("RGBA")

    frames, records = [], []
    whole_sources, lower_sources = {}, {}
    for index, (clip, step) in enumerate(GBA_FRAMES):
        row, col = divmod(index, COLUMNS)
        x, y = col * WIDTH, row * HEIGHT
        frame = atlas.crop((x, y, x + WIDTH, y + HEIGHT))
        bounds = frame.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError(f"Empty approved frame {index}")
        pixels = frame.tobytes()
        lower_pixels = frame.crop((0, FACE_BAND_HEIGHT, WIDTH, HEIGHT)).tobytes()
        record = {
            "index": index,
            "clip": clip,
            "step": step,
            "source_rect_xywh": (x, y, WIDTH, HEIGHT),
            "opaque_bounds_xyxy": bounds,
            "full_cell_reference": whole_sources.setdefault(pixels, index),
            "lower_cell_reference": lower_sources.setdefault(lower_pixels, index),
        }
        if clip.startswith("talk"):
            neutral_index = GBA_INDEX["talk0", step]
            neutral = frame if clip == "talk0" else frames[neutral_index]
            delta = ImageChops.difference(neutral, frame)
            record["viseme_reference"] = neutral_index
            record["viseme_change_bounds_xyxy"] = delta.getbbox(alpha_only=False)
        frames.append(frame)
        records.append(record)
    return {
        "atlas": GBA_ASSET.relative_to(ROOT).as_posix(),
        "source_revision": SOURCE_REVISION,
        "source_sha256": GBA_SHA256,
        "cleaned_sha256": hashlib.sha256(cleaned).hexdigest(),
        "cell_size": (WIDTH, HEIGHT),
        "lower_cell_start_y": FACE_BAND_HEIGHT,
        "unique_full_cells": len(whole_sources),
        "unique_lower_cells": len(lower_sources),
        "frames": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(index_frames(), indent=2) + "\n")


if __name__ == "__main__":
    main()
