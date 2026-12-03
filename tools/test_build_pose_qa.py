"""Offline checks for common-scale pose sprites."""

import unittest

from PIL import Image, ImageDraw

from build_pose_qa import CELL, content_box, make_pixel_frames


class PosePixelTests(unittest.TestCase):
    def test_scale_matches_across_pose_renders(self):
        small = Image.new("RGBA", (200, 200))
        large = Image.new("RGBA", (400, 400))
        ImageDraw.Draw(small).rectangle((35, 45, 104, 144), fill="#a87253")
        ImageDraw.Draw(large).rectangle((70, 90, 209, 289), fill="#a87253")
        cells = make_pixel_frames({"standing": [small], "seated": [large]},
                                  {"standing": 1, "seated": 2})
        footprints = []
        for stack in cells.values():
            sprite = stack[0]
            self.assertEqual(sprite.size, CELL)
            self.assertEqual(set(sprite.getchannel("A").tobytes()), {0, 255})
            left, top, right, bottom = content_box(stack)
            footprints.append((right - left, bottom - top))
        self.assertEqual(footprints[0], footprints[1])

    def test_equal_scale_displacements_survive_the_motion_bake(self):
        frames = []
        for x in (40, 47):
            frame = Image.new("RGBA", (180, 180))
            ImageDraw.Draw(frame).rectangle((x, 40, x + 66, 139), fill="#84573e")
            frames.append(frame)
        sprites = make_pixel_frames({"standing": frames}, {"standing": 1})["standing"]
        lhs, rhs = (content_box([sprite]) for sprite in sprites)
        self.assertLess(lhs[0], rhs[0])
        self.assertEqual(lhs[3], rhs[3])


if __name__ == "__main__":
    unittest.main()
