import struct
import tempfile
import unittest
from pathlib import Path
from mia_detail_art import DETAIL_SCALE, PNG_HEADER, detail_clip, portrait_divisor, scaling

class DetailArtTests(unittest.TestCase):
    def test_complete_native_clip_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            clip = root / "gym" / "idle"
            clip.mkdir(parents=True)
            for i in range(3):
                (clip / f"{i:02d}.png").write_bytes(PNG_HEADER + struct.pack(">II", 448, 704))
            self.assertEqual(detail_clip(root, "gym", "idle", 4, 112, 176), ())
            last = clip / "03.png"
            last.write_bytes(PNG_HEADER + struct.pack(">II", 112, 176))
            self.assertEqual(detail_clip(root, "gym", "idle", 4, 112, 176), ())
            last.write_bytes(PNG_HEADER + struct.pack(">II", 448, 704))
            self.assertEqual(len(detail_clip(root, "gym", "idle", 4, 112, 176)), 4)
            self.assertEqual(detail_clip(root, "business", "idle", 4, 112, 176), ())
            self.assertEqual(detail_clip(root, "..", "idle", 4, 112, 176), ())
            last.write_bytes(b"not a PNG")
            self.assertEqual(detail_clip(root, "gym", "idle", 4, 112, 176), ())

    def test_fractional_portrait_fit(self):
        self.assertEqual(portrait_divisor(400, 1000), (2, 1))
        self.assertEqual(portrait_divisor(280, 900), (3, 2))
        self.assertEqual(portrait_divisor(155, 800), (3, 4))
        self.assertEqual(portrait_divisor(120, 800), (1, 2))
        self.assertEqual(portrait_divisor(400, 400), (3, 4))
        for height in range(100, 500, 10):
            for width in (400, 760, 1280):
                f, r = portrait_divisor(height, width)
                self.assertLessEqual(176*f//r+12, height)
                self.assertLessEqual(112*f//r+12, width*0.30)

    def test_legacy_and_native_scale_keep_same_display_size(self):
        self.assertEqual(scaling(4), (1, 4))
        self.assertEqual(scaling(-2), (2, 1))
        self.assertEqual(scaling(-2, DETAIL_SCALE), (1, 2))
        for target in ((2,1),(3,2),(1,1),(3,4),(1,2),(1,3),(1,4)):
            for source in (1, DETAIL_SCALE):
                z, sub = scaling(target, source)
                self.assertEqual(z*source*target[1], sub*target[0])

if __name__ == "__main__":
    unittest.main()
