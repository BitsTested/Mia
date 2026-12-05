"""Conservative Venezuelan Spanish phoneme audition; no voice cloning.

Coda /s/ aspiration is variable in lowland Venezuela. Keep word-final /s/
and all English unchanged; never delete a phoneme or alter displayed text.
This is a candidate, not a learned Venezuelan speaker model.
"""
import re

# Only internal coda s after a vowel and before an unambiguously consonantal
# onset. Exclude word boundaries, stress-bearing vowel onsets and affricates.
_CODA = re.compile(r"([aeiouáéíóúɐɛɔ])s(?=[ptkbdɡgfmnlɾrɲʎʝx])")

def venezuelan_spanish_phones(phones, supported=None):
    if supported is not None and "h" not in supported:
        return phones
    return _CODA.sub(r"\1h", phones)
