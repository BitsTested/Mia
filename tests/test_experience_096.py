from unittest import TestCase
from unittest.mock import Mock, patch


from mia_sprite import WalkingSprite, reconstructed_walk


class TclError(Exception):
    """Stand-in for headless runners without Tk installed."""


class WalkPreparation(TestCase):
    def create(self, approved, error=None):
        with patch("mia_sprite.CharacterArt") as cls, patch.object(WalkingSprite,"render") as render, \
                patch.object(reconstructed_walk,"load_verified",return_value=approved):
            art=cls.return_value
            art.activities.return_value=("down",)
            art.reconciled_084_data=b"base"
            art.tk.TclError=TclError
            art.gba_available=True
            art.sheet.side_effect=error
            sprite=WalkingSprite(Mock(),Mock())
            render.assert_called_once_with()
            self.assertTrue(sprite.available)
            return art.sheet

    def test_approved_walk_ready_before_first_conversation(self):
        sheet=self.create((b"walk", {"down":{"frames":[1]}}))
        sheet.assert_called_once_with(reconstructed_walk.SOURCE)

    def test_no_preload_on_missing_asset_or_lost_idle_on_cache_error(self):
        self.create(None).assert_not_called()
        self.create((b"walk", {"down":{"frames":[1]}}), TclError("allocation failed")).assert_called_once()
