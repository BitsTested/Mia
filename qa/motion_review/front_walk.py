"""Build the front-only walking revision with a shared footfall and body phase."""

from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import label, map_coordinates

from grounded_walk import (
    GRID,
    HEIGHT,
    SIZE,
    WIDTH,
    X,
    Y,
    approved,
    as_image,
    check_digest,
    multiply_alpha,
    original_cells,
    read_cell,
    smoothstep,
    tile_position,
)

BASE_INDEX_SHA256 = "eee4aae46350208b525b16b7e6e3b1ca77c040cab3cab87abc919c9b96605626"
BODICE = (46, 73, 70, 92)
# Each half-cycle starts on contact, drops under load, rises at midstance,
# then returns toward contact. Positive canvas y is downward.
STEP_BOB = (0, 1, 1, 0, -1, -1, -1, 0, 0, 0)
SHADE_JOIN_DEPTH = 14


def shift_y(image, displacement):
    """Sample one pose, moving only along its vertical axis."""
    rows = Y - displacement
    coords = np.stack((rows, X))
    premultiplied = multiply_alpha(image)
    shifted = np.stack(
        [map_coordinates(channel, coords, order=1, mode="constant")
         for channel in premultiplied.transpose(2, 0, 1)],
        axis=-1,
    )
    return as_image(shifted)


def arm_displacement(phase):
    # Trace along the inside of the original sleeves and wrist cuffs.
    # The vertical shoulder counter-motion is confined to the outside
    # of the approved neckline and the forearm motion tapers at the hand.
    rows = (74, 79, 85, 91, 98, 105, 112, 119)
    inside_left = np.interp(Y, rows, (45, 45, 43, 41, 40, 39, 37, 36))
    inside_right = np.interp(Y, rows, (70, 70, 71, 71, 72, 73, 75, 75))
    left_arm = smoothstep((inside_left - X) / 3)
    right_arm = smoothstep((X - inside_right) / 3)
    opposite = (left_arm - right_arm) * math.cos(2 * math.pi * phase)

    shoulder = smoothstep((Y - 74) / 7) * (1 - smoothstep((Y - 85) / 8))
    forearm = smoothstep((Y - 75) / 35) * (1 - smoothstep((Y - 113) / 9))
    return opposite * (0.60 * shoulder - 4.2 * forearm)


def upper_pose(approved_front, phase, bob):
    return shift_y(approved_front, bob + arm_displacement(phase))


def outline(row):
    visible = np.flatnonzero(row[:, 3] > 90)
    return np.array([visible[0], visible[-1]], dtype=float) if len(visible) > 1 else None


def fit_row(row, original_span, new_span):
    scale = (original_span[1] - original_span[0]) / (new_span[1] - new_span[0])
    x = X[0]
    positions = original_span[0] + (x - new_span[0]) * scale
    premultiplied = row.astype(float)
    premultiplied[:, :3] *= premultiplied[:, 3:] / 255
    fitted = np.stack([np.interp(positions, x, values) for values in premultiplied.T], axis=1)
    alpha = fitted[:, 3:]
    fitted[:, :3] = np.divide(fitted[:, :3] * 255, alpha,
                             out=np.zeros_like(fitted[:, :3]), where=alpha > 0)
    return fitted


def attach_legs(upper, legs, bob):
    """Join the thighs under the costume and carry the root to the planted feet."""
    # The hips use the same offset as the chest, tapering through the legs.
    # Pixels at and below the shoes retain the original contact positions.
    displacement = bob * (1 - smoothstep((Y - 120) / 25))
    frame = np.array(shift_y(legs, displacement))
    painted_upper = np.asarray(upper)
    seam = 119 + bob
    frame[:seam + 1] = painted_upper[:seam + 1]

    # Interpolate the width of the whole joined silhouette. Splitting
    # scanlines at the body midline created an artificial edge at the knees.
    for y in range(seam + 1, seam + SHADE_JOIN_DEPTH):
        original = painted_upper[y]
        stride = frame[y]
        original_span = outline(original)
        stride_span = outline(stride)
        if original_span is None or stride_span is None:
            continue
        weight = float(smoothstep((y - seam) / SHADE_JOIN_DEPTH))
        joined_span = original_span * (1 - weight) + stride_span * weight
        fitted_original = fit_row(original, original_span, joined_span)
        joined = fit_row(stride, stride_span, joined_span)

        # Only blend shading inside the shared shape. Exactly one contour
        # owns each row, including the gap between the legs.
        solid = (fitted_original[:, 3] > 128) & (joined[:, 3] > 128)
        joined[solid, :3] = fitted_original[solid, :3] * (1 - weight) + joined[solid, :3] * weight
        if weight < 0.5:
            joined[~solid, :3] = fitted_original[~solid, :3]
            joined[:, 3] = fitted_original[:, 3]
        frame[y] = np.rint(joined).clip(0, 255).astype(np.uint8)

    return Image.fromarray(frame)


def opposite_legs(pose):
    """Reuse the measured first-step silhouette for the opposite step."""
    frame = Image.new("RGBA", SIZE)
    leg_top = 117
    legs = pose.crop((0, leg_top, WIDTH, HEIGHT)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    frame.paste(legs, (0, leg_top))
    return frame


def verify_pose(frame, donor, legs, bob):
    left, top, right, bottom = BODICE
    assert frame.crop((left, top + bob, right, bottom + bob)).tobytes() == donor.crop(BODICE).tobytes()
    # Compare the complete boot band in position. Transparent RGB is arbitrary.
    final_shoes = np.asarray(frame)[149:]
    original_shoes = np.asarray(legs)[149:]
    np.testing.assert_array_equal(final_shoes[..., 3], original_shoes[..., 3])
    visible = final_shoes[..., 3] > 0
    np.testing.assert_array_equal(final_shoes[visible], original_shoes[visible])

    components, _ = label(np.asarray(frame)[..., 3] > 126, np.ones((3, 3), dtype=int))
    sizes = np.bincount(components.ravel())[1:]
    assert len(sizes) and np.count_nonzero(sizes > 9) == 1


def revised_front(first_step):
    donor = original_cells()["down"][0]
    feet = first_step + [opposite_legs(pose) for pose in first_step]
    frames = []
    for index, legs in enumerate(feet):
        phase = index / len(feet)
        bob = STEP_BOB[index % len(STEP_BOB)]
        upper = upper_pose(donor, phase, bob)
        frame = attach_legs(upper, legs, bob)
        verify_pose(frame, donor, legs, bob)
        frames.append(frame)
    return frames


def build(output):
    prior_atlas = approved.ASSET.with_name("gym-walk-grounded.png")
    prior_index = prior_atlas.with_suffix(".json").read_bytes()
    check_digest(prior_index, BASE_INDEX_SHA256)
    index = json.loads(prior_index)
    check_digest(prior_atlas.read_bytes(), index["atlas_sha256"])

    with Image.open(prior_atlas) as source:
        cells = [read_cell(source, slot) for slot in range(index["cells"])]
        clip = index["clips"]["down"]["frames"]
        assert len(clip) == 2 * len(STEP_BOB)
        first_step = [cells[slot] for _, slot in clip[:len(STEP_BOB)]]
        for (kind, slot), frame in zip(clip, revised_front(first_step), strict=True):
            assert kind == "addition"
            cells[slot] = frame

        sheet = source.copy()
        for kind, slot in clip:
            assert kind == "addition"
            sheet.paste(cells[slot], tile_position(slot))

    output.mkdir(parents=True, exist_ok=True)
    atlas = output / "gym-walk-front.png"
    sheet.save(atlas, optimize=True)
    index["atlas_sha256"] = sha256(atlas.read_bytes()).hexdigest()
    index["rgba_sha256"] = [sha256(cell.tobytes()).hexdigest() for cell in cells]
    assert len(set(index["rgba_sha256"])) == len(cells)
    index["front_motion"] = {"grounded_index_sha256": BASE_INDEX_SHA256, "bob_per_step_px": STEP_BOB}
    atlas.with_suffix(".json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
