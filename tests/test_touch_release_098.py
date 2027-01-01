"""Synthetic scaled key geometry, using the real gesture decoder and pointer handlers."""
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_touch_keyboard import TouchKeyboard, key_at_position


class Key:
    def __init__(self, column, row):
        self.left = column * 50 - 250  # secondary monitor
        self.top = row * 40

    def winfo_rootx(self): return self.left
    def winfo_rooty(self): return self.top
    def winfo_width(self): return 48
    def winfo_height(self): return 38


class TouchRelease(TestCase):
    def setUp(self):
        # The headless system Python in the Linux cognitive job has no Tk.
        # These fake widgets only use its exception type for grab handling.
        try:
            import tkinter
        except ModuleNotFoundError:
            tk = patch.dict(sys.modules, tkinter=SimpleNamespace(TclError=type("TclError",(Exception,),{})))
            tk.start()
            self.addCleanup(tk.stop)
        self.keys = {ch: Key(col, row)
                     for row, chars in enumerate(("qwertyuiop", "asdfghjklñ", "zxcvbnm,.?"))
                     for col, ch in enumerate(chars)}
        with patch("mia_touch_keyboard.xinput_reader", return_value=None):
            k = self.keyboard = TouchKeyboard(Mock(), Mock(), lambda: True, Mock())
        k.key_chars = {key: ch for ch, key in self.keys.items()}
        k.window = Mock()
        k.window.grab_current.return_value = k.window
        k.put, k.commit_swipe, k.show_options, k.refresh_clipboard = Mock(), Mock(), Mock(), Mock()
        words = {"hola": {"es": 20}, "hello": {"en": 20}, "help": {"en": 20}}
        p = patch("mia_gesture_decoder.load_words", return_value=(words, {"es": 20, "en": 20}))
        p.start()
        self.addCleanup(p.stop)

    def event(self, char, dx=24, dy=19):
        key = self.keys[char]
        x, y = key.left + dx, key.top + dy
        return SimpleNamespace(widget=key_at_position(self.keyboard.key_chars, x, y), x_root=x, y_root=y)

    def drag(self, trace):
        self.keyboard.pointer_down(self.event(trace[0]))
        for ch in trace[1:]:
            self.keyboard.pointer_move(self.event(ch))

    def test_inner_gutter_on_release_preserves_swipes(self):
        k = self.keyboard
        for word, trace, language, x, y in (("hola", "hola", "es", 48, 19),
                                            ("hola", "hola", "es", 24, 39),
                                            ("hello", "helo", "en", 49, 19)):
            with self.subTest(trace=trace, x=x, y=y):
                k.gesture_language = language
                self.drag(trace)
                release = self.event(trace[-1], x, y)
                self.assertIsNone(release.widget)
                k.pointer_up(release)
                k.pointer_up(release)  # duplicated promoted event
                k.commit_swipe.assert_called_once_with(word)
                k.commit_swipe.reset_mock()
        k.send.assert_not_called()
        k.put.assert_not_called()

    def test_tap_jitter_at_a_key_edge_keeps_the_pressed_letter(self):
        k = self.keyboard
        for x in (48, 52):
            with self.subTest(x=x):
                k.pointer_down(self.event("a", 46))
                k.pointer_up(self.event("a", x))
                k.put.assert_called_once_with("a")
                k.put.reset_mock()
        k.show_options.assert_not_called()
        k.commit_swipe.assert_not_called()
        k.send.assert_not_called()

    def test_no_swipe_on_explicit_cancel_external_release_or_loss_of_edit_access(self):
        k = self.keyboard
        for event in (self.event("a", -1), self.event("z", 24, 42), self.event("?")):
            self.drag("hola")
            k.pointer_up(event)
        self.drag("hola")
        k.cancel_pointer()
        k.pointer_up(self.event("a"))
        self.drag("hola")
        k.can_edit = lambda: False
        k.pointer_up(self.event("a"))
        k.put.assert_not_called()
        k.show_options.assert_not_called()
        k.commit_swipe.assert_not_called()
        k.send.assert_not_called()
        self.assertFalse(k.dragging)
