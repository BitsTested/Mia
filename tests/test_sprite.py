"""Asset and activity regressions usable without a display or a model."""
import base64
import struct
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mia_character import ACTIVITIES, CLIPS, COLUMNS, HEIGHT, ROWS, THINKING, WIDTH, sheet_path, shipped_outfits
from mia_sprite import ASSET, DIRECTIONS, WalkCycle, verified_illustration
from mia_character import GBA_ASSET, GBA_SHA256, GBA_ROWS, GBA_INDEX, GBA_CLIPS, frame_source, automatic_activities, OUTFITS
from mia_character import EXERCISE_ASSET, EXERCISE_SHA256, EXERCISE_CLIPS, EXERCISE_INDEX, GBA_RUNTIME_ASSET, GBA_RUNTIME_SHA256
from mia_character import (APPROVED_EXERCISES, GBA_REGISTERED_ASSET, GBA_REGISTERED_ROWS,
                           GBA_REGISTERED_SHA256, EXERCISE_REVIEW_ASSET, EXERCISE_REVIEW_SHA256,
                           QUARANTINED_ACTIVITIES, REGISTERED_CLIPS)


class SpriteTests(unittest.TestCase):
    def test_approved_side_pack_integrity_and_routing(self):
        from mia_character import SIDE_INDEX, SIDE_SHA256, SIDE_COLUMNS, approved_side_data
        from mia_sprite import CharacterArt
        from mia_avatar_context import completed_activity
        from unittest.mock import patch
        data = approved_side_data()
        self.assertIsNotNone(data)
        self.assertEqual(hashlib.sha256(data).hexdigest(), SIDE_SHA256)
        self.assertEqual(struct.unpack(">II", data[16:24]), (1344, 352))
        self.assertEqual(len(SIDE_INDEX), 24)
        art = CharacterArt.__new__(CharacterArt)
        art.side_available = art.gba_runtime_available = art.gba_available = True
        art.arm_available = art.review_exercises = False
        art.exercise_data = None
        for row, clip in enumerate(("left", "right")):
            for i in range(12):
                self.assertEqual(art.source_for_frame("gym", clip, i),
                                 ("gym-side-approved", row * SIDE_COLUMNS + i))
            self.assertEqual(completed_activity({"clip":clip,"outfit":"gym",
                "artwork":"gym-side-approved","cycles":1})["clip"], clip)
        for bad in (-1, 12, 99):
            self.assertEqual(art.source_for_frame("gym", "left", bad),
                             art.source_for_frame("gym", "idle", 0))
        art.side_available = False
        self.assertEqual(art.activities("gym"), ("down", "up"))
        self.assertEqual(art.source_for_frame("gym", "right", 0),
                         art.source_for_frame("gym", "idle", 0))
        with patch("pathlib.Path.read_bytes", return_value=b"invalid"):
            self.assertIsNone(approved_side_data())

    def test_registered_walks_wrap_and_alternate_after_interruption(self):
        for clip in DIRECTIONS:
            cycle = WalkCycle(lambda _: clip, registered=True)
            length = REGISTERED_CLIPS[clip]
            self.assertEqual(length, 12)
            self.assertEqual(cycle.start(), (clip, 0))
            self.assertEqual(cycle.advance(), (clip, 1))
            cycle.stop()
            start = length // 2
            self.assertEqual(cycle.start(), (clip, start))
            self.assertEqual([cycle.advance() for _ in range(length)],
                             [(clip, (start + step) % length) for step in range(1, length + 1)])
            cycle.stop()
            self.assertEqual(cycle.start(), (clip, 0))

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

    def test_all_rejected_exercises_are_quarantined(self):
        self.assertEqual(APPROVED_EXERCISES, ("squats", "cycling"))
        self.assertEqual(QUARANTINED_ACTIVITIES, frozenset(("jogging","stationary_cycling")))
        for outfit in OUTFITS:
            for upgraded in (True,False):
                expected=DIRECTIONS if outfit=="gym" and upgraded else ("idle",)
                self.assertEqual(automatic_activities(outfit, upgraded), expected)
                if outfit == "gym" and upgraded:
                    expected += APPROVED_EXERCISES
                approved = automatic_activities(outfit, upgraded, verified_exercises=True)
                self.assertEqual(approved, expected)
                self.assertFalse(set(approved)&QUARANTINED_ACTIVITIES)
                for rejected in QUARANTINED_ACTIVITIES:
                    cycle=WalkCycle(lambda _, clip=rejected: clip,approved)
                    self.assertEqual(cycle.start(),(approved[0],0))
                    for _ in range(20):
                        self.assertIn(cycle.advance()[0],approved)
                    self.assertEqual(cycle.stop(),("down",0))
        for clip in automatic_activities("gym"):
            for i in range(CLIPS[clip]):
                self.assertEqual(frame_source("gym",clip,i)[0],"gym-gba")

    def test_approved_arm_pack_integrity_and_selection(self):
        from mia_character import (ARM_ASSET, ARM_INDEX, ARM_SHA256, APPROVED_ARM_CLIPS,
                                   approved_arm_data, QUARANTINED_ACTIVITIES)
        from unittest.mock import patch
        data = approved_arm_data()
        self.assertIsNotNone(data)
        self.assertEqual(hashlib.sha256(data).hexdigest(), ARM_SHA256)
        self.assertEqual(struct.unpack(">II", data[16:24]), (896,528))
        self.assertEqual(data[25],6)
        self.assertEqual(len(ARM_INDEX),24)
        allowed = automatic_activities("gym",True,True)
        self.assertEqual(allowed,(*DIRECTIONS,*APPROVED_ARM_CLIPS))
        self.assertFalse(set(allowed)&QUARANTINED_ACTIVITIES)
        for clip in APPROVED_ARM_CLIPS:
            for i in range(CLIPS[clip]):
                self.assertEqual(frame_source("gym",clip,i,True,True),("gym-arm-approved",ARM_INDEX[clip,i]))
                self.assertNotEqual(frame_source("business",clip,i,True,True)[0],"gym-arm-approved")
        with patch("pathlib.Path.read_bytes",return_value=b"invalid"):
            self.assertIsNone(approved_arm_data())
        self.assertEqual(automatic_activities("gym",True,False),DIRECTIONS)
        self.assertEqual(automatic_activities("business",True,True),("idle",))

    def test_reviewed_atlas_integrity_and_gym_exercise_routing(self):
        for path, digest, rows in ((EXERCISE_ASSET, EXERCISE_SHA256, 6),
                                    (EXERCISE_REVIEW_ASSET, EXERCISE_REVIEW_SHA256, 6),
                                    (GBA_REGISTERED_ASSET, GBA_REGISTERED_SHA256, GBA_REGISTERED_ROWS),
                                    (GBA_RUNTIME_ASSET, GBA_RUNTIME_SHA256, GBA_ROWS)):
            data = path.read_bytes()
            self.assertEqual(verified_illustration(path, digest), data)
            self.assertEqual(struct.unpack(">II", data[16:24]), (WIDTH * COLUMNS, HEIGHT * rows))
        for clip in EXERCISE_CLIPS:
            for index in range(CLIPS[clip]):
                self.assertEqual(frame_source("gym", clip, index, exercises=True),
                                 ("gym-exercises", EXERCISE_INDEX[clip, index]))
                self.assertEqual(frame_source("gym-teal", clip, index, exercises=True)[0], "gym-teal")
        self.assertEqual(frame_source("gym", "cycling", 0)[0], "gym")
        self.assertEqual(frame_source("gym", "jogging", 0, exercises=True)[0], "gym-gba")
        with TemporaryDirectory() as folder:
            art = Path(folder) / EXERCISE_ASSET.name
            self.assertIsNone(verified_illustration(art, EXERCISE_SHA256))
            art.write_bytes(EXERCISE_ASSET.read_bytes()[:-1])
            self.assertIsNone(verified_illustration(art, EXERCISE_SHA256))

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
