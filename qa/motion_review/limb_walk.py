"""Correct the arm layers and front leg tracking in the existing walking preview."""

from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import label, map_coordinates

import grounded_walk as art

PRIOR_INDEX_SHA256 = "4b89e3c0a7a122ebf1af806d48bfcd6fb7ffbc72ccd11f453370967799f396fd"
CHEST_END_Y = 117

# Each entry traces only the painted near arm from shoulder to hand.
# At the wrist the trace follows the cuff. The final rows stop above the
# adjacent thigh even where the skin tones would pass a color-only mask.
ARM_TRACES = {
    "left": {
        "slot": 7,
        "shoulder": (59, 79),
        "wrist": (69, 108),
        "anchor": (59, 79),
        "rows": (73, 77, 83, 89, 95, 101, 106, 110, 114, 118, 121),
        "inner": (55, 54, 54, 58, 61, 62, 64, 65, 65, 64, 68),
        "outer": (62, 66, 68, 69, 70, 72, 72, 73, 75, 75, 72),
        "end": 121,
    },
    "right": {
        "slot": 0,
        "shoulder": (59, 79),
        "wrist": (56, 107),
        "anchor": (50, 79),
        "rows": (73, 77, 82, 87, 92, 98, 103, 107, 110, 113, 115),
        "inner": (56, 53, 52, 51, 51, 50, 51, 52, 53, 53, 55),
        "outer": (63, 65, 66, 62, 60, 61, 61, 61, 63, 63, 60),
        "end": 115,
    },
}


def sample(image, rows, columns):
    source = art.multiply_alpha(image)
    coords = np.stack((rows, columns))
    values = np.stack(
        [map_coordinates(channel, coords, order=1, mode="constant")
         for channel in source.transpose(2, 0, 1)],
        axis=-1,
    )
    return art.as_image(values)


def trace_arm(direction):
    trace = ARM_TRACES[direction]
    donor = np.array(art.original_cells()[direction][trace["slot"]])
    low = np.interp(art.Y, trace["rows"], trace["inner"])
    high = np.interp(art.Y, trace["rows"], trace["outer"])
    matte = (
        (art.X >= low) & (art.X <= high)
        & (art.Y >= trace["rows"][0]) & (art.Y <= trace["end"])
    )

    # Keep skin and the dark bracelet in the traced silhouette. Purple
    # leotard and brown hair do not belong to a moving arm layer.
    red, green, blue, _ = donor.astype(int).transpose(2, 0, 1)
    skin = (red - blue > 30) & (green > blue)
    cuff = (art.Y >= 103) & (art.Y <= 111) & (red < 86) & (blue <= red + 4)
    donor[..., 3] *= matte & (skin | cuff)
    shoulder = np.array(trace["shoulder"], dtype=float)
    wrist = np.array(trace["wrist"], dtype=float)
    axis = wrist - shoulder
    neutral = math.atan2(axis[0], axis[1])
    if direction == "left":
        return Image.fromarray(donor), shoulder, neutral

    # The neutral right-hand drawing overlaps a thigh. Take the complete
    # hand from the approved extended pose, where its outline is free.
    donor[110:, :, 3] = 0
    extended = art.original_cells()["right"][7]
    hand = art.masked(extended, [(64, 100), (69, 101), (76, 102), (79, 108),
                                 (76, 113), (70, 114), (67, 112), (66, 106), (63, 104)])
    arm = Image.fromarray(donor)
    arm.alpha_composite(place_arm(hand, np.array([66, 104]), wrist, math.radians(54), 0.95))
    return arm, shoulder, neutral


def place_arm(image, pivot, anchor, angle, scale=1):
    if scale == 1:
        return art.transform_sprite(image, pivot, anchor, angle)
    c, s = math.cos(angle), math.sin(angle)
    original = ((art.GRID - anchor) @ np.array([[c, -s], [s, c]])) / scale + pivot
    return sample(image, original[..., 1], original[..., 0])


def right_far_arm():
    # Only the exposed far forearm in this approved pose is available.
    # It is already drawn at the correct smaller scale. Reusing the near
    # arm here would duplicate a full shoulder and the neighboring torso.
    donor = art.original_cells()["right"][0]
    arm = art.masked(donor, [(71, 94), (73, 96), (74, 103), (75, 107),
                             (77, 110), (78, 114), (75, 116), (73, 112),
                             (72, 110), (71, 102)])
    pixels = np.array(arm)
    red, green, blue, _ = pixels.astype(int).transpose(2, 0, 1)
    skin = (red - blue > 32) & (green > blue)
    cuff = (art.Y >= 104) & (art.Y <= 109) & (red < 86) & (blue <= red + 4)
    pixels[..., 3] *= skin | cuff
    return Image.fromarray(pixels)


def behind_body(arm, body):
    # Resolve depth against the body silhouette before compositing.
    # Preserve contact at its outline, where the far limb becomes visible.
    shape = np.array(arm)
    covered = np.asarray(body)[..., 3] >= 160
    shape[..., 3][covered] = 0
    back = Image.fromarray(shape)
    back.alpha_composite(body)
    return back


def side_cycle(direction, *, torso_art=art.side_body, arm_painter=place_arm):
    arm, pivot, neutral = trace_arm(direction)
    far = np.array(arm)
    far[..., :3] = np.rint(far[..., :3] * 0.83).astype(np.uint8)
    far = Image.fromarray(far)
    if direction == "right":
        far = right_far_arm()
    torso = torso_art(direction)
    anchor = np.array(ARM_TRACES[direction]["anchor"], dtype=float)
    facing = -1 if direction == "left" else 1
    stride = []
    wrist_positions = []

    for i in range(art.FRAME_COUNT):
        phase = i / art.FRAME_COUNT
        bob = round(1.1 * math.cos(4 * math.pi * (phase + 0.03)))
        body_pivot = anchor + (0, bob)
        near_hip = np.array(art.DATA[direction]["anchor"], dtype=float) + (-1, bob)
        far_hip = near_hip + (2, 0)

        # At heel contact the near hand is behind its shoulder and the far
        # hand is forward. Center each swing on the corrected vertical arm
        # rather than on the donor's baked-in forward or backward pose.
        swing = math.cos(2 * math.pi * (phase + 0.035))
        if direction == "left":
            near_turn = neutral + math.radians(12.5 - 27.5 * swing)
            far_turn = neutral + math.radians(7 + 19 * swing)
            background = arm_painter(far, pivot, body_pivot + (-6, 1), far_turn, 0.88)
        else:
            near_turn = neutral + math.radians(15) * swing
            background = arm_painter(far, np.array([62, 82]), body_pivot + (5, 3),
                                     math.radians(19 - 15 * swing))
            # The right profile hides the far forearm behind the chest
            # and abdomen. Expose only the cuff/hand at the hip. A thin
            # separate strip along the torso reads as a second arm.
            hidden_forearm = np.array(background)
            hidden_forearm[:108 + bob, :, 3] = 0
            background = Image.fromarray(hidden_forearm)
        foreground = arm_painter(arm, pivot, body_pivot, near_turn)
        pose = Image.new("RGBA", art.SIZE)
        pose.alpha_composite(art.build_leg(direction, "far", (phase + 0.5) % 1, far_hip))
        pose.alpha_composite(art.build_leg(direction, "near", phase, near_hip))
        pose.alpha_composite(torso, (0, bob))
        pose.alpha_composite(foreground)
        pose = behind_body(background, pose)

        registered = Image.new("RGBA", art.SIZE)
        registered.paste(pose, (art.SIDE_REGISTRATION_X[direction], 0))
        stride.append(registered)
        wrist = np.array(ARM_TRACES[direction]["wrist"]) - pivot
        c, s = math.cos(near_turn), math.sin(near_turn)
        wrist_positions.append(body_pivot + (c * wrist[0] - s * wrist[1], s * wrist[0] + c * wrist[1]))
    rear, forward = wrist_positions[0], wrist_positions[10]
    assert facing * (forward[0] - rear[0]) > 12
    if direction == "left":
        # Make the wrist pass the front edge of the leotard and rise on
        # the forward arc. A balanced phase alone would miss this defect.
        assert forward[0] <= 42 and forward[1] + 4 < rear[1]
    return stride


def column_center(mask, lane, fallback):
    _, x = np.nonzero(mask & lane)
    return float(x.mean()) if len(x) else fallback


def align_front_legs(frame):
    # Keep the actual painted legs and boots. Correct lateral tracking in
    # the two projected leg lanes, below the hands. Only x changes.
    rgba = np.asarray(frame, dtype=int)
    red, green, blue, alpha = rgba.transpose(2, 0, 1)
    skin = (alpha > 120) & (red - blue > 40) & (art.Y >= 131) & (art.Y <= 137)
    boot = (alpha > 120) & (blue >= red - 37) & (blue > 118) & (art.Y >= 143)
    lane_weight = art.smoothstep((art.X - 53) / 6)
    columns = art.X.astype(float).copy()
    for lane, blend, center in (
        (art.X < 56, 1 - lane_weight, 49.25),
        (art.X >= 56, lane_weight, 64.00),
    ):
        knee = np.clip(center - column_center(skin, lane, center), -2, 2)
        ankle = np.clip(center - column_center(boot, lane, center), -2.75, 2.75)
        root = art.smoothstep((art.Y - CHEST_END_Y) / 16)
        passing = art.smoothstep((art.Y - 133) / 16)
        columns -= blend * root * (knee * (1 - passing) + ankle * passing)

    adjusted = np.array(sample(frame, art.Y, columns))
    adjusted[:CHEST_END_Y] = rgba[:CHEST_END_Y]
    np.testing.assert_array_equal(adjusted[:CHEST_END_Y], rgba[:CHEST_END_Y])
    return Image.fromarray(adjusted)


def check_silhouette(frame):
    components, _ = label(np.asarray(frame)[..., 3] > 130, np.ones((3, 3), dtype=int))
    sizes = np.bincount(components.ravel())[1:]
    assert np.count_nonzero(sizes > 9) == 1


def build(output):
    prior_atlas = art.approved.ASSET.with_name("gym-walk-front.png")
    prior_index = prior_atlas.with_suffix(".json").read_bytes()
    art.check_digest(prior_index, PRIOR_INDEX_SHA256)
    index = json.loads(prior_index)
    art.check_digest(prior_atlas.read_bytes(), index["atlas_sha256"])

    with Image.open(prior_atlas) as source:
        sheet = source.copy()
        clips = index["clips"]
        front_frames = [
            align_front_legs(art.read_cell(source, slot)) for _, slot in clips["down"]["frames"]
        ]
        for direction, frames in (
            ("down", front_frames),
            ("left", side_cycle("left")),
            ("right", side_cycle("right")),
        ):
            for (kind, slot), frame in zip(clips[direction]["frames"], frames, strict=True):
                assert kind == "addition"
                check_silhouette(frame)
                sheet.paste(frame, art.tile_position(slot))

    output.mkdir(parents=True, exist_ok=True)
    bundle = output / "gym-walk-limbs.png"
    sheet.save(bundle, optimize=True)
    index["limb_revision_parent"] = PRIOR_INDEX_SHA256
    index["atlas_sha256"] = sha256(bundle.read_bytes()).hexdigest()
    index["rgba_sha256"] = [
        sha256(art.read_cell(sheet, slot).tobytes()).hexdigest() for slot in range(index["cells"])
    ]
    assert len(set(index["rgba_sha256"])) == index["cells"]
    bundle.with_suffix(".json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
