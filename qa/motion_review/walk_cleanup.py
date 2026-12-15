"""Recover the wrist and costume details of the reviewed walking clips."""

from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import front_walk as front
import grounded_walk as art
import limb_walk as limbs

PRIOR_INDEX_SHA256 = "b82d54c72d0faa5cd85c071db4429454626e74c5de220fbfa9712c0a97a4e5c3"


def restore_detail(raster, donor, rows, columns, region):
    """Use the painted color under each pose without changing its coverage."""
    output = np.array(raster)
    donor = np.asarray(donor)
    row = np.rint(rows).astype(int).clip(0, art.HEIGHT - 1)
    column = np.rint(columns).astype(int).clip(0, art.WIDTH - 1)
    painted = donor[row, column]
    inside = region & (output[..., 3] >= 128) & (painted[..., 3] >= 192)
    output[inside, :3] = np.rint(output[inside, :3] * 0.26 + painted[inside, :3] * 0.74)
    return Image.fromarray(output)


def front_cuff(frame, index, donor):
    bob = front.STEP_BOB[index % len(front.STEP_BOB)]
    displacement = front.arm_displacement(index / art.FRAME_COUNT)
    arm = ((art.X <= 45) | (art.X >= 71)) & (art.Y >= 85 + bob) & (art.Y < 117)
    arm &= abs(displacement) > 0.01
    rows = art.Y - bob - displacement
    result = restore_detail(frame, donor, rows, art.X, arm)
    np.testing.assert_array_equal(np.asarray(result)[~arm], np.asarray(frame)[~arm])
    return result


def side_arm(image, pivot, anchor, angle, scale=1):
    antialiased = limbs.place_arm(image, pivot, anchor, angle, scale)
    c, s = math.cos(angle), math.sin(angle)
    source = ((art.GRID - anchor) @ np.array([[c, -s], [s, c]])) / scale + pivot
    return restore_detail(antialiased, image, source[..., 1], source[..., 0],
                          np.ones(art.X.shape, dtype=bool))


def purple(pixels):
    r, g, b, a = pixels.astype(int).transpose(2, 0, 1)
    return (a >= 160) & (b - g >= 8) & (r - b < 30)


def side_costume(direction):
    original = np.array(art.side_body(direction))
    cleaned = original.copy()

    # The original shoulder sample contains the corner of a static arm.
    # Cover that corner with nearby costume when the moving arm swings away.
    columns = slice(63, 68) if direction == "left" else slice(53, 58)
    covered = cleaned[83:87, columns, :3]
    red, green, blue = covered.astype(int).transpose(2, 0, 1)
    fabric = original[87, columns]
    use = (red - blue > 36) & (green > blue + 8) & (fabric[None, :, 3] >= 160)
    covered[use] = np.broadcast_to(fabric[None, :, :3], covered.shape)[use]

    # Remove one-row contrast specks in the painted side suit. The existing
    # trim, silhouette, and larger shading changes own their pixels.
    top, center, bottom = (original[start:start + 25] for start in (88, 89, 90))
    neighbors = top[..., :3].astype(int), bottom[..., :3].astype(int)
    reference = (neighbors[0] + neighbors[1]) / 2
    similar = np.max(abs(neighbors[0] - neighbors[1]), axis=-1) <= 15
    isolated = np.max(abs(center[..., :3] - reference), axis=-1) >= 24
    replace = purple(top) & purple(center) & purple(bottom) & similar & isolated
    cleaned[89:114, :, :3][replace] = np.rint(reference[replace])
    np.testing.assert_array_equal(cleaned[..., 3], original[..., 3])
    return Image.fromarray(cleaned)


def build(output):
    prior_atlas = art.approved.ASSET.with_name("gym-walk-limbs.png")
    prior_index = prior_atlas.with_suffix(".json").read_bytes()
    art.check_digest(prior_index, PRIOR_INDEX_SHA256)
    index = json.loads(prior_index)
    art.check_digest(prior_atlas.read_bytes(), index["atlas_sha256"])
    with Image.open(prior_atlas) as source:
        sheet = source.copy()
        clips = index["clips"]
        donor = art.original_cells()["down"][0]
        front_frames = [front_cuff(art.read_cell(source, slot), phase, donor)
                        for phase, (_, slot) in enumerate(clips["down"]["frames"])]
        for direction in ("down", "left", "right"):
            frames = (front_frames if direction == "down" else
                      limbs.side_cycle(direction, torso_art=side_costume, arm_painter=side_arm))
            for (kind, slot), frame in zip(clips[direction]["frames"], frames, strict=True):
                assert kind == "addition"
                before = np.asarray(art.read_cell(source, slot))
                after = np.asarray(frame)
                np.testing.assert_array_equal(after[..., 3], before[..., 3])
                np.testing.assert_array_equal(after[:69], before[:69])
                np.testing.assert_array_equal(after[128:], before[128:])
                sheet.paste(frame, art.tile_position(slot))

    output.mkdir(parents=True, exist_ok=True)
    atlas = output / "gym-walk-cleaned.png"
    sheet.save(atlas, optimize=True)
    index["cleanup_parent"] = PRIOR_INDEX_SHA256
    index["atlas_sha256"] = sha256(atlas.read_bytes()).hexdigest()
    index["rgba_sha256"] = [sha256(art.read_cell(sheet, slot).tobytes()).hexdigest()
                           for slot in range(index["cells"])]
    atlas.with_suffix(".json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
