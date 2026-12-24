"""User-report view of an existing private record. No persistent state.

Ported from the isolated Phase II ownership experiment. Uncertain grammar,
hypotheticals, quotes and mixed perspectives keep their original wording.
"""
from dataclasses import dataclass
import re

from mia_rc_dialogue import fold


@dataclass(frozen=True)
class Claim:
    speaker: str
    subject: str
    owner: str
    action: str
    object: str
    when: float | None
    source: str
    status: str
    raw: str
    text: str


# Only transform known forms. Accent distinctions matter (e.g. deje and dejé).
_ES = dict(pair.split("/") for pair in (
    "tengo/tienes soy/eres estoy/estás voy/vas hago/haces vivo/vives "
    "estudio/estudias trabajo/trabajas viajo/viajas camino/caminas corro/corres "
    "practico/practicas toco/tocas juego/juegas leo/lees uso/usas llevo/llevas "
    "guardo/guardas quiero/quieres prefiero/prefieres necesito/necesitas "
    "fui/fuiste estuve/estuviste tuve/tuviste hice/hiciste guardé/guardaste "
    "presté/prestaste entregué/entregaste traje/trajiste di/diste devolví/devolviste recibí/recibiste regalé/regalaste "
    "compré/compraste dejé/dejaste puse/pusiste llevé/llevaste elegí/elegiste "
    "coloqué/colocaste escondí/escondiste perdí/perdiste encontré/encontraste "
    "empaqué/empacaste reservé/reservaste pagué/pagaste conseguí/conseguiste pedí/pediste nací/naciste aprendí/aprendiste escribí/escribiste visité/visitaste"
).split())
_ROLES = {"i am":"you are", "i was":"you were", "i'm":"you're", "i've":"you've", "i'll":"you'll", "i":"you",
          "my":"your", "mine":"yours", "myself":"yourself", "yo":"tú", "mi":"tu", "mis":"tus", **_ES}
_PERSON = re.compile(r"\b(?:" + "|".join(_ROLES) + r")\b", re.I)
_QUOTE = re.compile(r'"[^"]*"|“[^”]*”|«[^»]*»|(?<!\w)\x27[^\x27]*\x27(?!\w)')
_CONDITIONAL = re.compile(r"\b(?:if|might|suppose|imagine|could|would|unless|maybe|perhaps|"
                          r"si|podria\w*|sup[oó]n\w*|imagina\w*|quizas?|tal vez)\b")
_QUOTED = re.compile(r"\b(?:said|told|wrote|says|quote|reads?|dijo|escribio|dice|cita)\s*[:,]")
_REPORTERS = {"user", "operator", "director", "user_correction", "approved_preference", "confirmed_transcript"}
_EN_ACTION = re.compile(r"\bi(?:'ve|'ll)?\s+(?:(?:usually|often|always|sometimes|just|also|have|recently)\s+){0,2}([a-z]+)\b", re.I)
_POSSESSIVE = re.compile(r"\b(?:my|mine|mi|mis)\b",re.I)
_CONTENT = re.compile(r"[a-z]{3,}")
_NOISE = set(("your yours mine the for inside that which was are have donde los las con del una sus "
              "para mis you user first esta you and como who what why how where when earlier now "
              "where did how desde uso tengo ayer was user presente").split())


def _words(value):
    return set(_CONTENT.findall(fold(value))) - _NOISE


def report(text, *, source="user", when=None):
    """Create an addressable view. 'Reported' does not verify a physical event."""
    value = text.replace("’", "'")
    user = source in _REPORTERS
    speaker = "user" if user else "software" if source=="observed_tool" else "other"
    status = "observed" if source=="observed_tool" else "unverified"
    actor = owner = "unknown"
    action = obj = ""
    rendered = value
    if user:
        if _CONDITIONAL.search(fold(value.replace("sí","yes"))):
            status = "hypothetical"
        elif not (_QUOTE.search(value) or _QUOTED.search(fold(value)) or
                  re.search(r'[?¿"«“]|\b(?:you|your|usted|tú|tu|tus)\b', value, re.I)):
            status = "reported"
            if _POSSESSIVE.search(value):
                owner = "user"
            en = _EN_ACTION.search(value)
            # Several Spanish verbs are also nouns (e.g. "mi estudio").
            es = next((m for m in _PERSON.finditer(value) if m[0].lower() in _ES
                       and not re.search(r"\b(?:mi|mis|el|un|del|este|ese|su|al) $",value[:m.start()],re.I)
                       and not (m[0].lower() in {"trabajo","estudio","juego","uso"}
                                and re.search(r"\b(?:mi|mis|el|un|este|ese|su) \w+ $",value[:m.start()],re.I))), None)
            if en or es:
                actor = "user"
                action = en[1].lower() if en else es[0].lower()
                obj = value[(en or es).end():].strip(" .")
            elif owner=="user":
                # A possessive alone cannot identify the person who performed an action.
                obj = re.split(r"\s+(?:is|was|are|está|es|son|se llama)\b", value, 1, flags=re.I)[0]
            def address(m):
                if m[0].lower() in _ES and (not es or es.start()!=m.start()):
                    return m[0]
                word = _ROLES[m[0].lower()]
                return word.capitalize() if m.start()==0 else word
            if actor=="user" or owner=="user":
                rendered = _PERSON.sub(address, value)
    return Claim(speaker,actor,owner,action,obj,when,source,status,text,rendered)


_FIRST = re.compile(r"^(?:yes[, ]+|si[, ]+)?(?:i did|it was me|me|yo|fui yo|yo fui)(?:,.*)?$")
_EITHER = re.compile(r"\b(?:you or (?:me|i)|(?:me|i) or you|tu o yo|yo o tu)\b")


def ownership_issue(answer, claims, question=""):
    """Flag a narrow set of speaker reversals, exempting quoted material."""
    if not claims:
        return ""
    clean = _QUOTE.sub(" ",answer.replace("’","'")).replace("*","")
    for clause in re.split(r"[.!?;\n]", clean):
        if _CONDITIONAL.search(fold(clause.replace("sí","yes"))):
            continue
        words = _words(clause)
        for c in claims:
            if c.speaker!="user" or c.status!="reported":
                continue
            # On a binary attribution question the object is often elided. Only bind
            # an unqualified answer to a single report that actually names its actor.
            if len(claims)==1 and c.subject=="user" and _EITHER.search(fold(question)):
                short=fold(clause.strip())
                if (_FIRST.fullmatch(short)
                        or re.match(r"^i (?:also )?"+re.escape(c.action)+r"(?: it| them)?$",short)
                        or (c.action in _ES and re.match(
                            r"^(?:yo )?(?:(?:se|l[oa]s?|le) ){0,2}"+re.escape(c.action)+r"(?: yo)?$",
                            clause.strip(),re.I))):
                    return "ownership_mismatch"
            if not words & _words(c.object):
                continue
            if c.owner=="user" and any(_words(clause[m.end():].split(",")[0]) & _words(c.object)
                                       for m in _POSSESSIVE.finditer(clause)):
                return "ownership_mismatch"
            if c.subject=="user" and (
                    any(m[1].lower()==c.action for m in _EN_ACTION.finditer(clause))
                    or (c.action in _ES and re.search(r"\b"+re.escape(c.action)+r"\b",clause,re.I))):
                return "ownership_mismatch"
    return ""
