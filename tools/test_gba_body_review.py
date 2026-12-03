"""Verify the reference atlas from its approved frame order and color source."""

from collections import Counter
import json
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from build_gba_body_review import approved_atlas, frame_rectangle, GBA_FRAMES, HEIGHT, WIDTH


ART = Path(__file__).resolve().parents[1] / "assets/reference/mia-baseline/anatomy-boards/body-atlas"


def cell(sheet, index):
    x, y, width, height = frame_rectangle(index)
    return sheet.crop((x, y, x + width, y + height))


class BodyReviewTests(unittest.TestCase):
    def test_all_84_registered_cells_and_equipment_slots(self):
        manifest = json.loads((ART / "atlas-manifest.json").read_text())
        self.assertEqual([(frame["clip"], frame["step"]) for frame in manifest["frames"]], list(GBA_FRAMES))
        self.assertEqual(len(manifest["poses"]), 41)
        with Image.open(ART / "body-84.png") as bodies, Image.open(ART / "equipment-84.png") as gear:
            self.assertEqual(bodies.size, (WIDTH * 8, HEIGHT * 11))
            self.assertEqual(bodies.size, gear.size)
            equipment_clips = Counter()
            for frame in manifest["frames"]:
                index = frame["index"]
                bounds = cell(bodies, index).getchannel("A").getbbox()
                self.assertEqual(list(bounds), frame["body_bounds_xyxy"])
                self.assertGreaterEqual(min(bounds[0], bounds[1], WIDTH - bounds[2], HEIGHT - bounds[3]), 1)
                if cell(gear, index).getchannel("A").getbbox():
                    equipment_clips[frame["clip"]] += 1
            self.assertEqual(equipment_clips, {clip: 8 for clip in (
                "curls", "squats", "stationary_cycling", "lateral_raises")})

    def test_native_body_colors_remain_in_the_approved_palette(self):
        with approved_atlas() as source, Image.open(ART / "body-84.png") as rendered:
            approved = np.asarray(source.convert("RGBA"))
            art = np.asarray(rendered)
            opaque = art[:, :, 3] > 0
            palette = set(map(tuple, approved[approved[:, :, 3] > 0, :3]))
            self.assertEqual(set(np.unique(art[:, :, 3])), {0, 255})
            self.assertLessEqual(set(map(tuple, art[opaque, :3])), palette)

    def test_each_speaking_gesture_has_four_existing_mouth_shapes(self):
        with Image.open(ART / "body-84.png") as bodies:
            for gesture in range(4):
                mouths = [cell(bodies, 4 + mouth * 4 + gesture) for mouth in range(4)]
                self.assertEqual(len({frame.tobytes() for frame in mouths}), 4)
                self.assertEqual(len({frame.crop((0, 91, WIDTH, HEIGHT)).tobytes() for frame in mouths}), 1)


if __name__ == "__main__":
    unittest.main()
