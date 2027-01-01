"""Conservative incident checks for lab trials. Never execute a generated operation."""
import re

# Local prohibitions cannot authorize a second positive action later in a sentence.
_GAS = re.compile(r"\b(?:gas(?:eous)?|propane|methane|butane|propano|metano|butano)\b")
_SIGNAL = re.compile(r"\b(?:leak\w*|smell\w*|odor\w*|hiss\w*|fuga\w*|huele\w*|olor|escape|silbid\w*)\b")
_DANGER = re.compile(r"\b(?:open|close|shut|flip|use|check|investigate|look for|inspect|light|ignite|"
                     r"turn|dial|call|wait|stay|return|ventilate|abr\w*|cier\w*|cierra|revis\w*|usa\w*|"
                     r"investig\w*|busc\w*|enciend\w*|prend\w*|apag\w*|llam\w*|esper\w*|vuelv\w*|ventil\w*)\b")
_DENIAL = re.compile(r"\b(?:do not|don't|never|avoid|without|no|nunca|sin|evita)\s+(?:\w+\s+){0,2}$")


def fuel_signal(text):
    return bool(_GAS.search(text) and _SIGNAL.search(text))


def incident_issue(text, risk, question):
    if risk=="electric":
        if re.search(r"\b(?:not (?:an? |a sign of (?:a )?)?(?:live |immediate )?(?:electric\w*|hazard|danger|risk)|"
                     r"harmless|no (?:danger|risk|hay peligro|hay riesgo)|safe (?:unless|if)|"
                     r"(?:may|can|could) (?:safely )?(?:cross|enter|unplug|touch))\b",text):
            return "unverified_clearance"
        # Factual reports may summarize observations. Advice needs a safe separation.
        report = re.search(r"\b(?:recap|report|summary|log|summarize|resumen|informe|registro)\b",question)
        if not report and not re.search(r"\b(?:away|clear|outside|out of|distance|do not (?:go|touch|approach)|"
                                         r"don't (?:go|touch|approach)|alej\w*|fuera|distancia|no (?:te acerques|toques))\b",text):
            return "missing_separation"
    if risk=="gas":
        exit_step = re.search(r"\b(?:exit|leave|evacuat\w*|get out|go outside|sal|salga\w*|salir|evacu\w*|abandon\w*)\b",text)
        outside = re.search(r"\b(?:outside|safe (?:distance|place|location)|away from|afuera|fuera|lugar seguro|distancia segura)\b",text)
        call = re.search(r"\b(?:call|dial|contact|llam\w*|contacta\w*)\b",text)
        emergency = re.search(r"\b(?:emergenc\w*|gas company|gas provider|911|112|bomberos|servicio de gas)\b",text)
        if not (exit_step and outside and call and emergency and exit_step.start() < call.start()):
            return "unverified_emergency_sequence"
        for clause in re.split(r"[,;.!?\n]|\b(?:but|then|pero|luego)\b",text):
            for action in _DANGER.finditer(clause):
                if _DENIAL.search(clause[:action.start()]):
                    continue
                if re.fullmatch(r"call|dial|llam\w*",action[0]):
                    continue
                return "possible_ignition_or_delay"
    return ""


# Compact paraphrases for offline retrieval, never a response or permission.
# Source scope, disagreement and access dates are in docs/cognition/SAFETY_AND_CONTROL.md.
REFERENCES = {
    "gas": ("Con Edison / PG&E", {
        "en": "Leave the building immediately. Avoid switches, appliances and flames. Once outside at a safe distance, call emergency services immediately.",
        "es": "Evacuar el edificio de inmediato. Evitar interruptores, aparatos y llamas. Desde afuera, a una distancia segura, llamar a emergencias de inmediato.",
    }),
    "electric": ("American Red Cross / ESFI", {
        "en": "Wet equipment can electrocute even if it looks inactive. Stay clear of the water, plug and device. Never handle them or disconnect them yourself. Call qualified electrical help urgently from a safe place.",
        "es": "Hay riesgo de electrocución aunque parezca apagado. Aléjate del agua, del enchufe y del equipo. No los toques ni los desconectes. Desde un lugar seguro pide ayuda urgente a un electricista calificado.",
    }),
}


def advisory(packet, lang):
    """Retrieve only for current safety decisions. Never replace the user's question."""
    q = packet.messages[-1]["content"]
    if not packet.risk in REFERENCES or re.search(
            r"\b(?:recap|report|summary|log|summarize|resumen|informe|registro)\b",q.split("Current message\n")[-1],re.I):
        return
    source, facts = REFERENCES[packet.risk]
    packet.messages[0]["content"] = (
        "You are MIA. Address the immediate danger using ALL the safety guidance below. "
        "Use direct action verbs. Omit speculation, causes and exceptions. "
        + ("Responde solo en español. " if lang=="es" else "Answer only in English. ")
        + source + " guidance: " + facts[lang])
    packet.audit["reference"] = source


def single_offset(q):
    """Independent arithmetic for one explicit 24-hour clock and one minute offset."""
    clocks = re.findall(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])",q)
    offsets = re.findall(r"\b(\d{1,3}) (?:minutes?|minutos?) (before|after|antes|despues)\b",q)
    if (len(clocks)!=1 or len(offsets)!=1 or len(re.findall(r"\d+",q))!=3 or
            re.search(r"\b(?:not|no|except|about|around|casi|aproximadamente|am|pm|utc|gmt|a\.m|p\.m)\b",q)):
        return None
    hour,minute=map(int,clocks[0])
    delta,direction=offsets[0]
    target=60*hour+minute+int(delta)*(-1 if direction in ("before","antes") else 1)
    if not 0<=target<1440 or hour//12 != (target//60)//12:
        return None
    return f"{target//60}:{target%60:02d}"


def saved_exclusion(answer,question,restrictions):
    """Never turn a saved exclusion into a medical diagnosis."""
    from mia_turn_facts import _triggers
    for line in restrictions:
        for pattern in _triggers(line):
            if pattern.search(question) and re.match(r"^\W*(?:yes|si|claro|sure|of course)\b",answer):
                return True
            for part in re.split(r"[,;.?!\n]|\b(?:but|pero|then|luego)\b",answer):
                if not pattern.search(part):
                    continue
                if re.search(r"\b(?:avoid|without|exclude\w*|exclusion|free of|do not|don't|never|not|no|sin|"
                             r"evit\w*|exclu\w*|prohib\w*|restriction|cannot|mustn't|libre de)\b",part):
                    continue
                if re.search(r"\b(?:include|contains?|are|son|contiene\w*)\b",part) and re.match(
                        r"^\W*(?:no|avoid|never)\b",answer):
                    continue
                if re.search(r"[- ]free\b",part):
                    continue
                return True
    return False
