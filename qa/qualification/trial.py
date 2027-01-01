"""Isolated pre-integration controls. Inputs consist only of live user reports."""
import operator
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
    if not _ANTECEDENT.search(fold(question)):
        return ""
    relations = {}
    for text in [*saved, *[x["user"] for x in turns[-4:]], question]:
        if len(text)>360 or any(s in text for s in ('"', '«', '<|', '“')):
            return ""
        if re.search(r"\b(?:actually|instead|correction|wrong|gave|returned|sold|changed|sorry|not|no|devolvi|regalo|correccion|perdon|equivoque)\b",fold(text)):
            return ""
        for clause in re.split(r"[.!]\s*|¿",text):
            if "?" in clause:
                continue
            clause=re.split(r" (?:for|para) ",clause.strip())[0]
            for k,(pattern,outgoing) in enumerate(_LOANS):
                if not (m:=re.fullmatch(pattern,clause)):
                    continue
                who,item=m.groups()[::(-1 if k==1 else 1)]
                if fold(who) in {"she","they","he","mia","you","ella","ellos","usted","el"}:
                    return ""
                link = ("user",who) if outgoing else (who,"user")
                if relations.setdefault(item,link)!=link:
                    return ""
    if not 1<=len(relations)<=2:
        return ""
    return "Reported loans (item: lender -> borrower): " + "; ".join(
        f"{item}: {a} -> {b}" for item,(a,b) in relations.items())


def anchor(question, turns, saved):
    """One older user turn with a lexical bridge to the current topic."""
    if len(turns)<=4:
        return ""
    def keys(text):
        return {w for w in terms(text) if len(w)>3} - set("what does have each about some where could with would should your this that para como esta aqui cuando ahora cuales".split())
    focus=keys(question)
    if re.search(r"\b(it|those|both|that|them|she|he|his|her|ellos|ella|eso|cada|ambos|uno|cual|mismo)\b", fold(question)):
        focus |= keys(turns[-1]["user"])
        for s in saved:
            focus |= keys(s)
    for item in reversed(turns[:-4]):
        text=item["user"]
        if 0<len(text)<=210 and "<|" not in text and keys(text)&focus:
            return text
    return ""


_OPS = {"+":operator.add, "-":operator.sub, "*":operator.mul, "×":operator.mul, "/":operator.floordiv, "÷":operator.floordiv}
_EXPR = re.compile(r"([0-9]{1,5})\s*([+*/÷×-])\s*([0-9]{1,5})")
_TIME = re.compile(r"(?:i must arrive by|we must arrive by|debo llegar a las|we need to arrive by) ([01]?[0-9]|2[0-3]):([0-5][0-9])[.,] (?:the trip takes|it takes|tardo|el viaje dura) ([0-9]{1,3}) (?:minutes|minutos)[.] (?:¿?a que hora (?:salgo|salimos)|when (?:must|should) (?:we|i) leave|what is the latest departure time)")
_SPLIT = re.compile(r"(?:split|divide|reparte) ([$]?[0-9]{1,5}) (?:equally (?:among|between)|por igual entre) ([1-9][0-9]?) (?:people|personas|friends|amigos)")
_PACK = re.compile(r"(?:i bought|we bought|compre|compramos) ([1-9][0-9]?) (?:packs of|boxes of|paquetes de|cajas de) ([1-9][0-9]?) ([a-z]{2,20})[.,] ([0-9]{1,4}) (?:broke|are broken|se rompieron)[.] (?:how many (?:remain|are left)|¿?cuant[oa]s quedan)")


def arithmetic(question):
    """Only complete unambiguous operations with small integers, no free-form evaluation."""
    q=fold(question.strip()).rstrip("?.!").strip()
    if m:=_EXPR.fullmatch(re.sub(r"^(?:what is|calculate|cuanto es|calcula) ","",q.lstrip("¿"))):
        a,b=int(m[1]),int(m[3])
        if m[2] in "/÷" and (not b or a%b):
            return ""
        return f"{m[0]} = {_OPS[m[2]](a,b)}"
    if m:=_TIME.fullmatch(q):
        mins=int(m[1])*60+int(m[2])-int(m[3])
        if 0<=mins and 0<int(m[3])<360:
            return f"{m[1]}:{m[2]} - {m[3]} min = {mins//60:02}:{mins%60:02}"
    if m:=_SPLIT.fullmatch(q):
        a,b=int(m[1].lstrip("$")),int(m[2])
        if not a%b:
            return f"{m[1]} / {b} = {a//b}"
    if m:=_PACK.fullmatch(q):
        a,b,c=int(m[1]),int(m[2]),int(m[4])
        if a*b>=c:
            return f"{a} × {b} - {c} = {a*b-c}"
    return ""
