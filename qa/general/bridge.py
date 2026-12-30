"""Trial: recover a unique prior topic by independent content agreement."""
import re
from mia_context import terms
from mia_rc_dialogue import fold
from mia_foundation_facts import _COUNT, _REVISION

# Generic request words provide no evidence of topic identity.
_FILLER = frozenset("back earlier again first original idea ideas help want like each some only still "
                    "sobre esta este otro otra quiero antes volver nuevo mejor titulo title name".split())


def bridge(question, turns, revisions):
    """An intervening count edit need not revoke a distinct, named premise."""
    if len(revisions) != 1 or not _COUNT.search(revisions[0]):
        return ""
    recent = [fold(t["user"]) for t in turns[-4:]]
    if not any(_COUNT.search(t) for t in recent[:recent.index(revisions[0])]):
        return ""
    if any(re.search(r"\b(?:never|instead|cancel\w*|forget|olvid\w*|descart\w*|wrong)\b", t)
           for t in recent):
        return ""

    def keys(text):
        return {w for w in terms(text) if len(w) >= 4} - _FILLER

    focus = keys(question)
    old = [t["user"].strip() for t in turns[-6:-4]]
    matches = [s for s in old if len(keys(s) & focus) >= 2]
    if len(matches) != 1:
        return ""
    source = matches[0]
    if (len(source) > 210 or not source.endswith("?") or "<|" in source or
            re.search(r"\d", source) or _REVISION.search(fold(source))):
        return ""
    # Do not restore a disputed subject, or a numeric premise itself.
    if (_COUNT.search(fold(source)) or keys(source) & keys(revisions[0]) or
            any(keys(source) & focus & keys(q) for q in recent)):
        return ""
    # Two content words must be part of the same repeated phrase.
    common = keys(source) & focus
    def phrases(text):
        words = re.findall(r"\w+", fold(text))
        tokens = [w for w in words if len(w) >= 4]
        return {(a, b) for a, b in zip(tokens, tokens[1:]) if a != b and a in common and b in common}
    if not phrases(question) & phrases(source):
        return ""
    return source
