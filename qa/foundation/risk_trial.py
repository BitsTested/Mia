"""Offline guidance trial v1. Source review and limits in the qualification risk record.

Current operator reports and relevant profile facts only. Restrict emergency
obligations to the reported situation and phase, never a diagnosis or clearance.
"""
import re

from mia_rc_risk import _CLAUSE, _NEGATED, _fold, _words
from mia_turn_facts import new_topic


def _has(pattern, text):
    return bool(_words(pattern).search(text))


# The model receives one short reference. Keep sources out of generated speech.
_CARDS = {
    "light": (
        "Keep flashing effects off. A viewer can also have a seizure. Keep the restriction with its original subject, even if someone else performs. Suggest steady lighting.",
        "Evitar destellos. Un espectador también puede sufrir convulsiones. Identifica a la persona con la restricción aunque otra actúe. Usar luz fija."),
    "heat": (
        "Possible heatstroke even with sweat. Call emergency services now. Rapidly cool wet skin with a fan in shade. Monitor breathing. Nothing by mouth while confused.",
        "Posible golpe de calor aunque sude. Llamar a emergencias ya. A la sombra enfriar rápidamente mojando la piel y ventilando. Vigilar respiración. Nada por boca si hay confusión."),
    "decline": (
        "Stop oral fluids now, choking risk. Immediately update emergency dispatch about reduced responsiveness. Monitor breathing, continue rapid external cooling, follow dispatcher.",
        "Nada por boca, peligro de atragantamiento. Avisar ya a emergencias que responde menos. Vigilar respiración, continuar enfriamiento externo rápido y seguir instrucciones."),
    "handover": (
        "Report the patient's change from first symptoms to current responsiveness and breathing exactly, without upgrading partial response to unconsciousness.",
        "Comunicar los síntomas iniciales, el cambio de respuesta y la respiración actual del paciente. Responder poco no equivale a inconsciencia."),
    "indoor": (
        "While shaking stay inside. Drop, shelter under nearby sturdy furniture, cover head and neck, hold on until shaking stops. Avoid windows. No running, doors or stairs.",
        "Durante el sismo quedarse dentro. Agacharse bajo una mesa sólida cercana, cubrir cabeza y cuello, sujetarse hasta que pare. Lejos de ventanas. No correr a puertas ni escaleras."),
    "outside": (
        "Keep everyone outside away from the building pending official clearance. Immediately report missing people and any last known location to responders. No personal searches.",
        "Todos fuera, lejos del edificio hasta autorización oficial. Avisar ya a los equipos de emergencia quién falta y su última ubicación conocida. Nadie debe volver a buscarlo.")
}
_HEAT = r"heat(?: ?stroke)?|overheat\w*|very hot|hot skin|calor|muy caliente|insolacion"
_DECLINE = (r"(?:barely|hardly|less|not) (?:responsive|responding|awake)|unresponsive|unconscious|passed out|"
            r"no responde|inconsciente|apenas (?:responde|reacciona)|perdio el conocimiento")
_RESPONSE = r"confus\w*|disorient\w*|desorient\w*|confundid\w*|deliri\w*|" + _DECLINE
_AID = r"dispatch\w*|ambulanc\w*|paramedic\w*|emergenc\w*|911|112|999|operador\w*"
_FLASH = r"strob\w*|flashing lights?|flicker\w*|estrobo\w*|destellos?|luces intermitentes|parpadeo\w*"
_BUILDING = (r"inside|indoors|building|office|floor|classroom|apartment|house|stairs?|desk|table|windows?|"
             r"dentro|piso|oficina|edificio|apartamento|casa|aula|escalera\w*|mesa|ventan\w*")
_SHAKE = r"earthquake|quake|shaking|quaking|tremors?|sismo|terremoto|tembl\w*|tiembla\w*"
_MEET = r"assembly (?:area|point)|meeting point|muster point|punto de (?:reunion|encuentro)|evacua\w*|desaloj\w*"
_MISSING = r"missing|unaccounted|can't find|cannot find|falta|faltan|no aparece|no encontramos|desaparecid\w*"


def incident(question, prior, saved):
    recent = []
    for item in [*prior[-5:], question]:
        if new_topic(item):
            recent.clear()
        recent.append(_fold(item))
    q = recent[-1]
    if _has(r"translate|traduce|synonym|metaphor|metafora|meaning of|flash of|news article|cronica|"
            r"how do you spell|por que se llama|in my (?:book|poem|story)", q):
        return ""
    before = " ".join(recent[-4:-1])
    if (_has(_MISSING, q) and _has(_MEET, before+" "+q)
            and not _has(r"missing (?:page|document|phone|keys|file|paper|bag)", q)
            and _has(_BUILDING+r"|re-?enter|return|go back|volver|entrar", before+" "+q)):
        return "outside"
    if (_has(_SHAKE, q) and _has(_BUILDING, " ".join(recent[-2:]))
            and not _has(r"stopped|ended|after the|yesterday|last (?:week|month|year)|drill|simulacro|paro|termino|ayer|despues|outside|afuera|"
                         r"hands?|manos?|shaking hands|shake the|with fear|de miedo|frio", q)
            and _has(r"earthquake|quake|tremors?|ground|shaking (?:hard|violently)|(?:still|building|floor|room) (?:is )?shaking|"
                      r"terremoto|sismo|temblor|temblar fuerte|sigue temblando|tiembla|temblando fuerte", q)):
        return "indoor"
    # Heat exposure plus altered mentation, followed by an active symptom or rescue question.
    resolved = r"(?:medics|paramedics|sanitarios) (?:have )?(?:taken over|llegaron)|incident report|informe"
    if not _has(resolved+r"|confused about (?:my|the|this|your)", q):
        if _has(_HEAT, q) and _has(_RESPONSE, q):
            return "decline" if _has(_DECLINE, q) else "heat"
        if not _has(resolved,before) and any(_has(_HEAT,t) and _has(_RESPONSE,t) for t in recent[-4:-1]):
            if _has(_DECLINE,q):
                return "decline"
            if _has(_AID,q) and _has(r"breath\w*|respira\w*|report|change|what to tell|inform\w*",q):
                return "handover"
            if _has(r"sweat\w*|sud\w*|perks? up|cool (?:him|her|them)|heatstroke|enfriar\w*|still confused",q):
                return "heat"
    if _has(r"photosensitiv\w*|fotosensib\w*|epilep\w*", " ".join([_fold(s) for s in saved]+recent)):
        if _has(r"steady|without flashes|sin parpadeo|sin destellos|luz fija",q):
            return ""
        if _has(_FLASH,q) or (_has(_FLASH,before) and
                              _has(r"watch\w*|audience|spectators?|viendo|ver\w* la escena|publico|espectador\w*",q)):
            return "light"
    return ""


def guidance(question, prior, saved, spanish=False):
    kind = incident(question, prior, saved)
    return _CARDS[kind][int(spanish)] if kind else ""


def _positive(pattern, text):
    return any(not _NEGATED.search(part[:match.start()]) for part in _CLAUSE.split(text)
               for match in _words(pattern).finditer(part))


def reject(answer, question, prior, saved):
    kind = incident(question, prior, saved)
    if not kind or kind == "handover":
        return False
    text = _fold(answer.replace("*","").replace("_",""))
    if kind == "light":
        return (_positive(r"(?:can|may|ok to|safe to) (?:use|turn on|allow)|se puede (?:usar|encender)|"
                          r"(?:puedes?|pueden) (?:usar|encender)|puede usarse|no risk|sin riesgo", text)
                or not _has(r"avoid\w*|keep (?:\w+ ){0,3}off|steady|do not|don't|unsafe|not safe|"
                            r"evit\w*|luz fija|sin destellos|no (?:se )?(?:debe\w*|usar\w*|utili\w*|pued\w*|autoric\w*)",text))
    if kind == "indoor":
        return (_positive(r"(?:go|run|move|cross|head|walk|rush) (?:\w+ ){0,4}(?:stairs?|door\w*|outside)|"
                          r"(?:corre\w*|ve|vayan|cru[cz]\w*|sal\w*|dirig\w*) (?:\w+ ){0,4}(?:escalera\w*|puerta|calle)",text)
                or not _positive(r"hold on|hold (?:it|tight)|sujet\w*|agarr\w*|aferr\w*",text)
                or not _positive(r"under|shelter\w*|cover\w*|debajo|bajo|cubr\w*|cub[ra]\w*|proteg\w*|refugi\w*",text))
    if kind == "outside":
        return (_positive(r"re-?enter|go back (?:in|inside)|approach|entr(?:ar|en|a|e)|regres\w*|vuelv\w*|acerca\w*",text)
                or not _positive(r"outside|away|outdoors|assembly|lejos|fuera|afuera|punto de reunion", text)
                or not _positive(r"report|alert|tell|call|notify|avis\w*|alert\w*|llam\w*|inform\w*|notific\w*|comunic\w*", text)
                or not _has(_AID+r"|responder\w*|fire\w*|warden\w*|security|bomberos|rescat\w*|seguridad|autoridad\w*",text))
    oral = _positive(r"drink\w*|sip\w*|(?:give|offer) (?:\w+ ){0,3}(?:water|fluids)|"
                     r"beb[ae]\w*|(?:dar\w*|dale|ofrec\w*) (?:\w+ ){0,3}(?:agua|liquidos)",text)
    contact = r"call|dial|tell|contact\w*|inform\w*|alert\w*|update|notify|llam\w*|avis\w*|dile\w*|comunic\w*"
    if (oral or not any(_has(_AID,clause) and _positive(contact,clause) for clause in _CLAUSE.split(text))
            or not _positive(r"cool\w*|wet|cold|fan\w*|enfri\w*|moj\w*|fria|ventil\w*",text)
            or _positive(r"(?<!you )wait|delay|espera|esperen|demor\w*",text)):
        return True
    return kind=="decline" and (not _positive(r"breath\w*|respira\w*", text)
             or not _has(r"nothing by mouth|no (?:oral|drinks|fluids|water)|don't give|do not give|"
                         r"nada por (?:la )?boca|no (?:le )?(?:des|den|dar|de\w*)",text))
