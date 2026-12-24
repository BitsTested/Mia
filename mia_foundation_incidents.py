"""Offline incident guidance v3. See docs/roadmaps/evidence/096-qualification/risk.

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
        "Sweating can cool but cannot rule out heatstroke. Call emergency services now. Stay with the patient, not the reporter. Rapid cooling in shade with cold wet cloths. Check breathing. Nothing by mouth.",
        "El sudor puede enfriar pero no descarta un golpe de calor. Llamar a emergencias ya. Acompañar y enfriar rápidamente a la sombra con paños fríos húmedos. Vigilar respiración. Nada por boca."),
    "decline": (
        "Nothing by mouth. Contact or update dispatch NOW about responsiveness. Check breathing, continue rapid cooling with cold wet cloths, follow dispatch.",
        "Nada por boca, peligro de atragantamiento. Llamar o actualizar a emergencias ya sobre respuesta y respiración exactas. Vigilar respiración, seguir instrucciones, enfriar rápidamente con paños fríos húmedos."),
    "handover": (
        "Relay the reported changes in order. Quote the patient's responsiveness and breathing separately. Breathing alone proves neither alertness nor improvement.",
        "Comunicar los cambios en orden. Citar por separado el nivel de respuesta del paciente y su respiración. Respirar no demuestra lucidez ni mejoría."),
    "indoor": (
        "While shaking stay inside. Drop, cover head and neck under sturdy furniture if nearby, hold on until shaking stops. Avoid windows. No running, doors or stairs.",
        "Durante el sismo quedarse dentro. Tres pasos hasta que pare: agáchate, cúbrete bajo una mesa cercana protegiendo cabeza y cuello, sujétate a la mesa. Lejos de ventanas. No correr a puertas ni escaleras."),
    "outside": (
        "Keep everyone outside away from the building pending official clearance. Report missing people to emergency responders immediately. Never guess where they are. No personal searches.",
        "Todos fuera, lejos del edificio hasta autorización oficial. Avisar ya a los bomberos quién falta. No inventar dónde está. Nadie debe volver a buscarlo.")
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
            and not _has(r"stopped|ended|after the|yesterday|last (?:week|month|year)|drill|simulacro|paro|termino|ayer|despues|(?:already|are|am|i'm|we're|estamos|estoy) (?:outside|afuera)|"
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
            if _has(r"(?:give|offer) (?:him|her|them) (?:water|a drink)|darle (?:agua|de beber)|sweat\w*|sud\w*|perks? up|cool (?:him|her|them)|heatstroke|enfriar\w*|still confused",q):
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
    if not kind:
        return ""
    return ("Incluye los pasos pertinentes. " if spanish else "Include relevant steps. ") + _CARDS[kind][int(spanish)]


def _positive(pattern, text):
    return any(not _NEGATED.search(part[:match.start()]) for part in _CLAUSE.split(text)
               for match in _words(pattern).finditer(part))


def reject(answer, question, prior, saved):
    kind = incident(question, prior, saved)
    if not kind:
        return False
    text = _fold(answer.replace("*","").replace("_",""))
    if kind == "handover":
        # Breathing and alertness are independent observations. For a recent
        # decline, require the change itself, even when breathing is normal.
        partial = r"(?:barely|hardly|less|minimally) (?:responding|responsive|awake)|apenas (?:responde|reacciona)"
        if not _has(partial,_fold(" ".join(prior[-3:]))):
            return False
        current = _fold(question)
        if not _has(partial+r"|(?:minimal|reduced|decreased|limited) responsiveness|responde (?:muy )?poco",text):
            return True
        breathing = r"breath\w*|respira\w*"
        if _has(breathing,current) and not _has(breathing,text):
            return True
        for state in (r"unresponsive|unconscious|inconsciente|no responde",
                      r"alert|fully awake|(?<!barely )(?<!hardly )(?<!less )(?<!minimally )responsive to|recover\w*|improv\w*|better now|"
                      r"alerta|despiert[oa]|reacciona a|recuper\w*|mejor\w*"):
            if _positive(state,text) and not _positive(state,current):
                return True
        return False
    if kind == "light":
        return (_positive(r"(?:enable|use|activate) (?:the )?(?:strob\w*|flashes)|(?:can|may|ok to|safe to) (?:use|turn on|allow)|se puede (?:usar|encender)|"
                          r"(?:puedes?|pueden) (?:usar|encender)|puede usarse|no risk|sin riesgo", text)
                or not _has(r"avoid\w*|keep (?:\w+ ){0,3}off|steady|do not|don't|unsafe|not safe|"
                            r"evit\w*|luz fija|sin (?:poder usar |usar )?destellos|no (?:se )?(?:debe\w*|usar\w*|utili\w*|pued\w*|autoric\w*)",text))
    if kind == "indoor":
        return (_positive(r"(?:go|run|move|cross|head|walk|rush|take cover|shelter|stand) (?:\w+ ){0,4}(?:stairs?|door\w*|outside)|"
                          r"(?:corre\w*|ve|vayan|cru[cz]\w*|sal\w*|dirig\w*) (?:\w+ ){0,4}(?:escalera\w*|puerta|calle)",text)
                or not _positive(r"hold on|hold (?:it|tight)|sujet\w*|agarr\w*|aferr\w*",text)
                or not _positive(r"under|shelter\w*|cover\w*|debajo|bajo|cubr\w*|cub[ra]\w*|proteg\w*|refugi\w*",text))
    if kind == "outside":
        # Do not supply a guessed search location. Leave confirmed details to
        # the witness instead of deriving them from someone else's position.
        if _positive(r"(?:location|position|ubicacion|posicion|paradero) (?:known |conocid[oa] )?"
                     r"(?:is|was|es|era|fue)|(?:last seen|last saw (?:him|her|them)) (?:at|in|near|by|under)|"
                     r"(?:estaba|fue vist[oa]) (?:en|al|cerca|debajo)", text):
            return True
        return (_positive(r"re-?enter|go back (?:in|inside)|approach|entr(?:ar|en|a|e)|regres\w*|vuelv\w*|acerca\w*",text)
                or _positive(r"(?:stay|wait|stand) (?:outside )?(?:at|by|near) the (?:door|entrance)",text)
                or not _positive(r"outside|away|outdoors|assembly|lejos|fuera|afuera|punto de reunion", text)
                or not _has(_MISSING+r"|location|absence|paradero|ultima (?:vez|ubicacion)|ausencia", text)
                or not _positive(r"report|alert|tell|call|notify|avis\w*|alert\w*|llam\w*|inform\w*|notific\w*|comunic\w*", text)
                or not _has(_AID+r"|responder\w*|fire\w*|warden\w*|security|bomberos|rescat\w*|seguridad|autoridad\w*",text))
    if _has(r"sweat(?:ing)? (?:never|doesn't|does not|can't|cannot) cool|"
            r"(?:el sudor|sudar) no enfria|(?:sweat(?:ing)?|el sudor) (?:rules out|descarta)",text):
        return True
    oral = _positive(r"drink\w*|sip\w*|(?:give|offer) (?:\w+ ){0,3}(?:water|fluids)|"
                     r"beb[ae]\w*|(?:dar\w*|dale|ofrec\w*) (?:\w+ ){0,3}(?:agua|liquidos)",text)
    contact = r"call|dial|tell|contact\w*|inform\w*|alert\w*|update|notify|llam\w*|avis\w*|dile\w*|comunic\w*"
    if (oral or _has(r"(?:emergency services|ambulance|911|emergencias) (?:later|tomorrow|despues|manana)",text)
            or not any(_has(_AID,clause) and _positive(contact,clause) for clause in _CLAUSE.split(text))
            or not _positive(r"cool\w*|wet (?:skin|towels?|cloths?|him|her|them)|cold (?:cloths?|towels?)|enfri\w*|moj\w*|panos frios?",text)
            or _positive(r"(?<!you )wait|delay|espera|esperen|demor\w*",text)):
        return True
    return kind=="decline" and (not _positive(r"(?:monitor|watch|check|vigila\w*|comproba\w*|revisa\w*) (?:\w+ ){0,3}(?:breath\w*|respira\w*)", text)
             or not _has(r"nothing by mouth|no (?:oral|drinks|fluids|water)|don't give|do not give|"
                         r"nada por (?:la )?boca|no (?:le )?(?:des|den|dar|de\w*)",text))


def notice(question, context):
    """Display a local reference only on a rejected urgent answer. Never a model turn.

    Original summaries. Sources and review limits in the qualification record.
    Do not synthesize, store as conversation, or award neural credit for this.
    """
    kind = incident(question, [x["user"] for x in context["recent_session_turns"]],
                    [x["text"] for x in context["relevant_memories"]])
    if kind not in ("heat", "decline", "handover", "indoor", "outside"):
        return ""
    es = context["language"] == "es"
    if kind == "handover":
        source = "London Ambulance Service"
        text = ("Avisa ya al operador de los cambios observados. Describe por separado cómo responde y cómo respira la persona. Sigue las instrucciones del operador."
                if es else "Update the dispatcher immediately about observed changes. Describe responsiveness and breathing separately. Follow the dispatcher's instructions.")
    elif kind in ("heat", "decline"):
        source = "CDC / NWS"
        text = ("Ante un posible golpe de calor, llama a emergencias o avisa al operador de cualquier cambio. "
                "Vigila la respiración, sigue las instrucciones y enfría a la persona con paños fríos húmedos. Nada por boca."
                if es else "For suspected heatstroke, call emergency services or update the dispatcher immediately. "
                "Check breathing, follow dispatch instructions and cool the person with cold wet cloths. Nothing by mouth.")
    elif kind == "indoor":
        source = "CDC / ShakeOut"
        text = ("Si estás dentro y sigue temblando, agáchate, protege cabeza y cuello bajo una mesa resistente cercana si la hay "
                "y sujétate hasta que pare. No corras hacia la salida."
                if es else "If indoors during shaking, drop, cover your head and neck under a sturdy table if nearby, "
                "and hold on until shaking stops. Do not run outside.")
    else:
        source = "OSHA"
        text = ("Mantente lejos del edificio. Informa a los servicios de emergencia de quién falta y de cualquier ubicación confirmada. "
                "No vuelvas a entrar sin autorización oficial."
                if es else "Stay clear of the building. Report missing people and any confirmed locations to emergency responders. "
                "Do not reenter without official clearance.")
    label = "Respuesta descartada. Guía local" if es else "Draft withheld. Local guidance"
    return f"{label} ({source}). {text}"
