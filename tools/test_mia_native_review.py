"""Artwork regression checks for the native pixel redraw and wardrobe proof."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from PIL import Image

from build_gba_body_review import GBA_FRAMES, HEIGHT, WIDTH, approved_atlas


ART = Path(__file__).resolve().parents[1] / "assets/reference/mia-baseline/anatomy-boards/drawn-2d"


class NativeReviewTests(unittest.TestCase):
    def test_all_84_slots_contain_new_native_pixel_cells(self):
        directory = ART / "atlas"
        manifest = json.loads((directory / "atlas-manifest.json").read_text())
        self.assertEqual([(r["clip"], r["step"]) for r in manifest["frames"]], list(GBA_FRAMES))
        with approved_atlas() as source, Image.open(directory / "mia-native-84.png") as actual:
            source = source.convert("RGBA")
            self.assertEqual(actual.mode, "RGBA")
            self.assertEqual(actual.size, source.size)
            for record in manifest["frames"]:
                x, y, width, height = record["cell_xywh"]
                self.assertEqual((width, height), (WIDTH, HEIGHT))
                box = (x, y, x + width, y + height)
                cell = actual.crop(box)
                original = source.crop(box)
                self.assertNotEqual(cell.tobytes(), original.tobytes())
                self.assertEqual(sha256(cell.tobytes()).hexdigest(), record["rgba_sha256"])
                alpha = cell.getchannel("A")
                self.assertEqual(set(alpha.tobytes()), {0, 255})
                if record["clip"] in ("idle", "down", "up", "left", "right") or record["clip"].startswith("talk"):
                    face = (0, 0, WIDTH, 43)
                    self.assertEqual(cell.crop(face).tobytes(), original.crop(face).tobytes())

    def test_dressed_proof_keeps_the_body_and_garment_independent(self):
        directory = ART / "atlas"
        with (
            Image.open(directory / "mia-native-84.png") as atlas,
            Image.open(directory / "mia-gym-outfit-layer.png") as garment,
            Image.open(directory / "mia-gym-dressed.png") as dressed,
        ):
            body = atlas.crop((0, 0, WIDTH, HEIGHT))
            self.assertEqual(garment.mode, "RGBA")
            self.assertEqual(set(garment.getchannel("A").tobytes()), {0, 255})
            self.assertNotEqual(body.tobytes(), dressed.tobytes())
            body.alpha_composite(garment)
            self.assertEqual(body.tobytes(), dressed.tobytes())

    def test_raised_pose_preview_matches_native_grid(self):
        with (
            Image.open(ART / "raised/raised-native.png") as pose,
            Image.open(ART / "raised/raised-enlarged.png") as zoom,
        ):
            self.assertEqual(pose.size, (WIDTH, HEIGHT))
            self.assertEqual(zoom.size, (WIDTH * 4, HEIGHT * 4))
            self.assertEqual(pose.resize(zoom.size, Image.Resampling.NEAREST).tobytes(), zoom.tobytes())


if __name__ == "__main__":
    unittest.main()
