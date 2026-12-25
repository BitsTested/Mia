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


def _resume_question(question, turns, revisions):
    """Recover an explicit topic after a separate count correction, never a bare pronoun."""
    if len(revisions) != 1 or not _COUNT.search(revisions[0]):
        return ""
    recent = [fold(t["user"]) for t in turns[-4:]]
    at = recent.index(revisions[0])
    if not any(_COUNT.search(t) for t in recent[:at]):
        return ""
    if any(re.search(r"\b(?:no|not|never|instead|cancel\w*|forget|olvid\w*|descart\w*|wrong)\b",
                     fold(t["user"])) for t in turns[-4:]):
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
