"""Small, auditable time calculations. No scheduling, NLP service or tool calls."""
from dataclasses import dataclass
import re
from qa.architecture.wet_power import fold

_CLOCK = re.compile(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])")
_WORD = dict(zip(('zero one two three four five six seven eight nine ten eleven twelve '
                  'thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty').split(),range(21)))
_WORD.update(zip("cero un dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince".split(),
                 range(16)))
_DURATION = re.compile(r"\b(\d{1,3}|"+"|".join(_WORD)+r") (?:min|minutos?|minutes?)\b")
_LIMIT = re.compile(r"\b(?:starts?|begins?|due|appointment|deadline|arrive by|need to be|"
                    r"empieza|comienza|cita|llegar a las|debo estar|abre|a mas tardar)\b")
_TRAVEL = re.compile(r"\b(?:takes?|lasts?|trip|travel|walk|journey|dura|tardo|tarda|trayecto|viaje)\b")
_ASK = re.compile(r"\b(?:leave|start out|latest|catch|set off|depart|salir|salgo|partir|mas tarde)\b")
_EARLY = re.compile(r"\b(?:early|earlier|antes|de anticipacion)\b")
_AMBIGUOUS = re.compile(r"\b(?:am|pm|utc|gmt|or|o|not|never|no|aprox\w*|about|roughly|"
                        r"hours?|horas?|each|cada|extra|instead|between|entre|[ap]\.m)\b|"
                        r"[+−/-]\d|\d\s*(?:[.,-]|to|a)\s*\d|\b(?:delayed|delay|later|retraso|tarde por|instead|new time|early by|antes de|after)\b")


@dataclass(frozen=True)
class Check:
    line: str
    expected: str


def deadline(question, recent):
    """Invert one explicit arrival deadline, one transit duration and optional margin."""
    q = fold(question)
    if _AMBIGUOUS.search(q):
        return
    # A follow-up can supply the early-arrival margin only, never a new departure.
    follow = not _CLOCK.search(q) and _EARLY.search(q)
    if follow:
        if not recent or len(_DURATION.findall(q))!=1 or _TRAVEL.search(q):
            return
        base = fold(recent[-1]["user"])
    else:
        base = q
    if (_AMBIGUOUS.search(base) or not _LIMIT.search(base) or not _TRAVEL.search(base)
            or not _ASK.search(base) or len(_CLOCK.findall(base))!=1
            or re.search(r"\b(?:leave|salgo|depart|parto) (?:at |a las )?\d",base)):
        return
    combined = base+" "+q if follow else q
    spans = list(_DURATION.finditer(combined))
    if not 1 <= len(spans) <= 2:
        return
    amounts = []
    for d in spans:
        if re.search(r"\b(?:twenty|thirty|forty|fifty|treinta|cuarenta|cincuenta|y)\s*[- ]$",combined[:d.start()]):
            return
        value = d[1]
        margin = _EARLY.match(combined[d.end():].lstrip())
        amounts.append((int(value) if value.isnumeric() else _WORD[value],bool(margin)))
    if sum(m for _,m in amounts) != len(amounts)-1 or follow and not amounts[-1][1]:
        return
    remainder = _DURATION.sub(" ",_CLOCK.sub(" ",combined))
    if re.search(r"\d",remainder):
        return
    h,m = map(int,_CLOCK.findall(base)[0])
    finish = 60*h+m
    leave = finish-sum(value for value,_ in amounts)
    if leave < 0 or leave//720 != finish//720:
        return
    answer = f"{leave//60:02d}:{leave%60:02d}"
    return Check(f"{h:02d}:{m:02d}"+"".join(f" - {n} min" for n,_ in amounts)+f" = {answer}",answer)


# Only complete two-operand integer equalities, never evaluate code. Approximate,
# chained, quoted, conditional and explicitly disputed equations are out of scope.
_EXACT = re.compile(r"^\s*(-?[0-9]{1,6})\s*([+*/×÷−-])\s*(-?[0-9]{1,6})\s*=\s*(-?[0-9]{1,12})\s*[.!]?\s*$")


def invalid_equation(answer, question):
    if re.search(r"[=\x22«»]|\b(?:wrong|incorrect|error|false|quote|translate|fals[oa]|mal|cita|tradu\w*)\b",
                 fold(question)):
        return False
    for line in answer.splitlines():
        hit = _EXACT.fullmatch(line)
        if hit:
            a, op, b, result = hit.groups()
            a, b, result = int(a), int(b), int(result)
            if op in ("/","÷"):
                if not b or result*b != a:
                    return True
            elif result != (a+b if op=="+" else a-b if op in ("-","−") else a*b):
                return True
    return False
