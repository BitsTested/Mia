"""Artwork regressions requiring Pillow on the authoring or QA machine."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image, ImageDraw

from mia_character import (CLIPS, DIRECTIONS, EXERCISE_ASSET, EXERCISE_INDEX,
                           GBA_FRAMES, GBA_INDEX, GBA_RUNTIME_ASSET, HEIGHT, WIDTH)
from mia_detail_art import approved_clips, approved_strips
from tools.build_runtime_sprites import approved_frames, build_atlas, rectangle
from tools.build_runtime_exercises import build_atlas as build_exercise_atlas
from tools.pack_runtime_art import stage


class RuntimeSprites(TestCase):
    def test_rebuild_and_preserve_every_non_motion_cell(self):
        source, _ = approved_frames()
        rebuilt, removed = build_atlas()
        self.assertEqual((len(removed), sum(removed.values())), (10, 346))
        with Image.open(GBA_RUNTIME_ASSET) as runtime:
            self.assertEqual(rebuilt.tobytes(), runtime.tobytes())
        for index, (clip, phase) in enumerate(GBA_FRAMES):
            with self.subTest(clip=clip, phase=phase):
                cell = rebuilt.crop(rectangle(index))
                alpha = cell.getchannel("A")
                left, top, right, bottom = alpha.getbbox()
                self.assertTrue(0 < left < right < WIDTH and 0 < top < bottom < HEIGHT)
                solid = {i for i, pixel in enumerate(alpha.tobytes()) if pixel}
                # Include diagonal connections in the silhouette.
                visited = [solid.pop()]
                for i in visited:
                    x, y = i % WIDTH, i // WIDTH
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            neighbor = (y + dy) * WIDTH + x + dx
                            if neighbor in solid:
                                solid.remove(neighbor)
                                visited.append(neighbor)
                self.assertFalse(solid, "Disconnected pixels in the runtime cell")
                if clip not in (*DIRECTIONS, "jogging"):
                    self.assertEqual(cell.tobytes(), source.crop(rectangle(index)).tobytes())

    def test_profile_reach_separates_the_raised_shoe_from_the_supporting_leg(self):
        with Image.open(GBA_RUNTIME_ASSET) as runtime:
            for direction in ("left", "right"):
                alpha = runtime.crop(rectangle(GBA_INDEX[direction, 5])).getchannel("A")
                for y in (151, 155):
                    with self.subTest(direction=direction, row=y):
                        ink = [x for x in range(WIDTH) if alpha.getpixel((x, y))]
                        gap = max((right - left - 1 for left, right in zip(ink, ink[1:])), default=0)
                        self.assertGreaterEqual(gap, 8)

    def test_jog_flight_and_alternating_support(self):
        with Image.open(GBA_RUNTIME_ASSET) as runtime:
            frames = [runtime.crop(rectangle(GBA_INDEX["jogging", i])).getchannel("A")
                      for i in range(CLIPS["jogging"])]
        self.assertEqual([frame.getbbox()[3] for frame in frames], [171, 170, 166, 168] * 2)
        lefts = [frame.crop((0, 164, WIDTH, 171)).getbbox()[0] for frame in (frames[0], frames[4])]
        self.assertGreater(lefts[1] - lefts[0], 10)


class RuntimePack(TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.source = self.root / "source"
        self.output = self.root / "staged"
        self.clip = self.source / "gym" / "idle"
        for scale in (1, 4):
            path = self.clip / f"{scale}x"
            path.mkdir(parents=True)
            for phase in range(CLIPS["idle"]):
                frame = Image.new("RGBA", (WIDTH * scale, HEIGHT * scale))
                draw = ImageDraw.Draw(frame)
                draw.rectangle((scale + phase, 5 * scale, 44 * scale, 80 * scale),
                               fill=(50 * scale, 153, 255, 255))
                frame.save(path / f"{phase:02d}.png")

    def test_staged_clip_is_readable_only_after_registry_activation(self):
        manifest = stage(self.source, self.output, "c" * 40)
        self.assertEqual(approved_clips(self.output), {})
        (self.output / "candidate.json").rename(self.output / "approved.json")
        catalog = approved_clips(self.output)
        self.assertEqual(set(catalog), {("gym", "idle")})
        data = approved_strips(self.output, "gym", "idle", catalog["gym", "idle"])
        self.assertEqual([sha256(strip).hexdigest() for strip in data], manifest["outfits"]["gym"]["idle"])
        self.assertEqual(approved_strips(self.output, "gym", "idle", (catalog["gym", "idle"][0], "0" * 64)), ())
        (self.output / "gym.zip").write_bytes(b"damaged")
        self.assertEqual(approved_strips(self.output, "gym", "idle", catalog["gym", "idle"]), ())

    def test_incomplete_or_clipped_clip_never_publishes_a_pack(self):
        detail = self.clip / "4x" / "03.png"
        original = detail.read_bytes()
        detail.unlink()
        with self.assertRaisesRegex(ValueError, "exactly 4"):
            stage(self.source, self.output, "c" * 40)
        self.assertFalse(self.output.exists())
        detail.write_bytes(original)
        with Image.open(detail) as frame:
            clipped = frame.copy()
        clipped.putpixel((0, 23), (200, 100, 220, 255))
        clipped.save(detail)
        with self.assertRaisesRegex(ValueError, "transparent border"):
            stage(self.source, self.output, "c" * 40)
        self.assertFalse(self.output.exists())


class ExerciseArtwork(TestCase):
    def test_exercise_atlas_rebuild_and_isolation(self):
        # The builder checks all 48 cells for padding, binary alpha,
        # connected silhouettes and eight distinct beats per clip.
        rebuilt = build_exercise_atlas()
        with Image.open(EXERCISE_ASSET) as packed:
            self.assertEqual(rebuilt.tobytes(), packed.tobytes())

    def test_squat_soles_stay_under_the_load(self):
        with Image.open(EXERCISE_ASSET) as packed:
            frames = [packed.crop(rectangle(EXERCISE_INDEX["squats", i]))
                      for i in range(CLIPS["squats"])]
        soles = {frame.crop((0, 155, WIDTH, HEIGHT)).tobytes() for frame in frames}
        self.assertEqual(len(soles), 1)
        crowns = [frame.getbbox()[1] for frame in frames]
        self.assertEqual((min(crowns), max(crowns)), (31, 64))
