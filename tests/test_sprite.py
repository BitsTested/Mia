"""Asset and activity regressions usable without a display or a model."""
import base64
import struct
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mia_character import ACTIVITIES, CLIPS, COLUMNS, HEIGHT, ROWS, THINKING, WIDTH, sheet_path, shipped_outfits
from mia_sprite import ASSET, DIRECTIONS, WalkCycle, illustrated_atlas, illustrated_exercises
from mia_character import GBA_ASSET, GBA_SHA256, GBA_ROWS, GBA_INDEX, GBA_CLIPS, frame_source, automatic_activities, OUTFITS
from mia_character import GBA_RUNTIME_ASSET, GBA_RUNTIME_SHA256
from mia_character import EXERCISE_ASSET, EXERCISE_INDEX, EXERCISE_SHA256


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

    def test_verified_atlas_fragments_removed_without_other_pixel_changes(self):
        from mia_atlas_cleanup import clean_atlas, decode_indexed
        source = GBA_ASSET.read_bytes()
        cleaned, removed = clean_atlas(source, WIDTH, HEIGHT, list(GBA_INDEX.values()))
        expected = {
            33: (90,158,92,168,19), 37: (90,158,92,168,19),
            39: (20,152,24,166,44), 43: (20,152,24,166,44),
            53: (106,97,109,105,20), 54: (99,57,105,79,64),
            55: (99,57,105,79,64), 56: (106,97,109,105,20),
            62: (105,62,109,72,26), 63: (105,62,109,72,26),
        }
        self.assertEqual(removed, {n: bounds[4] for n,bounds in expected.items()})
        w,h,header,palette,alpha,before = decode_indexed(source)
        w2,h2,header2,palette2,alpha2,after = decode_indexed(cleaned)
        self.assertEqual((w,h,header,palette,alpha),(w2,h2,header2,palette2,alpha2))
        changes = {}
        for offset,(old,new) in enumerate(zip(before,after)):
            if old == new:
                continue
            x,y = offset % w,offset // w
            n = (y // HEIGHT)*COLUMNS + x // WIDTH
            self.assertIn(n,expected)
            l,t,r,b,_ = expected[n]
            self.assertTrue(l <= x % WIDTH < r and t <= y % HEIGHT < b)
            self.assertTrue(new < len(alpha) and alpha[new] == 0)
            changes[n] = changes.get(n,0)+1
        self.assertEqual(changes,removed)
        self.assertEqual(clean_atlas(cleaned, WIDTH, HEIGHT, list(GBA_INDEX.values())),
                         (cleaned, {}))

    def test_reconciled_atlas_requires_verified_bytes_and_keeps_clean_fallback(self):
        from mia_atlas_cleanup import clean_atlas
        candidate = GBA_RUNTIME_ASSET.read_bytes()
        self.assertEqual(hashlib.sha256(candidate).hexdigest(), GBA_RUNTIME_SHA256)
        self.assertEqual(illustrated_atlas(), candidate)
        fallback, _ = clean_atlas(GBA_ASSET.read_bytes(), WIDTH, HEIGHT, GBA_INDEX.values())
        with TemporaryDirectory() as folder:
            alternate = Path(folder) / "gym-runtime.png"
            with patch("mia_sprite.GBA_RUNTIME_ASSET", alternate):
                self.assertEqual(illustrated_atlas(), fallback)
                alternate.write_bytes(GBA_ASSET.read_bytes())
                self.assertEqual(illustrated_atlas(), fallback)
            with patch("mia_sprite.GBA_ASSET", alternate):
                alternate.write_bytes(b"corrupt")
                self.assertIsNone(illustrated_atlas())

    def test_exercise_atlas_is_verified_and_scoped_to_the_gym_exercises(self):
        data = EXERCISE_ASSET.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), EXERCISE_SHA256)
        self.assertEqual(illustrated_exercises(), data)
        for (clip, phase), position in EXERCISE_INDEX.items():
            self.assertEqual(frame_source("gym", clip, phase, exercises=True), ("gym-exercises", position))
            self.assertEqual(frame_source("business", clip, phase, exercises=True)[0], "business")
            self.assertNotEqual(frame_source("gym", clip, phase)[0], "gym-exercises")
        self.assertEqual(frame_source("gym", "jogging", 0, exercises=True)[0], "gym-gba")
        with TemporaryDirectory() as folder:
            alternate = Path(folder) / "gym-exercises.png"
            with patch("mia_sprite.EXERCISE_ASSET", alternate):
                self.assertIsNone(illustrated_exercises())
                alternate.write_bytes(b"corrupt")
                self.assertIsNone(illustrated_exercises())

    def test_all_illustrated_frames_have_one_connected_silhouette_and_clear_edges(self):
        from mia_atlas_cleanup import clean_atlas, decode_indexed
        cleaned, _ = clean_atlas(GBA_ASSET.read_bytes(), WIDTH, HEIGHT, list(GBA_INDEX.values()))
        w,h,header,palette,alpha,pixels = decode_indexed(cleaned)
        transparent = {i for i,a in enumerate(alpha) if a == 0}
        for (clip, index), n in GBA_INDEX.items():
            with self.subTest(clip=clip, index=index):
                x,y = n % COLUMNS * WIDTH, n // COLUMNS * HEIGHT
                solid = {j * WIDTH + i for j in range(HEIGHT) for i in range(WIDTH)
                         if pixels[(y+j)*w+x+i] not in transparent}
                self.assertTrue(solid)
                self.assertTrue(all(0 < p % WIDTH < WIDTH-1 and
                                    0 < p // WIDTH < HEIGHT-1 for p in solid),
                                "Illustrated frame touches atlas cell edge")
                pending = [solid.pop()]
                for p in pending:
                    px,py = p % WIDTH,p // WIDTH
                    for dy in (-1,0,1):
                        for dx in (-1,0,1):
                            if 0 <= px+dx < WIDTH and 0 <= py+dy < HEIGHT:
                                q = (py+dy)*WIDTH+px+dx
                                if q in solid:
                                    solid.remove(q)
                                    pending.append(q)
                self.assertFalse(solid, "Disconnected sprite fragment remains")

    def test_only_visually_eligible_thinking_clips_are_automatic(self):
        # The owner's rejection changes product eligibility, not the underlying
        # atlas contract: the previous integrity/routing tests remain intact.
        approved=automatic_activities("gym")
        self.assertEqual(approved,DIRECTIONS)
        for outfit in OUTFITS:
            for upgraded in (True,False):
                eligible=automatic_activities(outfit,upgraded)
                self.assertTrue(set(ACTIVITIES).isdisjoint(eligible))
                self.assertEqual(eligible, DIRECTIONS if outfit=="gym" and upgraded else ("idle",))
                for rejected in ACTIVITIES:
                    cycle=WalkCycle(lambda _, clip=rejected:clip,eligible)
                    self.assertEqual(cycle.start(),(eligible[0],0))
        for clip in approved:
            for i in range(CLIPS[clip]):
                self.assertEqual(frame_source("gym",clip,i)[0],"gym-gba")
        for clip in ACTIVITIES:
            self.assertIn(clip,CLIPS)  # Quarantine, not destructive asset removal.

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
