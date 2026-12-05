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


# Strong English accent: Spanish vowel placement, onset-cluster repair, and
# Venezuelan nasal transfer. Preserve diphthongs, consonant endings, stress
# and punctuation. Never operate on written English or drop a phoneme.
_ENGLISH_INITIAL_S = re.compile(r"(^|[\s,.!?;:¿¡…])([ˈˌ]?)s(?=[ˈˌ]?[ptkplɹɾwmn])")
_ENGLISH_FINAL_N = re.compile(r"([aeiouɑɔæɛəɐɪʊʌ])([ː]?)n(?=[ \t]*(?:[,.!?;:…]|$))")
_ENGLISH_SHORT_I = re.compile(r"(?<![aeiouɑɔæɛəɐ])ɪ(?![ːɪʊ])")
_ENGLISH_SHORT_U = re.compile(r"(?<![aeiouɑɔæɛəɐ])ʊ(?![ːɪʊ])")

def venezuelan_english_phones(phones, supported=None):
    """Stronger L1 transfer, layered on each voice's existing English route.

    A target phone must be supported by the engine before it is introduced.
    This is an audible candidate, not a model learned from Venezuelan English.
    """
    def allowed(phone):
        return supported is None or phone in supported
    if allowed("e"):
        phones = _ENGLISH_INITIAL_S.sub(r"\1e\2s", phones)
    if allowed("i"):
        phones = _ENGLISH_SHORT_I.sub("i", phones)
    if allowed("u"):
        phones = _ENGLISH_SHORT_U.sub("u", phones)
    if allowed("a"):
        phones = phones.replace("æ", "a").replace("ʌ", "a").replace("ɐ", "a")
    if allowed("ŋ"):
        phones = _ENGLISH_FINAL_N.sub(r"\1\2ŋ", phones)
    return phones
