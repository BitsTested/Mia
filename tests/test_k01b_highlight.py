"""K01-B bounded style update contract, no display required."""
import unittest
from types import SimpleNamespace
from mia_touch_keyboard import TouchKeyboard

class Key:
    def __init__(self):
        self.styles=[]
    def configure(self, **kw):
        self.styles.append(kw["style"])

class HighlightTest(unittest.TestCase):
    def test_only_old_and_new_are_changed(self):
        a,b,c,d=Key(),Key(),Key(),Key()
        k=SimpleNamespace(rows=[[a,b,c]],suggestions=[d],selection=(0,0),_highlighted_key=None)
        TouchKeyboard.highlight(k)
        TouchKeyboard.highlight(k)
        k.selection=(0,1)
        TouchKeyboard.highlight(k)
        k.selection=(-1,0)
        TouchKeyboard.highlight(k)
        self.assertEqual(a.styles,["SelectedTouchKey.TButton","TouchKey.TButton"])
        self.assertEqual(b.styles,["SelectedTouchKey.TButton","TouchKey.TButton"])
        self.assertEqual(c.styles,[])
        self.assertEqual(d.styles,["SelectedTouchKey.TButton"])
        k.selection=(99,0)
        TouchKeyboard.highlight(k)
        self.assertIsNone(k._highlighted_key)
        self.assertEqual(d.styles[-1],"TouchKey.TButton")
