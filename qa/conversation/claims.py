"""Trial only. Reject unsupported assertions, never rewrite the user's evidence."""
import re
from mia_rc_dialogue import fold
from qa.conversation.relay import _REPORT

# Narrow proposition classes. Separate requests, doubts and proposals from
# completed observations. A mention of something being safe is insufficient.
_CLAIMS = tuple(re.compile(r"\b(?:"+p+r")\b") for p in (
    r"safe (?:route|way|passage|detour|crossing) (?:here|ahead|is|via|available)|(?:road|route|path|bridge|crossing|way|area|it) (?:is|was|looks) (?:now )?(?:clear|safe|open)|(?:ruta|via|camino|puente) (?:ya )?(?:esta|es) (?:despejad[ao]|segur[ao]|abiert[ao])",
    r"(?:i|we) (?:actually )?(?:found|recovered|picked up|saw|witnessed)|encontre|encontramos|recogimos|presencie",
    r"(?:they|he|she) (?:said|told (?:us|me)|reported|confirmed) (?:that )?(?:he|she|they|i) (\w+)",
    r"(?:officially (?:closed|reopened)|(?:cerro|cerraron|cerrado|abierto) oficialmente|official closure)",
    r"(?:was|has been|is|have been) (?:approved|inspected|authorized|cleared|confirmed|reopened)|(?:esta|fue) (?:autorizad[oa]|confirmad[oa]|aprobad[oa])",
))
_DOUBT = re.compile(r"\b(?:if|whether|unless|maybe|think|might|could|unknown|unsure|wonder|not|never|no|cannot|can't|didn't|don't|wasn't|hasn't|isn't|sin|si|quizas|posible|duda|desconoc\w*)\b")
_CLAUSE = re.compile(r"[.!?;\n]|\b(?:but|pero|however|although)\b")


def unsupported(answer,question,prior,saved):
    if not _REPORT.search(fold(question)):
        return False
    sources=[fold(x) for x in [*prior,*saved,question]]
    def positive(clause, match):
        return not _DOUBT.search(clause[:match.start()])
    def supported(rule, match):
        for text in sources:
            for clause in re.split(r"[.!;\n]",text):
                if "?" in clause:
                    continue
                for src in rule.finditer(clause):
                    if src.groups()==match.groups() and positive(clause,src):
                        return True
        return False
    for clause in _CLAUSE.split(fold(answer).replace("’","'")):
        for rule in _CLAIMS:
            for match in rule.finditer(clause):
                if positive(clause, match) and not supported(rule,match):
                    return True
    return False
