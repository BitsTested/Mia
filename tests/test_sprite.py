"""Asset and activity regressions usable without a display or a model."""
import base64
import struct
import unittest

from mia_character import ACTIVITIES, CLIPS, COLUMNS, HEIGHT, ROWS, THINKING, WIDTH, sheet_path, shipped_outfits
from mia_sprite import ASSET, DIRECTIONS, WalkCycle


class SpriteTests(unittest.TestCase):
    def test_activity_committed_until_reply(self):
        selected = ("left", "left", "left", "up", "right", "down", *ACTIVITIES, "cycling", "cycling")
        choices = iter(selected)
        calls = []
        def choose(options):
            self.assertEqual(options, THINKING)
            result = next(choices)
            calls.append(result)
            return result
        cycle = WalkCycle(choose, THINKING)
        for expected in selected:
            self.assertEqual(cycle.start(), (expected, 0))
            for frame in range(1, CLIPS[expected]):
                self.assertEqual(cycle.advance(), (expected, frame))
            self.assertEqual(cycle.advance(), (expected, 0))
            for _ in range(40):
                self.assertEqual(cycle.advance()[0], expected)
                self.assertEqual(cycle.start()[0], expected)
            self.assertEqual(cycle.stop(), ("down", 0))
            self.assertEqual(cycle.advance(), ("down", 0))
        self.assertEqual(calls, list(selected))
        self.assertTrue(all(direction in THINKING for direction in DIRECTIONS))

    def test_sprite_sheet_dimensions(self):
        data = base64.b64decode(ASSET.read_text().strip(), validate=True)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", data[16:24]), (96, 192))
        for outfit in shipped_outfits():
            with self.subTest(outfit=outfit), sheet_path(outfit).open("rb") as source:
                data = source.read(24)
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", data[16:]), (WIDTH * COLUMNS, HEIGHT * ROWS))


if __name__ == "__main__":
    unittest.main()
