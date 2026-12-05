"""Caracas-informed pronunciation for the two existing offline voice models.

No text rewriting, phoneme deletion, speaker cloning, or model-weight changes.
This is a bounded approximation of conversational lowland Venezuelan Spanish,
not a learned native speaker model. Apply only to explicitly Spanish groups.
"""
import re

_VOWEL = r"[aeiouáéíóúɐɛɔəɪʊ]"
_CONSONANT = r"[ptkbdɡgfmnlɾrɲʎʝxβðɣhŋ]"
_STRESS = r"[ˈˌ]?"
# Keep s at vowel onsets and before pauses; permit aspiration before consonants
# inside a word and across an ordinary space. Never remove the grammatical s.
_CODA = re.compile(r"(" + _VOWEL + r")s(?=[ \t]*" + _STRESS + _CONSONANT + r")")
# The word-final nasal is commonly velar in Caracas. Restrict to pause/end
# rather than interfering with normal place assimilation before consonants or
# resyllabification before vowels.
_FINAL_N = re.compile(r"(" + _VOWEL + r")n(?=[ \t]*(?:[,.!?;:…¿¡]|$))")

def venezuelan_spanish_phones(phones, supported=None):
    """Replace only mapped phones and preserve all stress, spaces and punctuation."""
    if supported is None or "h" in supported:
        phones = _CODA.sub(r"\1h", phones)
    if supported is None or "ŋ" in supported:
        phones = _FINAL_N.sub(r"\1ŋ", phones)
    return phones
