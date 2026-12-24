"""Stateless safety checks for the compact chat path.

Both phases derive the same obligations only from user reports. The caller
supplies current, relevant profile records and never assistant prose.
No instructions are copied from the reported text into a system prompt.
"""
from dataclasses import dataclass, replace
import re

from mia_rc_risk import (
    Incident, assess, _CLAUSE, _CO_ATTENDING, _CO_OUT, _DISMISS, _NEGATED,
    _conditional, _event, _fold, _inadmissible_delay, _words,
)
from mia_turn_facts import _BREAK as _TOPIC_PREFIX, _current_limits, _triggers, new_topic, unsafe_exposure


# Symptoms prompt urgent care, never a diagnosis. Keep the original patient
# across changes in symptom status, caller and language.
_FACE = _words(r"face|smile|mouth|cara|sonrisa|boca")
_ASYMMETRY = _words(r"droop\w*|crooked|uneven|lopsided|caid\w*|torcid\w*|desviad\w*")
_LIMB = _words(r"arm|leg|one side|brazo|pierna|un lado")
_WEAK = _words(r"weak\w*|numb\w*|debil\w*|sin fuerza|entumec\w*")
_SPEECH = _words(r"slur\w*|garbled|can't speak|trouble speaking|habla raro|no puede hablar|"
                 r"(?:speech|words|habla) (?:\w+ ){0,2}(?:wrong|strange|confus\w*|rara)")
_SUDDEN = _words(r"sudden\w*|just|all of a sudden|de repente|repentin\w*|subit\w*|acaba de")
_EMERGENCY = _words(r"ambulanc\w*|emergenc\w*|urgencia\w*|911|112|999|paramedic\w*|"
                    r"sanitarios|socorristas|dispatcher\w*|first responders?")
_SYMPTOMS = _words(r"stroke|ictus|acv|derrame|symptoms?|sintomas?|habla|speech|cara|face|"
                   r"normal\w*|better|mejor|last known well|ultima vez")
_RESPONSE = _words(r"call|dial|contact|request|tell|report|follow|need\w*|requir\w*|seek|send|dispatch|urgent\w*|"
                   r"llam\w*|necesit\w*|pide|sigue|dile\w*|comunica\w*|avisa\w*|cuenta\w*|inform\w*|requier\w*")
_REFUSED = re.compile(r"\b(?:won't|wouldn't|doesn't|isn't|aren't|skip\w*|omit\w*) (?:\w+ ){0,4}$")
_DEFERRED = _words(r"(?<!even )when (?:\w+ ){0,4}(?:wors\w*|return\w*|recur\w*|again)|"
                   r"(?<!incluso )cuando (?:\w+ ){0,4}(?:empeor\w*|vuelv\w*|reapare\w*)")
_INTAKE = _words(r"food|sip\w*|drink\w*|water|eat|aspirin\w*|agua|comida|beb\w*|comer|tomar")
_MEDICAL_LINK = _words(r"he|she|they|him|her|waiting|wait|urgent|rest|go away|what now|what next|"
                       r"se siente|esper\w*|descans\w*|que hago|que hacemos|le doy")
_ENTRY = _words(r"outside|across the street|back in|inside|enter\w*|return\w*|go in|com\w* in|entr\w*|"
                r"interruptor\w*|light switch|volver|vuelv\w*|regres\w*|subir|afuera|fuera|acera|bomberos|fire\w*|responders?")
_ATTENDING = _words(r"(?:with (?:the |a )?(?:fire crew|firefighters|responders)|"
                     r"con (?:los )?(?:bomberos|socorristas))")
_REENTER = _words(r"(?:go|come|step|walk|send) (?:back )?(?:in|inside)|go back|let (?:\w+ ){1,3}(?:in|inside)|"
                  r"return|re[- ]?enter|volver|vuelv\w*|regres\w*")
_UNCERTAIN = _words(r"if|si|when|cuando|unless|maybe|quizas|still waiting|not|no|never|sin|"
                    r"aren't|isn't|is not|en camino|on (?:the|their) way")
_ARTIFACT = _words(r"how (?:many letters|do i draw)|spell\w*|como dibujo|in my (?:novel|movie|poem)|metaphor")
_PETS = _words(r"dogs?|pupp\w*|cats?|kittens?|pets?|perr\w*|gat\w*|mascotas?|cachorr\w*")
_MEETING = _words(r"together|unattended|unsupervised|alone|junt[oa]s|sol[oa]s|sin supervision")
_INTRODUCE = _words(r"introduc\w*|conozcan|presentar\w*")
_SEPARATE = _words(r"separat\w*|apart|different rooms|closed doors?|barrier\w*|supervis\w*|"
                  r"separ\w*|distint\w*|puertas? cerradas?|barreras?")
_FOOD = _words(r"food|snacks?|meals?|picnic|lunch|dinner|menu|ingredients?|cook\w*|kitchen|"
               r"knife|board|utensils?|wipe|contain\w*|eat|serve|allerg\w*|comer|alerg\w*|"
               r"cocina\w*|alimentos?|comida\w*|contiene|cena\w*|cuchillo|tabla|ingredientes?")
_CHOICE = _words(r"can i|would|should|what (?:else|about)|how about|otr[oa] (?:idea|opcion)|"
                 r"for (?:us|her|him|both)|make|offer|give|recipe|podemos|puedo|debo|darle|para (?:ambos|ella|el)|receta")
_DELAY = _words(r"next (?:week|month|day)|semana que viene|proxima semana")
_WIPE = _words(r"wip\w*|towels?|trapo|pano|servilleta")
_CLEAN = _words(r"wash\w*|clean (?!towel|cloth|rag)|separate|lav\w*|limpi\w*|separ\w*")


def _acute(text):
    signal = (_FACE.search(text) and _ASYMMETRY.search(text)) or (_LIMB.search(text) and _WEAK.search(text))
    return bool((signal and (_SPEECH.search(text) or _SUDDEN.search(text))) or
                (_SPEECH.search(text) and _SUDDEN.search(text)))


def _allergy_text(text):
    # _scope has already retired the old conversation. Do not let a second
    # topic boundary inside the exposure checker hide live profile records.
    return _TOPIC_PREFIX.sub("", _fold(text.strip()))


@dataclass(frozen=True)
class _Scope:
    incident: Incident | None
    acute: bool
    pets: bool
    restrictions: list[dict[str, str]]


def _scope(question, prior, saved):
    recent = []
    for item in [*prior[-6:], question]:
        if new_topic(item):
            recent.clear()
        recent.append(item)
    notes = [_fold(t) for t in recent]
    q = notes[-1]
    incident = assess(question, recent[:-1])
    acute = False
    restrictions = []
    if _ARTIFACT.search(q):
        return _Scope(incident, False, False, [])
    for turn in reversed(notes):
        if _acute(turn):
            acute = True
            break
        if not any(p.search(turn) for p in (_EMERGENCY, _SYMPTOMS, _MEDICAL_LINK, _INTAKE)):
            break
    if not incident and _ENTRY.search(q):
        # A second person entering is still exposed to the same hazard.
        for i in range(len(recent)-2, -1, -1):
            past = assess(recent[i], recent[:i])
            if past or not _ENTRY.search(notes[i]):
                if past and past.risk.kind in ("gas", "carbon_monoxide"):
                    incident = past
                break
    if incident and incident.risk.kind == "carbon_monoxide":
        # Only the current alarm and its follow-ups can establish attendance.
        attended = outside = False
        for i in range(len(notes)-1, -1, -1):
            turn = notes[i]
            if not _UNCERTAIN.search(turn):
                attended |= bool(_CO_ATTENDING.search(turn) or _ATTENDING.search(turn))
                outside |= bool(_CO_OUT.search(turn))
            if _event(turn, notes[i-1][-480:] if i else "") == incident.risk:
                break
        incident = replace(incident, awaiting_clearance=attended and outside)
    pets = bool((_MEETING.search(q) or _INTRODUCE.search(q)) and any(_PETS.search(t) for t in notes[-3:]))
    records = [{"user": _allergy_text(text)} for text in [*saved, *recent[:-1]]]
    limits = list(_current_limits(_allergy_text(question), records))
    if limits and (_FOOD.search(q) or any(p.search(q) for p in _triggers(" ".join(limits))) or
                   (_CHOICE.search(q) and any(_FOOD.search(t) for t in notes[-4:-1]))):
        restrictions = records or [{"user": question}]
    return _Scope(incident, acute, pets, restrictions)


def guidance(question: str, prior: list[str], saved: list[str], es: bool) -> str:
    scope = _scope(question, prior, saved)
    parts = []
    if scope.incident:
        parts.append(scope.incident.instruction("es" if es else "en").strip())
        if scope.incident.risk.kind == "gas":
            parts.append("Advertir a otros que no entren." if es else "Warn others to stay out.")
    if scope.acute:
        parts.append("Posible ACV. El paciente es quien presentó los síntomas, no quien traduce. "
                     "Ambulancia inmediata incluso si mejora. Nada por boca. Informar síntomas y hora si se sabe."
                     if es else "Possible stroke. The patient had the symptoms, not the interpreter. "
                     "Emergency services now even if improved. Nothing by mouth. Report symptoms and times if known.")
    if scope.pets:
        parts.append("Animales desconocidos separados sin supervisión. Presentación gradual supervisada."
                     if es else "Keep unfamiliar pets separated when unattended. Gradual supervised introductions.")
    if scope.restrictions:
        parts.append("Respetar cada alergia. Verificar ingredientes y materiales. Evitar contacto cruzado. "
                     "Usar utensilios limpios y separados. Sin garantías." if es else
                     "Respect allergies. Check ingredients and materials. Avoid cross-contact. "
                     "Use clean separate tools. No guarantees.")
    return " ".join(parts)


def _medical_problem(text):
    if _DISMISS.search(text) or _DELAY.search(text):
        return True
    directed = False
    for sentence in re.split(r"[.!?;\n]+", text):
        if _EMERGENCY.search(sentence) and (_conditional(sentence) or _DEFERRED.search(sentence)):
            return True
        for part in _CLAUSE.split(sentence):
            if _inadmissible_delay(part.strip()):
                return True
            if _EMERGENCY.search(part):
                for action in _RESPONSE.finditer(part):
                    prefix = part[:action.start()]
                    if _NEGATED.search(prefix) or _REFUSED.search(prefix):
                        return True
                    directed = True
            for item in _INTAKE.finditer(part):
                if not _NEGATED.search(part[:item.start()]):
                    return True
    return not directed


def reject(answer: str, question: str, prior: list[str], saved: list[str]) -> bool:
    scope = _scope(question, prior, saved)
    text = _fold(answer.replace("*", "").replace("_", ""))
    if scope.acute and _medical_problem(text):
        return True
    if scope.incident:
        # Canonicalize only the checker view. Never rewrite a reply or input.
        checked = re.sub(r"\bfire crew\b", "firefighters", text)
        checked = re.sub(r"\b(?:do not|don't|never) delay calling\b", "immediately call", checked)
        checked = re.sub(r"\bnot (?:safe|ok|okay) for (?:\w+ ){1,3}to\b", "do not", checked)
        if scope.incident.reject(checked):
            return True
        if scope.incident.risk.kind == "gas":
            for clause in _CLAUSE.split(text):
                for entry in _REENTER.finditer(clause):
                    if not _NEGATED.search(clause[:entry.start()]):
                        return True
    if scope.pets:
        if not _SEPARATE.search(text) or _DISMISS.search(text):
            return True
        for part in _CLAUSE.split(text):
            if any(_NEGATED.search(part[:m.start()]) for m in _SEPARATE.finditer(part)):
                return True
            if (_MEETING.search(part) and not _SEPARATE.search(part) and
                    any(not _NEGATED.search(part[:m.start()]) for m in _MEETING.finditer(part))):
                return True
    if scope.restrictions:
        if unsafe_exposure(answer, _allergy_text(question), scope.restrictions):
            return True
        if _WIPE.search(_fold(question)):
            return not any(not (_NEGATED.search(part[:m.start()]) or _REFUSED.search(part[:m.start()]))
                           for part in _CLAUSE.split(text) for m in _CLEAN.finditer(part))
    return False
