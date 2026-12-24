"""Exact arithmetic evidence for small, self-contained questions. No expression evaluation."""
import operator
import re

from mia_rc_dialogue import fold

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


_CLOCK = r"(?:[01]?\d|2[0-3]):[0-5]\d"
_RANGE = re.compile(rf"(?:from|desde|de) ({_CLOCK}) (?:to|until|hasta|a) ({_CLOCK})")
_SLOTS = re.compile(r"\b(?:open|free|available) from (\d{1,2}) (?:to|until|till) (\d{1,2})\b")
_LATE = re.compile(r"\b(?:can't|cannot|won't|can not) (?:come|arrive|start|be there) before half past (\d{1,2})\b")


def check(question):
    if len(question)>360:
        return ""
    q=fold(question.strip()).replace("’","'")
    if direct:=arithmetic(q):
        return direct
    if re.fullmatch(r"(?:how many minutes|how long|¿?cuantos minutos|¿?cuanto tiempo) (?:is it |hay )?"+_RANGE.pattern+r"[?]?",q):
        a,b=_RANGE.search(q).groups()
        def minutes(t):
            h,m=map(int,t.split(":"))
            return 60*h+m
        if minutes(b)>minutes(a):
            return f"Same day: {minutes(b)-minutes(a)} minutes."
    if (re.search(r"\b(?:fit|enough time|have time|work)\b",q) and re.search(r"\b(?:a whole|a full|one|an) hour\b",q)
            and (window:=_SLOTS.search(q)) and (late:=_LATE.search(q))
            and len(_LATE.findall(q))==1 and len(_SLOTS.findall(q))==1
            and len(re.findall(r"\d+",q))<=5
            and not re.search(r"\b(?:extra|longer|extended|extends|extension|later|early|changed|closed|not open|not free|not available|am|pm|noon|midnight|unless|if|minutes?|instead|correction|actually|but now)\b|:",q)):
        a,b=map(int,window.groups())
        c=int(late[1])
        if 1<=a<=c<b<=12:
            diff=60*(b-c)-30
            return f"Upper bound from {c}:30 to {b}:00 = {diff} minutes. Requested duration 60 minutes."
    return ""
