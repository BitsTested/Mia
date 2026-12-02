import unittest
from mia_wardrobe import command, plan, WardrobeCycle, dress_pixel

class WardrobeTests(unittest.TestCase):
    def test_explicit_bilingual_commands(self):
        self.assertEqual(command("MIA, change into business attire."),"business")
        self.assertEqual(command("Mia, ponte ropa de gimnasio."),"gym")
        self.assertEqual(command("MIA, go take a shower!"),"shower")
        self.assertIsNone(command("Should I change into business attire?"))
        self.assertIsNone(command("Remember that I take a shower"))
        self.assertIsNone(command("take off everything"))
    def test_covered_transitions(self):
        self.assertEqual([x[0] for x in plan("gym","business")],["base","shirt","business"])
        self.assertEqual([x[0] for x in plan("business","shower")],["base","private","base","shirt","casual"])
        self.assertTrue(all(x[2]>0 for x in plan("gym","shower")))
    def test_complete_and_cancel(self):
        state=WardrobeCycle()
        self.assertEqual(state.begin("business")[0],"base")
        self.assertIsNone(state.begin("shower"))
        self.assertEqual(state.advance()[0],"shirt")
        self.assertEqual(state.advance()[0],"business")
        self.assertIsNone(state.advance())
        self.assertEqual(state.outfit,"business")
        self.assertFalse(state.active)
        state.begin("shower")
        state.cancel()
        self.assertEqual(state.outfit,"business")
        self.assertFalse(state.active)
    def test_preserve_head_and_skin(self):
        self.assertIsNone(dress_pixel(16,18,(43,32,31),"business","down"))
        self.assertIsNone(dress_pixel(9,32,(214,153,112),"business","down"))
        self.assertEqual(dress_pixel(16,29,(43,32,31),"business","down"),"#e9e5de")
