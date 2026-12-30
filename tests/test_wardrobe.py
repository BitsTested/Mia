import unittest

from mia_character import OUTFITS, ROUTINES, shipped_outfits
from mia_wardrobe import command, plan, select_outfit, WardrobeCycle


class WardrobeTests(unittest.TestCase):
    def test_explicit_bilingual_commands(self):
        self.assertEqual(command("MIA, change into business attire."), "business")
        self.assertEqual(command("Mia, ponte ropa de gimnasio."), "gym")
        self.assertEqual(command("MIA, go take a shower!"), "shower")
        self.assertEqual(command("¡MIA, ponte blusa y falda!"), "outfit:business-skirt")
        self.assertEqual(command("MIA, por favor, ponte ropa de dormir."), "sleep")
        self.assertEqual(command("Wear Teal training set."), "outfit:gym-teal")
        self.assertEqual(command("elige un atuendo al azar"), "shuffle")
        self.assertIsNone(command("Should I change into business attire?"))
        self.assertIsNone(command("Remember that I take a shower"))
        self.assertIsNone(command("take off everything"))

    def test_covered_transitions(self):
        stages = plan("gym", "business")
        self.assertEqual([stage.clip for stage in stages],
                         ["remove_outer", "remove_lower", "put_on_lower", "shirt", "adjust"])
        stages = plan("business", "casual", shower=True)
        self.assertEqual(tuple(stage.clip for stage in stages), ROUTINES)
        self.assertTrue(all(stage.duration > 0 for stage in stages))
        self.assertEqual(stages[0].outfit, "business")
        self.assertEqual(stages[-1].outfit, "casual")

    def test_complete_and_cancel(self):
        state = WardrobeCycle(("gym","business","casual"))
        self.assertEqual(state.begin("business").clip, "remove_outer")
        self.assertIsNone(state.begin("shower"))
        with self.assertRaises(ValueError):
            state.commit("business")
        for clip in ("remove_lower", "put_on_lower", "shirt", "adjust"):
            self.assertEqual(state.advance().clip, clip)
            self.assertEqual(state.outfit, "gym")
        self.assertIsNone(state.advance())
        self.assertEqual(state.outfit, "gym")
        state.commit("business")
        self.assertEqual(state.outfit, "business")
        self.assertFalse(state.active)
        state.begin("shower")
        state.advance()
        state.cancel()
        self.assertEqual(state.outfit, "business")
        self.assertFalse(state.active)

    def test_category_random_selection_filters_current_and_missing_art(self):
        available = ("gym", "gym-jacket", "casual")
        def choose(options):
            self.assertEqual(options, ("gym-jacket",))
            return options[0]
        self.assertEqual(select_outfit("gym", "gym", available, choose), "gym-jacket")
        self.assertEqual(select_outfit("gym", "shuffle", available, lambda options: options[-1]), "casual")
        self.assertIsNone(select_outfit("gym", "outfit:gym-teal", available))
        self.assertIsNone(select_outfit("gym", "business", available))
        self.assertEqual(select_outfit("casual", "shower", available), "casual")
        for category in ("gym", "business", "casual", "sleep", "layers"):
            self.assertGreaterEqual(sum(OUTFITS[outfit][0] == category for outfit in shipped_outfits()), 3)
