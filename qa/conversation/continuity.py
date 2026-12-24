"""QA only. Recover a single linked report and test user-only role evidence."""
import re

from mia_context import everyday_check_in, terms
from mia_foundation import _FOLLOW
from mia_foundation_facts import _ANTECEDENT
from mia_rc_dialogue import _RECALL, _RESTYLE, _REVISION, fold
from mia_turn_facts import new_topic

_ACCESS = re.compile(r"\b(?:stairs|upstairs|downstairs|steps|escaleras|escalones|gradas)\b")
_NEED = re.compile(r"\b(?:step[ -]free|wheelchair|sin escalones|silla de ruedas)\b")
_ROLE = re.compile(r"\b(?:lent|loaned|borrowed|prest[oae]|own|owns|mine|mio|gave|regale)\b")
_LINK = re.compile(r"\b(?:both|each|them|los dos|las dos|ambos|ambas|cada|se lo[s]?)\b")


def _linked(mind, source):
    # Try regular plurals and one bilingual accessibility concept. A mention
    # of a step by itself cannot establish a mobility requirement.
    stems = {w[:-1] for w in terms(source) if len(w) >= 5 and w.endswith("s")
             and not w.endswith(("ss", "ous", "ies"))}
    access = _ACCESS.search(source)
    keys = {"step", "wheelchair", "escalones", "ruedas"} if access else stems
    if not keys:
        return []
    rows = mind.retrieve(" ".join(sorted(keys)), limit=3)
    hits = [r for r in rows if _NEED.search(fold(r["text"]))] if access else rows
    if len(hits) == 1 and len(hits[0]["text"]) <= 320 and "<|" not in hits[0]["text"]:
        return hits
    return []


def adjust(mind, question, ctx):
    """Transform prepare(...)[0] without mutating a turn, record or profile."""
    result = dict(ctx)
    q = fold(question)
    if ("input_mode" in ctx or everyday_check_in(question) or new_topic(question)
            or len(q) > 420 or _RESTYLE.search(q)):
        return result

    turns = ctx["recent_session_turns"]
    prior = [fold(t["user"]) for t in turns[-4:]]
    source = q if _RECALL.search(q) else ""
    if not source and _LINK.search(q) and (_ANTECEDENT.search(q) or _ACCESS.search(q)):
        source = next((u for u in reversed(prior) if _RECALL.search(u)), "")
    if source and not ctx["relevant_memories"]:
        result["relevant_memories"] = _linked(mind, source)

    # No synthetic claims. Keep actual corrections and the original saved
    # text, including first person, for grounding and the ownership check.
    evidence = prior + [fold(r["text"]) for r in result["relevant_memories"] if not r.get("shared")]
    revised = any(_REVISION.search(u) for u in prior)
    requested = _ANTECEDENT.search(q) or _REVISION.search(q) or _LINK.search(q)
    if (turns and any(_ROLE.search(u) for u in evidence)
            and (requested or revised and (_FOLLOW.search(q) or result["relevant_memories"]))):
        result["recent_session_turns"] = [{k: v for k, v in t.items() if k != "mia"} for t in turns]
    return result
