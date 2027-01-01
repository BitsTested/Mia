"""Research ablation. Limit the evidence cue to two explicit, reciprocal loans."""
from contextlib import contextmanager
import re
from unittest.mock import patch
from mia_foundation_facts import _ITEM, _NAME
from mia_rc_dialogue import fold
import mia_foundation

_PERSON=rf"(?:{_NAME}|The [a-z]{{2,24}})"
_GIVING = (
    rf"(?P<person>{_PERSON}) borrowed my (?P<out>{_ITEM}) and lent me (?:her|his|their) (?P<inc>{_ITEM})",
    rf"I lent (?P<person>{_NAME}) my (?P<out>{_ITEM}) and (?:he|she|they) lent me (?:his|her|their) (?P<inc>{_ITEM})",
    rf"Le presté mi (?P<out>{_ITEM}) a (?P<person>{_NAME}) y (?:ella|él) me prestó su (?P<inc>{_ITEM})",
    rf"(?P<person>{_NAME}) me prestó su (?P<inc>{_ITEM}) y yo le presté mi (?P<out>{_ITEM})",
)


def exchange(context, question):
    previous=context["recent_session_turns"]
    if not 1<=len(previous)<=2 or context["relevant_memories"] or context["knowledge"]:
        return ""
    source=previous[0]["user"]
    if len(source)>240 or len(question)>250:
        return ""
    sentence=source.partition(".")[0]
    if not re.search(r"\b(?:back|return\w*|owe|devol\w*|devuel\w*|prestado|borrowed)\b",fold(question)):
        return ""
    rest=" ".join([source[len(sentence):],*(p["user"] for p in previous[1:]),question])
    if re.search(r"\b(?:correction|actually|sorry|instead|not|never|rectifico|no|nunca|equivoque|perdon|regalo|sold|gift|si|if)\b",fold(rest)):
        return ""
    for form in _GIVING:
        match=re.fullmatch(form,sentence)
        if match and match["out"]!=match["inc"] and fold(match["person"]) not in {"you","i","she","he","ella","mia","they","el"}:
            return (f'Original loans. {match["person"]} received your {match["out"]}. '
                    f'You received the {match["inc"]}. Each borrower returns what they received.')
    return ""


@contextmanager
def trial():
    original=mia_foundation.messages
    def grounded(question,context):
        messages,risk=original(question,context)
        if not risk and (link:=exchange(context,question)):
            messages[-1]["content"]+="\n"+link
        return messages,risk
    with patch.object(mia_foundation,"messages",grounded):
        yield
