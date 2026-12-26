"""Bounded conversation cues from live user reports only. No new persistent state."""
import re

from mia_context import terms
from mia_rc_dialogue import fold

_NAME = r"[A-ZÁÉÍÓÚÑ][a-záéíóúñü]{1,23}"
_ITEM = r"[a-záéíóúñü]{2,24}(?: [a-záéíóúñü]{2,24})?"
_LOANS = (
    (rf"({_NAME}) (?:lent me|loaned me|me prestó) (?:his|her|their|the|su|el|la) ({_ITEM})", False),
    (rf"I borrowed (?:the|a|an) ({_ITEM}) from ({_NAME})", False),
    (rf"(?:I lent|I loaned|Le presté a) ({_NAME}) (?:my|the|mi|el|la) ({_ITEM})", True),
    (rf"({_NAME}) borrowed (?:my|the) ({_ITEM})", True),
)
_ANTECEDENT = re.compile(r"\b(?:return\w*|give .{0,20}back|owe|lend|borrow\w*|lent|loan\w*|keep|belong\w*|whose|mine|yours|hers|his|owner|gave|own|mio|tuyo|suya|devol\w*|devuel\w*|prest\w*|duen\w*|quien)\b")


def grounding(question, turns, saved):
    """Direction of a reported loan. Do not turn a loan into proof of title."""
    if len(question)>360 or not _ANTECEDENT.search(fold(question)):
        return ""
    relations = {}
    for text in [*saved, *(x["user"] for x in turns[-4:]), question]:
        if len(text)>360 or any(s in text for s in ('"', '«', '<|', '“')):
            return ""
        if re.search(r"\b(?:actually|instead|correction|wrong|gave|returned|sold|changed|sorry|"
                     r"not|no|but|pero|got back|took back|back now|regalo|correccion|perdon|equivoque)\b",
                     fold(text)):
            return ""
        for clause in re.split(r"[.!]\s*|¿",text):
            if "?" in clause or re.search(r"\b(?:if|si|unless|maybe|perhaps|might|would|could|may|sin|never|but|except|hasta)\b", fold(clause)):
                continue
            if re.search(r"\b(?:devuelv\w*|devolv\w*|back|gave|kept|return\w*|vendi\w*)\b", fold(clause)):
                return ""
            clause=re.split(r" (?:for|para) ",clause.strip())[0]
            for k,(pattern,outgoing) in enumerate(_LOANS):
                if not (m:=re.fullmatch(pattern,clause)):
                    continue
                who,item=m.groups() if k!=1 else (m[2],m[1])
                if fold(who) in {"she","they","he","mia","you","ella","ellos","usted","el"}:
                    return ""
                link = ("user",who) if outgoing else (who,"user")
                if relations.setdefault(item,link)!=link:
                    return ""
    if not 1<=len(relations)<=2:
        return ""
    return "Borrowers return items to lenders. Lending preserves ownership. Reported loans (item: lender -> borrower): " + "; ".join(
        f"{item}: {a} -> {b}" for item,(a,b) in relations.items())


_REVISION = re.compile(r"\b(?:correction|actually|wrong|corrected|changed|instead|sorry|"
                       r"correccion|rectifico|perdon|cambio|equivoque)\b")
_COUNT = re.compile(r"\b(?:\d+|two|three|four|five|six|seven|eight|nine|ten|"
                    r"dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\b")


_WITHDRAW = re.compile(r"\b(?:never|instead|cancel\w*|forget|olvid\w*|descart\w*|wrong)\b")
_RETURN = re.compile(r"\b(?:back to|return(?:ing)? to|volv(?:amos|iendo) a(?:l)?|retom(?:emos|ando))\b")


def _named_question(question, turns, correction_offset):
    """Reconnect a named subject across a distinct, evidenced quantity edit."""
    from mia_foundation_relay import _REPORT, _BULLETIN
    q = fold(question)
    if _REPORT.search(q) or _BULLETIN.search(q):
        return ""
    if _WITHDRAW.search(q) or _REVISION.search(q):
        return ""

    def labels(text):
        return {w for w in terms(text) if len(w) >= 4 and not _COUNT.fullmatch(w)}

    def phrases(text):
        words = [w for w in re.findall(r"\w+", fold(text)) if len(w) >= 4]
        keys = labels(text)
        return {(a,b) for a,b in zip(words, words[1:]) if a != b and {a,b} <= keys}

    # Match the topic in the premise, rather than generic wording shared
    # by two requests. Ambiguous older mentions do not qualify.
    prior = [t["user"].strip() for t in turns[-6:]]
    focus = phrases(question)
    hits = [i for i, text in enumerate(prior) if phrases(text) & focus]
    if len(hits) != 1 or hits[0] >= len(prior)-4:
        return ""
    start = hits[0]
    old = prior[start]
    premise = re.split(r"[.!?¿]", old, 1)[0]
    if (len(old) > 210 or not old.endswith("?") or "<|" in old or not phrases(premise) & focus
            or _COUNT.search(fold(old)) or _REVISION.search(fold(old))):
        return ""

    later = [fold(t) for t in prior[start+1:]]
    # Position in the visible four stays fixed even if folding an accent
    # introduces whitespace or two turns have the same normalized text.
    edit = len(later) - 4 + correction_offset
    correction = later[edit]
    # Require the quantity to modify the same named subject as in a
    # preceding count, not a date, time or an unrelated correction.
    if not edit or labels(old) & labels(correction):
        return ""
    counted = later[edit-1]
    if not _COUNT.search(counted) or not labels(counted) & labels(correction):
        return ""
    if any(_WITHDRAW.search(t) or (_REVISION.search(t) and i != edit)
           for i,t in enumerate(later)):
        return ""
    # A negative imperative may refer to the old topic by pronoun.
    if any(re.search(r"\b(?:do not|don't|don’t|no longer)\b|(?:^|[.!?]\s+)no\b", t)
           for t in later):
        return ""
    if len(later) > 4:
        # Never bridge across an omitted statement. Only a short count
        # question may accompany the restored premise in the user window.
        if edit != 1 or not counted.endswith("?") or len(counted) > 180 or "<|" in counted:
            return ""
        return old + "\n" + prior[start+1]
    return old


def _resume_question(question, turns, revisions):
    """Recover an explicit topic after a separate count correction, never a bare pronoun."""
    if len(revisions) != 1 or not _COUNT.search(revisions[0]):
        return ""
    recent = [fold(t["user"]) for t in turns[-4:]]
    at = recent.index(revisions[0])
    if any(_WITHDRAW.search(t) for t in recent):
        return ""
    q = fold(question).replace("’", "'")
    if _WITHDRAW.search(q) or re.search(r"\b(?:no|not|nunca)\b|n't\b", q):
        return ""
    if _RETURN.search(q):
        restored = _named_question(question, turns, at)
        if restored:
            return restored
    if not any(_COUNT.search(t) for t in recent[:at]) or any(
            re.search(r"\b(?:no|not)\b", t) for t in recent):
        return ""
    refs = re.findall(r"\b(?:this|that|esta|este|esa|ese) ([a-z]{4,})\b", fold(question))
    if len(refs) != 1 or refs[0] in {"other", "same", "time", "name", "otra", "otro", "mismo", "nombre"}:
        return ""
    ref = refs[0]
    hits = [t["user"] for t in turns[-6:] if ref in re.findall(r"\w+", fold(t["user"]))]
    if len(hits) != 1 or hits[0] in [t["user"] for t in turns[-4:]]:
        return ""
    old = hits[0].strip()
    if (len(old)>210 or not old.endswith("?") or "<|" in old or
            re.search(r"\d", old) or _REVISION.search(fold(old))):
        return ""
    # Retain the correction veto for a potential update to this premise.
    def significant(text):
        return {w for w in terms(text) if len(w)>3}
    return "" if significant(old) & significant(revisions[0]) else old


def anchor(question, turns, saved):
    """One older user turn with a lexical bridge to the current topic."""
    if len(turns)<=4 or len(question)>420:
        return ""
    revisions = [fold(t["user"]) for t in turns[-4:]
                 if _REVISION.search(fold(t["user"]))]
    if revisions:
        return _resume_question(question, turns, revisions) if not saved else ""
    def keys(text):
        return {w for w in terms(text) if len(w)>3} - set("what does have each about some where could with would should your this that para como esta aqui cuando ahora cuales".split())
    focus=keys(question)
    if re.search(r"\b(it|those|both|that|them|she|he|his|her|ellos|ella|eso|cada|ambos|uno|cual|mismo)\b", fold(question)):
        focus |= keys(turns[-1]["user"])
        for s in saved:
            focus |= keys(s)
    for item in reversed(turns[-6:-4]):
        text=item["user"]
        if 0<len(text)<=210 and "<|" not in text and keys(text)&focus:
            return text
    return ""
