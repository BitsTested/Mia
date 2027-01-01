"""Retargeted spatial templates must match a fresh exact decoder."""
import unittest
from mia_gesture_decoder import GestureDecoder

class RetargetTest(unittest.TestCase):
    def test_geometry_retarget_keeps_index_and_rebuilds_templates(self):
        a={c:(i%10,i//10) for i,c in enumerate("qwertyuiopasdfghjklzxcvbnm")}
        b={c:(x*1.13+.2*y,y*.93) for c,(x,y) in a.items()}
        old=GestureDecoder(a,("hello","hola"))
        old.rank([a[c] for c in "helo"],"en")
        self.assertTrue(old.templates)
        index=old.index; words=old.words; prefixes=old.prefix_index
        self.assertTrue(old.retarget(b))
        self.assertIs(old.index,index);self.assertIs(old.words,words);self.assertIs(old.prefix_index,prefixes)
        self.assertEqual(old.templates,{})
        fresh=GestureDecoder(b,("hello","hola"))
        for w,lang in (("helo","en"),("hola","es"),("gracias","es"),("window","en")):
            points=[b[c] for c in w]
            self.assertEqual(old.rank(points,lang),fresh.rank(points,lang))
            self.assertEqual(old.prefix(w[:2],lang),fresh.prefix(w[:2],lang))
        self.assertFalse(old.retarget({**b,"ñ":(10,1)}))
        self.assertEqual(old.centers,b)

class VocabularyConstructionTest(unittest.TestCase):
    def test_spelling_once_preserves_order_and_language_variants(self):
        from unittest.mock import patch
        import mia_gesture_decoder as decoder
        words = {k: {"es": 20} for k in ("casa", "canas", "cañas", "casá", "café", "aa", "boca")}
        keys = dict.fromkeys("acseñonfb")
        with patch.object(decoder, "load_words", return_value=(words, {"es": 20})), \
                patch.object(decoder, "spelling", wraps=decoder.spelling) as spell:
            result = GestureDecoder(keys)
            self.assertEqual(spell.call_count, len(words))
        self.assertEqual(result.prefix_index, sorted([
            ("casa","casa"),("canas","canas"),("cañas","cañas"),("casa","casá"),
            ("cafe","café"),("aa","aa"),("boca","boca")]))
        self.assertEqual([w for w, _, _ in result.index["c","a"]], ["casa","casá"])
        self.assertEqual(decoder.spelling("PEÑA 42!"), "peña")
        self.assertEqual(decoder.spelling("WorK"), "work")
