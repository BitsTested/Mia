"""Build the review-only gait atlas from the pinned art and prior additive poses.

OpenCV 4.11.0 and NumPy are authoring dependencies. The application reads only
the resulting PNG and phase map. Every intermediate samples one artwork cell.
"""
import hashlib
from itertools import product
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import mia_animation_084 as approved
from mia_character import DIRECTIONS, HEIGHT, WIDTH

# Pose numbers refer to the prior preview. Each anchor names the number of
# distinct movement exposures to draw before the next anchor, including wrap.
# Both front halves omit the standing cell. Back retains its original arm
# opposition. The side junctions cover the occluded-foot passing positions.
PHASES = {
    "down": [(1, 1), (3, 0), (4, 0), (6, 1), (8, 0), (10, 2),
             (12, 1), (14, 0), (15, 0), (17, 1), (19, 0), (21, 2)],
    "up": [(2, 1), (4, 0), (6, 1), (7, 1), (9, 1), (11, 1),
           (13, 1), (14, 0), (15, 3)],
    "left": [(5, 1), (7, 1), (8, 3), (9, 0), (11, 1), (12, 1),
             (14, 0), (15, 1), (2, 2), (3, 0)],
    "right": [(6, 1), (7, 0), (9, 2), (14, 1), (4, 1), (12, 1),
              (13, 2), (15, 1), (2, 2)],
}
PRIOR_INDEX_SHA256 = "909b1978f9997fca5ec72ea15a4f0f95c545908ae1c0cfa4d4e88351ef0ec531"
GRID = np.stack(np.meshgrid(np.arange(WIDTH, dtype=np.float32),
                            np.arange(HEIGHT, dtype=np.float32)), axis=-1)
# Extend the terminal right wrist slightly below its existing contact pose.
# Keep the shoulder, elbow and hip restrained to preserve the arm silhouette.
RIGHT_WRIST = {
    12: ((54, 79, 54, 79), (64, 94, 63, 95), (72, 104, 69, 105), (59, 112, 59, 112)),
    13: ((54, 79, 54, 79), (64, 98, 63, 99), (71, 107, 68, 109), (57, 114, 57, 114)),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def crop(sheet, index):
    x, y = index % 8 * WIDTH, index // 8 * HEIGHT
    return sheet.crop((x, y, x + WIDTH, y + HEIGHT))


def prior_frames():
    path = approved.ASSET.with_name("gym-walk-refined.png")
    index = path.with_suffix(".json").read_bytes()
    assert digest(index) == PRIOR_INDEX_SHA256
    metadata = json.loads(index)
    assert digest(path.read_bytes()) == metadata["atlas_sha256"]
    assert digest(approved.ASSET.read_bytes()) == approved.ATLAS_SHA256
    with Image.open(path) as additions, Image.open(approved.ASSET) as base:
        return {
            direction: [
                (kind, slot, crop(additions, slot) if kind == "addition"
                 else crop(base, approved.SLOTS[direction][slot]))
                for kind, slot in clip["frames"]
            ]
            for direction, clip in metadata["clips"].items()
        }


def resample(source, coordinates):
    # Premultiply colors at transparent edges. Sampling does not combine poses.
    pixels = np.array(source, dtype=np.float32)
    pixels[:, :, :3] *= pixels[:, :, 3:] / 255
    data = cv2.remap(pixels, coordinates, None, cv2.INTER_CUBIC,
                     borderMode=cv2.BORDER_CONSTANT).clip(0, 255)
    alpha = data[:, :, 3:]
    data[:, :, :3] = np.divide(data[:, :, :3] * 255, alpha,
                              out=np.zeros_like(data[:, :, :3]), where=alpha > 0)
    return np.rint(data).clip(0, 255).astype(np.uint8)


def articulate(source, anchors, radius=21):
    points = np.array(anchors, dtype=np.float32)
    start, moved = points[:, :2], points[:, 2:]

    def weight(distance):
        unit = np.minimum(distance / radius, 1)
        return (1 - unit) ** 4 * (4 * unit + 1)

    neighborhood = weight(np.linalg.norm(moved[:, None] - moved[None, :], axis=-1))
    offsets = np.linalg.solve(neighborhood + np.eye(len(points)) * .025, start - moved)
    local = weight(np.linalg.norm(GRID[:, :, None] - moved[None, None, :], axis=-1))
    return Image.fromarray(resample(source, (GRID + local @ offsets).astype(np.float32)))


def grayscale(frame):
    pixels = np.asarray(frame)
    alpha = pixels[:, :, 3:] / 255
    display = pixels[:, :, :3] * alpha + (1 - alpha) * 24
    return cv2.cvtColor(display.astype(np.uint8), cv2.COLOR_RGB2GRAY)


def transition(source, target, fraction):
    # The correspondences guide geometry only. Sample the nearer pose and hold
    # its head pixels. Restrict shoulder movement at the border of that hold.
    solver = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    solver.setFinestScale(0)
    motion = solver.calc(grayscale(source), grayscale(target), None)
    for row in range(77, 83):
        motion[row] *= (row - 76) / 7
    motion[:77] = 0
    sample = GRID - fraction * motion
    for _ in range(4):
        delta = cv2.remap(motion, sample, None, cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT)
        sample = (sample + GRID - fraction * delta) / 2
    data = resample(source, sample)
    data[:77] = np.asarray(source)[:77]
    return Image.fromarray(data)


def handoff(source, target, count, *, hold_contact=False):
    """Choose a source texture at the occlusion handoff, never mix textures."""
    candidates = []
    for step in range(1, count + 1):
        fraction = step / (count + 1)
        options = []
        if fraction <= (.5 if hold_contact else 2 / 3):
            options.append(transition(source, target, fraction))
        if fraction >= (.5 if hold_contact else 1 / 3):
            options.append(transition(target, source, 1 - fraction))
        candidates.append(options)
    background = Image.new("RGBA", source.size, "#272e3d")

    def compare(poses):
        sequence = [Image.alpha_composite(background, f).convert("RGB")
                    for f in (source, *poses, target)]
        differences = [
            sum(ImageChops.difference(a, b).convert("L").histogram()[16:])
            for a, b in zip(sequence, sequence[1:])
        ]
        return max(differences), sum(n * n for n in differences)

    return min(product(*candidates), key=compare)


def right_contact(frames):
    # When the shoes overlap, a generic correspondence can mistake the
    # visible support shoe for the opposite shoe and tear the calf. Use the
    # original approach art with two small ankle and knee adjustments.
    passing = frames[4][2]
    extending = frames[6][2]
    return (
        articulate(passing, ((43, 155, 48, 156), (69, 149, 64, 149),
                             (44, 159, 49, 161), (72, 155, 67, 155),
                             (58, 114, 58, 114)), 24),
        articulate(extending, ((37, 155, 42, 155), (71, 150, 69, 148),
                               (34, 162, 39, 162), (75, 157, 72, 155),
                               (57, 116, 57, 116)), 24),
    )


def build(output):
    cv2.setNumThreads(1)
    prior = prior_frames()
    additions = []
    clips = {}

    def store(frame):
        additions.append(frame)
        return ["addition", len(additions) - 1]

    for direction in DIRECTIONS:
        anchors = PHASES[direction]
        frames = prior[direction]
        if direction == "right":
            for index, points in RIGHT_WRIST.items():
                frames[index] = ("addition", None, articulate(frames[index][2], points))
        exposures = []
        phases = []
        for index, (key, count) in enumerate(anchors):
            following = anchors[(index + 1) % len(anchors)][0]
            kind, slot, source = frames[key]
            exposures.append(["original", slot] if kind == "original" else store(source))
            phases.append([key])
            if count:
                if direction == "right" and (key, following) == (2, 6):
                    poses = right_contact(frames)
                else:
                    poses = handoff(source, frames[following][2], count, hold_contact=direction == "down")
                for step, pose in enumerate(poses, 1):
                    exposures.append(store(pose))
                    phases.append([key, following, step, count])
        assert len(exposures) % 2 == 0, direction
        edges = [round(i * 120 / len(exposures)) * 10 for i in range(len(exposures) + 1)]
        clips[direction] = {"frames": exposures,
                            "ms": [b - a for a, b in zip(edges, edges[1:])],
                            "prior_poses": phases}

    tile = Image.new("RGBA", (8 * WIDTH, ((len(additions) + 7) // 8) * HEIGHT))
    for index, frame in enumerate(additions):
        tile.paste(frame, (index % 8 * WIDTH, index // 8 * HEIGHT))
    hashes = [digest(frame.tobytes()) for frame in additions]
    assert len(set(hashes)) == len(hashes)
    output.mkdir(parents=True, exist_ok=True)
    asset = output / "gym-walk-continuous.png"
    tile.save(asset, optimize=True)
    asset.with_suffix(".json").write_text(json.dumps({
        "source_sha256": approved.ATLAS_SHA256, "prior_index_sha256": PRIOR_INDEX_SHA256,
        "atlas_sha256": digest(asset.read_bytes()), "cells": len(additions),
        "cell_dimensions": [WIDTH, HEIGHT], "clips": clips, "rgba_sha256": hashes,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
