"""Artwork regressions requiring Pillow on the authoring or QA machine."""

from hashlib import sha256
from math import acos, degrees, dist, tau
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image, ImageColor, ImageDraw

from mia_character import (CLIPS, DIRECTIONS, EXERCISE_ASSET, EXERCISE_INDEX,
                           GBA_FRAMES, GBA_INDEX, GBA_RUNTIME_ASSET, HEIGHT, WIDTH)
from mia_detail_art import approved_clips, approved_strips
from tools.build_runtime_sprites import approved_frames, build_atlas, rectangle
from tools.build_runtime_exercises import build_atlas as build_exercise_atlas
from tools.mia_exercise_cycling import (FAR_GRIP, FRONT_HUB, LEG_LENGTHS, NEAR_GRIP, REAR_HUB,
                                        RIDER_OFFSET, ROAD_RADIUS, VALVE, cycling_phase, pedal_joints, pedal_point)
from tools.mia_exercise_pixels import turn
from tools.mia_exercise_weights import PHASES, extension_joints, raise_joints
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
    def frames(self, clip):
        with Image.open(EXERCISE_ASSET) as packed:
            return [packed.crop(rectangle(EXERCISE_INDEX[clip, i])) for i in range(CLIPS[clip])]

    def test_exercise_atlas_rebuild_and_isolation(self):
        # The builder checks all 48 cells for padding, binary alpha,
        # connected silhouettes and eight distinct beats per clip.
        rebuilt = build_exercise_atlas()
        with Image.open(EXERCISE_ASSET) as packed:
            self.assertEqual(rebuilt.tobytes(), packed.tobytes())

    def test_squat_soles_stay_under_the_load(self):
        frames = self.frames("squats")
        soles = {frame.crop((0, 153, WIDTH, HEIGHT)).tobytes() for frame in frames}
        self.assertEqual(len(soles), 1)
        crowns = [frame.getbbox()[1] for frame in frames]
        self.assertEqual((min(crowns), max(crowns)), (31, 64))
        # Register by the crown and compare the complete bar, hands, and face.
        loaded = {frame.crop((0, top, WIDTH, top + 57)).tobytes() for frame, top in zip(frames, crowns)}
        self.assertEqual(len(loaded), 1)

    def test_triceps_keeps_both_weight_ends_visible_through_the_lowering_arc(self):
        for step, frame in enumerate(self.frames("triceps")):
            for left in (5, 83):
                with self.subTest(step=step, left=left):
                    pixels = frame.crop((left, 18, left + 25, 75)).getcolors(25 * 57)
                    purple = sum(count for count, (r, g, b, a) in pixels
                                 if a and b > r + 9 and r > g + 10 and r > 85)
                    self.assertGreaterEqual(purple, 35)

    def test_cycling_has_two_grips_and_two_shoes_registered_to_the_crank(self):
        shift_x, shift_y = RIDER_OFFSET
        for clip in ("cycling", "stationary_cycling"):
            passing = 2 if clip == "cycling" else 6
            for step, frame in enumerate(self.frames(clip)):
                for far, (gx, gy) in enumerate((NEAR_GRIP, FAR_GRIP)):
                    with self.subTest(clip=clip, step=step, far=far):
                        x, y = gx + shift_x, gy + shift_y
                        grip = (x - 4, y - 4, x + 5, y + 5)
                        pixels = frame.crop(grip).getcolors(100)
                        skin = sum(count for count, (r, g, b, a) in pixels
                                   if a and r > 145 and r > b + 27 and g > b + 8)
                        self.assertGreaterEqual(skin, 30)
                        x, y = pedal_point(cycling_phase(clip, step), far)
                        # Read the illustrated sole and upper. The far road shoe
                        # may also be shaded by the frame and by the near shin.
                        shoes = {(136, 135, 136, 255), (101, 102, 117, 255)} if far else {
                            (197, 195, 197, 255), (147, 148, 169, 255),
                        }
                        if clip == "cycling" and far:
                            for _ in range(2):
                                shoes |= {tuple(round(v * factor) for v in color[:3]) + (255,)
                                          for color in shoes for factor in (.73, .86)}
                        tread = (101, 85, 110, 255) if far else (170, 150, 172, 255)
                        shoe_pixels = frame.crop((x - 13, y - 7, x + 1, y + 1)).getcolors(112)
                        self.assertGreaterEqual(sum(count for count, color in shoe_pixels if color in shoes), 10)
                        # At the passing pose the near shin can cover the far tread.
                        if not (far and step == passing):
                            self.assertIn(tread, [frame.getpixel((x + dx, y + 1)) for dx in range(-1, 5)])

    def test_road_bike_wheels_roll_forward_on_a_common_baseline(self):
        self.assertGreater(pedal_point(cycling_phase("cycling", 1), False)[1],
                           pedal_point(cycling_phase("cycling", 0), False)[1])
        self.assertEqual(REAR_HUB[1], FRONT_HUB[1])
        valve = ImageColor.getcolor(VALVE, "RGBA")
        spokes = set()
        for step, frame in enumerate(self.frames("cycling")):
            with self.subTest(step=step):
                for x, y in (REAR_HUB, FRONT_HUB):
                    self.assertEqual(frame.getpixel((x, y + ROAD_RADIUS))[3], 255)
                    self.assertEqual(frame.getpixel((x, y + ROAD_RADIUS + 1))[3], 0)
                marker = tuple(map(round, turn(FRONT_HUB, ROAD_RADIUS - 5, 30 + 90 * step)))
                self.assertEqual(frame.getpixel(marker), valve)
                spokes.add(frame.crop((91, 133, 101, 164)).tobytes())
        self.assertEqual(len(spokes), 4)

    def test_road_frame_threads_between_the_legs_and_receives_the_near_shadow(self):
        frames = self.frames("cycling")
        stroke = frames[2]
        # At full reach, the top tube passes behind the near thigh and in
        # front of the far thigh. The far thigh also remains visible above it.
        for point in ((52, 99), (59, 97)):
            r, g, b, a = stroke.getpixel(point)
            self.assertEqual(a, 255)
            self.assertGreater(r, b + 30)
        tube = stroke.getpixel((59, 99))
        self.assertEqual(tube, (170, 150, 172, 255))
        front = frames[0]
        lit = front.getpixel((68, 122))
        under_calf = front.getpixel((67, 123))
        self.assertEqual(lit, tube)
        self.assertEqual(under_calf, (124, 110, 126, 255))

    def test_cycling_leg_lengths_and_knee_range_through_a_revolution(self):
        for far in (False, True):
            knee_angles = []
            for step in range(32):
                hip, knee, ankle = pedal_joints(-tau * step / 32, far)[0]
                thigh, shin = LEG_LENGTHS[far]
                self.assertAlmostEqual(dist(hip, knee), thigh)
                self.assertAlmostEqual(dist(knee, ankle), shin)
                bend = (thigh ** 2 + shin ** 2 - dist(hip, ankle) ** 2) / (2 * thigh * shin)
                knee_angles.append(degrees(acos(bend)))
            with self.subTest(far=far):
                self.assertGreater(min(knee_angles), 53)
                self.assertLess(min(knee_angles), 79)
                self.assertGreater(max(knee_angles), 134)
                self.assertLess(max(knee_angles), 166)

    def test_weight_joints_keep_their_length_and_bar_spacing(self):
        overhead = extension_joints(0)
        bar_length = dist(overhead[0][-1], overhead[1][-1])
        for phase in PHASES:
            extensions = extension_joints(phase)
            self.assertAlmostEqual(dist(extensions[0][-1], extensions[1][-1]), bar_length)
            for (shoulder, elbow, wrist), (at_rest, raised, straight) in zip(extensions, overhead):
                self.assertAlmostEqual(dist(shoulder, elbow), dist(at_rest, raised))
                self.assertAlmostEqual(dist(elbow, wrist), dist(raised, straight))
            for shoulder, elbow, wrist in raise_joints(phase):
                upper, lower = dist(shoulder, elbow), dist(elbow, wrist)
                bend = (upper ** 2 + lower ** 2 - dist(shoulder, wrist) ** 2) / (2 * upper * lower)
                self.assertAlmostEqual(degrees(acos(bend)), 168)

    def test_lateral_raise_uses_the_illustrated_resting_shoulders_and_grips(self):
        approved, _ = approved_frames()
        original = approved.crop(rectangle(GBA_INDEX["lateral_raises", 0]))
        upper_body = (0, 30, WIDTH, 124)
        resting = self.frames("lateral_raises")[0]
        self.assertEqual(resting.crop(upper_body).tobytes(), original.crop(upper_body).tobytes())
