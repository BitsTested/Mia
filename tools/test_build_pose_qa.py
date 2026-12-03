"""Offline checks for common-scale pose sprites."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw

from build_pose_qa import (
    CELL, DETAIL_CELL, GEN3_HAIR, GEN3_INK, GEN3_SKIN, PREVIEW_CELL, SHOWER_HEADER,
    clean_alpha, composite, content_box, make_pixel_frames, paint_gen3_actor, pixel_surface,
    save_animation, shower_frame, write_atlas,
)


class PosePixelTests(unittest.TestCase):
    def test_gen3_actor_groups_skin_and_hair_without_changing_alpha(self):
        source = Image.new("RGBA", (26, 8))
        draw = ImageDraw.Draw(source)
        colors = [(178, 106, 68), (72, 39, 31), (240, 203, 162), (82, 104, 118)]
        for i, color in enumerate(colors):
            draw.rectangle((1 + i * 6, 1, 6 + i * 6, 6), fill=color + (255,))
        graded = paint_gen3_actor(source)
        self.assertEqual(graded.getchannel("A").tobytes(), source.getchannel("A").tobytes())
        self.assertEqual(graded.getpixel((1, 4))[:3], GEN3_INK[1])
        self.assertEqual(graded.getpixel((4, 4))[:3], GEN3_SKIN[4])
        self.assertEqual(graded.getpixel((10, 4))[:3], GEN3_HAIR[2])
        self.assertEqual(graded.getpixel((16, 4))[:3], GEN3_SKIN[-1])
        self.assertEqual(graded.getpixel((22, 4)), colors[-1] + (255,))
        self.assertEqual(graded.getpixel((25, 0)), (0, 0, 0, 0))

    def test_alpha_cleanup_removes_isolated_pairs_without_trimming_a_thin_tip(self):
        frame = Image.new("RGBA", (18, 18))
        draw = ImageDraw.Draw(frame)
        draw.rectangle((4, 4, 11, 11), fill="white")
        draw.line((11, 11, 15, 15), fill="white")
        draw.point(((1, 1), (2, 1), (1, 14)), fill="white")
        alpha = clean_alpha(frame)
        self.assertEqual([alpha.getpixel(point) for point in ((1, 1), (2, 1), (1, 14))], [0, 0, 0])
        self.assertEqual(alpha.getpixel((15, 15)), 255)

    def test_pixel_surface_keeps_silhouette_and_reduces_interior_noise(self):
        frame = Image.new("RGBA", (35, 35))
        draw = ImageDraw.Draw(frame)
        draw.rectangle((5, 5, 27, 27), fill="#ba845f")
        draw.rectangle((20, 11, 24, 21), fill="#783f30")
        frame.putpixel((12, 16), (240, 226, 197, 255))
        result = pixel_surface(frame, 1)
        self.assertEqual(result.getchannel("A").tobytes(), frame.getchannel("A").tobytes())
        self.assertEqual(result.getpixel((12, 16)), frame.getpixel((13, 16)))
        self.assertEqual(result.getpixel((22, 16)), frame.getpixel((22, 16)))
        self.assertLess(result.getpixel((5, 17))[0], frame.getpixel((5, 17))[0])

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

    def test_detail_is_baked_from_source_and_keeps_fixture_alignment(self):
        source = Image.new("RGBA", (500, 500))
        draw = ImageDraw.Draw(source)
        draw.rectangle((100, 70, 402, 428), fill="#aa7654")
        draw.line((245, 70, 245, 428), fill="#1e1310", width=4)
        key = ("shower", "three-quarter-front")
        scales = {key: 1}
        logical = make_pixel_frames({key: [source]}, scales)[key][0]
        fixture = {key: (245, 249)}
        detail = make_pixel_frames({key: [source]}, scales, cell=DETAIL_CELL, colors=72, anchors=fixture)[key][0]
        self.assertEqual(detail.size, DETAIL_CELL)
        self.assertNotEqual(detail.tobytes(), logical.resize(DETAIL_CELL, Image.Resampling.NEAREST).tobytes())
        x, y = fixture[key]
        self.assertLess(max(detail.getpixel((x, y))[:3]), 100)

    def test_shower_composite_keeps_arms_outside_the_original_head(self):
        lowered = Image.new("RGBA", (448, 576))
        draw = ImageDraw.Draw(lowered)
        draw.rectangle((201, 35, 238, 120), fill="#a87755")
        lifted = lowered.copy()
        ImageDraw.Draw(lifted).rectangle((244, 44, 272, 80), fill="#ea985a")
        portrait = Image.new("RGBA", lowered.size)
        ImageDraw.Draw(portrait).rectangle((200, 38, 253, 99), fill="#314058")
        with TemporaryDirectory() as folder:
            render = Path(folder) / "raised.png"
            lifted.save(render)
            result = composite(render, portrait, "three-quarter-front", (223, 70),
                               {"portrait_scale": 1, "head": (223, 70)}, np.asarray(lowered.getchannel("A")))
        self.assertEqual(result.getpixel((248, 65)), (234, 152, 90, 255))
        self.assertEqual(result.getpixel((221, 65)), (49, 64, 88, 255))

    def test_atlas_preserves_transparency_and_row_major_frame_locations(self):
        frames = []
        for i in range(5):
            frame = Image.new("RGBA", (8, 12))
            frame.putpixel((3, 7), (50 + i, 90, 110, 255))
            frames.append(frame)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "atlas.png"
            rects = write_atlas(path, frames)
            self.assertEqual(rects[-1], (0, 12, 8, 12))
            with Image.open(path) as atlas:
                self.assertEqual(atlas.size, (32, 24))
                for frame, (x, y, w, h) in zip(frames, rects):
                    self.assertEqual(atlas.crop((x, y, x + w, y + h)).tobytes(), frame.tobytes())
                self.assertEqual(atlas.getpixel((20, 22))[3], 0)

    def test_preview_formats_store_exact_delays(self):
        frames = [Image.new("RGB", (12, 16), color) for color in ("#203040", "#455566", "#a79385")]
        timing = [80, 90, 80]
        with TemporaryDirectory() as folder:
            for filename in ("motion.gif", "motion.png"):
                path = Path(folder) / filename
                save_animation(path, frames, timing)
                with Image.open(path) as playback:
                    self.assertEqual(playback.n_frames, len(frames))
                    self.assertEqual(playback.info["loop"], 0)
                    for index, frame in enumerate(frames):
                        playback.seek(index)
                        self.assertEqual(playback.info["duration"], timing[index])
                        self.assertEqual(playback.convert("RGB").tobytes(), frame.tobytes())

    def test_shower_header_stays_clear_when_actor_reaches_the_top(self):
        frame = Image.new("RGBA", PREVIEW_CELL)
        raised = frame.copy()
        ImageDraw.Draw(raised).rectangle((17, 0, 45, 24), fill="#fa8770")
        kwargs = {"fixture": (178, 185), "bottom": 324, "spout_x": 100, "index": 0, "count": 16}
        neutral, reaching = [shower_frame(image, **kwargs) for image in (frame, raised)]
        header = (0, 0, PREVIEW_CELL[0], SHOWER_HEADER)
        self.assertEqual(reaching.height, PREVIEW_CELL[1] + SHOWER_HEADER)
        self.assertEqual(neutral.crop(header).tobytes(), reaching.crop(header).tobytes())
        self.assertEqual(reaching.getpixel((21, SHOWER_HEADER)), (250, 135, 112))
        scene = np.asarray(reaching)[SHOWER_HEADER:]
        self.assertTrue(np.array_equal(scene[::2, ::2], scene[1::2, 1::2]))
        self.assertTrue(np.array_equal(scene[::2, ::2], scene[1::2, ::2]))
        self.assertTrue(np.array_equal(scene[::2, ::2], scene[::2, 1::2]))

    def test_shower_water_starts_and_stops_with_the_valve(self):
        frame = Image.new("RGBA", PREVIEW_CELL)
        kwargs = {"fixture": (178, 185), "bottom": 324, "spout_x": 100, "count": 20}
        before, on, later, after = [
            shower_frame(frame, index=i, **kwargs).tobytes() for i in (3, 4, 16, 17)
        ]
        self.assertEqual(before, after)
        self.assertNotEqual(on, before)
        self.assertNotEqual(later, after)


if __name__ == "__main__":
    unittest.main()
