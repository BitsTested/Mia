"""Keep MIA's front-facing left forearm on its original artwork."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import front_walk as front
import grounded_walk as art

PRIOR_INDEX_SHA256 = "3294c88ea1e145c21546ac24bd4eaefc7baae130b94338a8eb9126d29fa37884"


def steady_left_arm(pose, donor, bob):
    # MIA's left arm is at the right of the front-facing sprite. The
    # inside edge follows the sleeve/hip boundary. Keep the shoulder
    # root, neckline, and stride outside the replacement.
    inside = np.interp(art.Y, (86, 97, 103, 110, 117), (71, 71, 72, 73, 74))
    arm = (art.Y >= 86) & (art.Y < 122) & (art.X >= inside)
    original = np.asarray(pose)
    fixed = original.copy()
    # Copy integer rows so the wrist and cuff remain the original painted
    # pixels. The only translation is the existing whole-body bob.
    fixed[arm] = donor[art.Y[arm] - bob, art.X[arm]]
    np.testing.assert_array_equal(fixed[~arm], original[~arm])
    np.testing.assert_array_equal(fixed[arm], donor[art.Y[arm] - bob, art.X[arm]])
    return Image.fromarray(fixed)


def build(output):
    prior_atlas = art.approved.ASSET.with_name("gym-walk-cleaned.png")
    prior_index = prior_atlas.with_suffix(".json").read_bytes()
    art.check_digest(prior_index, PRIOR_INDEX_SHA256)
    index = json.loads(prior_index)
    art.check_digest(prior_atlas.read_bytes(), index["atlas_sha256"])

    donor = np.asarray(art.original_cells()["down"][0])
    with Image.open(prior_atlas) as source:
        sheet = source.copy()
        for phase, (kind, slot) in enumerate(index["clips"]["down"]["frames"]):
            assert kind == "addition"
            bob = front.STEP_BOB[phase % len(front.STEP_BOB)]
            pose = steady_left_arm(art.read_cell(source, slot), donor, bob)
            sheet.paste(pose, art.tile_position(slot))

    output.mkdir(parents=True, exist_ok=True)
    atlas = output / "gym-walk-steady-arm.png"
    sheet.save(atlas, optimize=True)
    index["steady_arm_parent"] = PRIOR_INDEX_SHA256
    index["atlas_sha256"] = sha256(atlas.read_bytes()).hexdigest()
    index["rgba_sha256"] = [sha256(art.read_cell(sheet, slot).tobytes()).hexdigest()
                           for slot in range(index["cells"])]
    atlas.with_suffix(".json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
