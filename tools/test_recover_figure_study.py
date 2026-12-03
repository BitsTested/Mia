"""Tests for the offline portrait compositor, which uses Pillow and NumPy."""
import unittest

import numpy as np

from recover_figure_study import HEIGHT, WIDTH, match_standing_skin


class ToneMatchTests(unittest.TestCase):
    def test_face_and_lower_neck_ignore_the_upper_neck_shadow(self):
        head = np.full((HEIGHT, WIDTH, 4), (176, 113, 78, 255), dtype=np.uint8)
        original = head.copy()
        body = np.full_like(head, (196, 140, 100, 255))
        body[94:108, :, :3] = (128, 76, 45)
        body[109:, :, :3] = (186, 124, 87)

        graded = match_standing_skin(head, body, "front", 98)

        np.testing.assert_allclose(graded[70, 224, :3], body[70, 224, :3], atol=1)
        np.testing.assert_allclose(graded[121, 224, :3], body[121, 224, :3], atol=1)
        np.testing.assert_array_equal(graded[70, 197], original[70, 197])
        np.testing.assert_array_equal(graded[:, :, 3], original[:, :, 3])

    def test_rear_hair_only_view_keeps_original_colors(self):
        head = np.full((HEIGHT, WIDTH, 4), (141, 99, 70, 255), dtype=np.uint8)
        original = head.copy()
        body = np.full_like(head, (190, 129, 98, 255))

        np.testing.assert_array_equal(match_standing_skin(head, body, "rear", 98), original)


if __name__ == "__main__":
    unittest.main()
