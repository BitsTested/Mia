"""Compare ten exactly timed GIF cycles and extract visible motion evidence."""
import argparse
from bisect import bisect_right
import itertools
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageSequence
from scipy.ndimage import label

DIRECTIONS = ("down", "up", "left", "right")
NAMES = ("Forward", "Rear", "Left", "Right")
WIDTH, HEIGHT = 112, 176
BACKGROUND = "#272e3d"


def decode(path):
    with Image.open(path) as gif:
        assert gif.size == (WIDTH, HEIGHT) and gif.info["loop"] == 0
        frames, delays = zip(*((frame.convert("RGB"), frame.info["duration"])
                               for frame in ImageSequence.Iterator(gif)))
    assert sum(delays) == 1200 and len({frame.tobytes() for frame in frames}) == len(frames)
    return frames, tuple(itertools.accumulate(delays))


def measure(frames):
    observations = []
    for i, frame in enumerate(frames):
        data = np.array(frame, dtype=np.int16)
        fg = np.any(data != data[0, 0], axis=2)
        difference = np.abs(data - np.asarray(frames[i - 1], dtype=np.int16))
        changed = difference @ np.array([.299, .587, .114]) >= 15.5
        y, x = np.where(fg)
        _, torso_x = np.nonzero(fg[84:104])
        # The lilac shoe pixels are identifiable through this particular
        # palette. An occluded or joined shoe can yield one observed region.
        shoes = fg & (data[:, :, 2] >= data[:, :, 1]) & (data[:, :, 0] > 90)
        shoes[:139] = False
        components, n = label(shoes)
        tracks = []
        for k in range(1, n + 1):
            sy, sx = np.where(components == k)
            if len(sx) >= 28:
                tracks.append([round(float(sx.mean()), 1), round(float(sy.mean()), 1), int(sy.max())])
        observations.append({
            "frame": i + 1,
            "changed_pixels_from_previous": int(changed.sum()),
            "changed_shoe_band_pixels": int(changed[139:].sum()),
            "changed_arm_and_torso_band_pixels": int(changed[77:113].sum()),
            "visible_shoe_regions": sorted(tracks),
            "lowest_opaque_y": int(y.max()),
            "torso_band_center_x": round(float(torso_x.mean()), 1),
            "silhouette_bounds": [int(x.min()), int(y.min()), int(x.max()), int(y.max())],
        })
    return observations


def video(sequences, output, rate, cycles=10):
    width, height = WIDTH * 4, (HEIGHT + 20) * 2
    fps = 50
    with subprocess.Popen([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-framerate", str(fps),
        "-i", "-", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ], stdin=subprocess.PIPE) as stream:
        for tick in range(round(cycles * 1.2 * rate * fps)):
            phase_ms = (tick * 1000 / fps / rate) % 1200
            frame = Image.new("RGB", (width, height), BACKGROUND)
            draw = ImageDraw.Draw(frame)
            for row, clips in enumerate(sequences):
                y = row * (HEIGHT + 20)
                for column, (poses, edges) in enumerate(clips):
                    x = column * WIDTH
                    index = bisect_right(edges, phase_ms)
                    frame.paste(poses[index], (x, y + 20))
                    draw.text((x + 4, y + 4),
                              f"{'Prior' if row == 0 else 'Refined'} · {NAMES[column]}",
                              fill="white")
            stream.stdin.write(frame.tobytes())
        stream.stdin.close()
        if stream.wait():
            raise RuntimeError(f"Could not encode {output}")


def run(before, after, output):
    output.mkdir(parents=True, exist_ok=True)
    sequences = [[decode(path / f"{direction}-cycle.gif") for direction in DIRECTIONS]
                 for path in (before, after)]
    metrics = {}
    for col, direction in enumerate(DIRECTIONS):
        old, current = (row[col][0] for row in sequences)
        metrics[direction] = {"prior": measure(old), "refined": measure(current)}
        seam = Image.new("RGB", (WIDTH * 4, (HEIGHT + 20) * 2), BACKGROUND)
        draw = ImageDraw.Draw(seam)
        for row, frames in enumerate((old, current)):
            y = row * (HEIGHT + 20)
            for col, (index, mark) in enumerate(zip((-2, -1, 0, 1), ("-2", "-1", "1", "2"))):
                x = col * WIDTH
                seam.paste(frames[index], (x, y + 20))
                draw.text((x + 4, y + 4), f"{'Prior' if row == 0 else 'Refined'} {mark}",
                          fill="white")
        seam.save(output / f"{direction}-seam-comparison.png")
    (output / "pose-measurements.json").write_text(json.dumps(metrics, indent=2) + "\n")
    video(sequences, output / "comparison-normal.mp4", 1)
    video(sequences, output / "comparison-half.mp4", 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("before", "after", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    run(args.before, args.after, args.output)
