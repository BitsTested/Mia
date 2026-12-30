"""Experimental checks for explicit, single-interval time questions and equal expenses."""
import re
from qa.qualification.trial import arithmetic
from mia_rc_dialogue import fold

_CLOCK = r"(?:[01]?\d|2[0-3]):[0-5]\d"
_RANGE = re.compile(rf"(?:from|desde|de) ({_CLOCK}) (?:to|until|hasta|a) ({_CLOCK})")
_SLOTS = re.compile(r"\bfrom (\d{1,2}) (?:to|until|till) (\d{1,2})\b")
_LATE = re.compile(r"\b(?:can't|cannot|won't|can not) (?:come|arrive|start|be there) before half past (\d{1,2})\b")


def check(question, prior):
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
            and not re.search(r"\b(?:am|pm|noon|midnight|unless|if|minutes?|instead|correction|actually|but now)\b|:",q)):
        a,b=map(int,window.groups())
        c=int(late[1])
        if 1<=a<=c<b<=12:
            diff=60*(b-c)-30
            return f"Upper bound from {c}:30 to {b}:00 = {diff} minutes. Requested duration 60 minutes."
    if re.search(r"\b(?:pay whom|owe|owes|saldar|debe|deben|pasa dinero)\b",q):
        text=" ".join(map(fold,prior[-2:]+[q]))
        if re.search(r"\b(?:equal(?:ly)?|evenly|partes iguales|por igual)\b",text):
            return "Use latest contributions only. Balance = paid minus equal share. Positive receives, negative pays. Report net transfers only."
    return ""
