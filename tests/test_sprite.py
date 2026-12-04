"""Asset and activity regressions usable without a display or a model."""
import base64
import struct
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mia_character import ACTIVITIES, CLIPS, COLUMNS, HEIGHT, ROWS, THINKING, WIDTH, sheet_path, shipped_outfits
from mia_sprite import ASSET, DIRECTIONS, WalkCycle, illustrated_cycling
from mia_character import GBA_ASSET, GBA_SHA256, GBA_ROWS, GBA_INDEX, GBA_CLIPS, frame_source, automatic_activities, OUTFITS
from mia_character import CYCLING_ASSET, CYCLING_SHA256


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

    def test_gba_pack_integrity_and_routing(self):
        data = GBA_ASSET.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), GBA_SHA256)
        self.assertEqual(struct.unpack(">II", data[16:24]), (WIDTH*COLUMNS, HEIGHT*GBA_ROWS))
        self.assertIn(b"tRNS", data, "Transparent palette missing")
        self.assertEqual(len(GBA_INDEX), 84)
        for clip in GBA_CLIPS:
            for i in range(CLIPS[clip]):
                self.assertEqual(frame_source("gym",clip,i), ("gym-gba", GBA_INDEX[clip,i]))
                self.assertEqual(frame_source("business",clip,i)[0], "business")
                self.assertEqual(frame_source("gym",clip,i,False)[0], "gym")
        for clip in ("cycling", "triceps", "private", "remove_outer"):
            self.assertEqual(frame_source("gym",clip,0)[0], "gym")

    def test_only_upgraded_activities_are_automatic(self):
        approved=automatic_activities("gym")
        self.assertIn("squats",approved)
        self.assertIn("stationary_cycling",approved)
        self.assertNotIn("triceps",approved)
        self.assertNotIn("cycling",approved)
        for clip in approved:
            for i in range(CLIPS[clip]):
                self.assertEqual(frame_source("gym",clip,i)[0],"gym-gba")
        for outfit in OUTFITS:
            if outfit!="gym":
                self.assertEqual(automatic_activities(outfit),DIRECTIONS)
        self.assertEqual(automatic_activities("gym",False),DIRECTIONS)
        cycle=WalkCycle(lambda _: "triceps",approved)
        self.assertEqual(cycle.start(),(approved[0],0))

    def test_preview_routes_only_verified_default_gym_bicycle_frames(self):
        data = CYCLING_ASSET.read_bytes()
        self.assertEqual(illustrated_cycling(), data)
        self.assertEqual(hashlib.sha256(data).hexdigest(), CYCLING_SHA256)
        self.assertEqual(struct.unpack(">II", data[16:24]), (WIDTH * CLIPS["cycling"], HEIGHT))
        for index in range(CLIPS["cycling"]):
            self.assertEqual(frame_source("gym", "cycling", index, cycling=True), ("gym-cycling", index))
            self.assertEqual(frame_source("gym", "cycling", index)[0], "gym")
            self.assertEqual(frame_source("gym-teal", "cycling", index, cycling=True)[0], "gym-teal")
        self.assertEqual(frame_source("gym", "jogging", 0, cycling=True)[0], "gym-gba")
        self.assertNotIn("cycling", automatic_activities("gym"))
        with TemporaryDirectory() as folder:
            art = Path(folder) / CYCLING_ASSET.name
            with patch("mia_sprite.CYCLING_ASSET", art):
                self.assertIsNone(illustrated_cycling())
                art.write_bytes(data[:-1])
                self.assertIsNone(illustrated_cycling())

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
