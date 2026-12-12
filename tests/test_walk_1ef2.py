import unittest
from unittest.mock import patch
import mia_walk_1ef2 as walk
import mia_animation_084 as base
from mia_sprite import CharacterArt
from mia_avatar_context import completed_activity

class WalkingCandidateTests(unittest.TestCase):
    def test_opt_in_and_source_mapping(self):
        with patch.dict("os.environ",{"MIA_WALK_INTERPOLATED":"0"}):
            self.assertIsNone(walk.load_verified(base.load_verified()))
        a=CharacterArt.__new__(CharacterArt)
        a.reconciled_084_data=base.load_verified()
        a.walk_1ef2_data=b"synthetic"
        self.assertEqual(a.source_for_frame("gym","down",19),(walk.SOURCE,19))
        self.assertEqual(a.source_for_frame("gym","cycling",4),(base.SOURCE,base.position("cycling",4)))
        self.assertFalse(walk.valid_state("gym","up",20))
        self.assertTrue(walk.valid_state("gym","up",19))
        self.assertEqual(walk.FRAME_MS["up"]*walk.MOTION_LENGTHS["up"],base.FRAME_MS["up"]*base.MOTION_LENGTHS["up"])
        self.assertIsNotNone(completed_activity({"outfit":"gym","clip":"left","artwork":walk.SOURCE,"cycles":1}))
        self.assertIsNone(completed_activity({"outfit":"gym","clip":"cycling","artwork":walk.SOURCE,"cycles":1}))
