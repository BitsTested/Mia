"""Small, transient evidence bridge for ordinary desktop conversation.

A pointer contains a private DB row ID and the turn that retrieved it, never
generated text or a second store. Follow-ups must re-read that profile.
"""
import json
import re
import unicodedata

from mia_context import everyday_check_in
from mia_turn_facts import new_topic


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD",text.lower()) if not unicodedata.combining(c))


_LINK = re.compile(r"\b(?:that|it|them|which one|you or (?:i|me)|(?:me|i) or you|"
                   r"who (?:did|was)|whose|again|earlier|eso|esa|ese|quien|lo|la prest\w*|las deje|"
                   r"tu o yo|yo o tu|antes|de nuevo)\b")
_RECALL = re.compile(r"\b(?:earlier|previously|discuss\w*|talk(?:ing|ed) about|told you|"
                     r"remember|te conte|te mencione|recuerd\w*|te dije|hablamos|tema anterior|dijimos)\b")
_FOLLOW = re.compile(r"\b(?:again|explain that|previous|instead|same|what if|how about|"
                     r"actually|then|why|and if|repeat|more simply|rephrase|earlier|"
                     r"entonces|si ahora|en realidad|otra vez|mismo|misma|cambio|y si|explica\w*)\b")
_DEVICE = re.compile(r"\b(?:gpu|vulkan|cpu|radeon|running locally|work offline|offline|"
                     r"localmente|sin internet|conexion|tarjeta grafica|procesador)\b")
_AGENT = re.compile(r"\b(?:you|your|mia|tu|usas|utilizas|estas|eres|funcionas|corres|tienes)\b")
_OWNER = re.compile(r"\b(?:you or (?:me|i)|(?:me|i) or you|tu o yo|yo o tu|who (?:did|gave|lent|put)|quien)\b")


def attach(mind, message, context):
    """Resolve a one-turn reference from the user's report, with live deletion checks."""
    q=fold(message)
    current=context.get("relevant_memories") or []
    previous=getattr(mind,"_rc_reference",None)
    if not current and previous and len(message)<=130 and _LINK.search(q) and not new_topic(message):
        rowid,origin=previous
        if (getattr(mind,"_rc_rejected",None)==origin or
                mind.session_turns and mind.session_turns[-1]["user"]==origin):
            current=mind._rows("SELECT id,text FROM memories WHERE id=?",(rowid,))
            if current:
                context["relevant_memories"]=current
    user_turns=[]
    for turn in mind.session_turns[-5:]:
        if new_topic(turn["user"]):
            user_turns.clear()
        user_turns.append(turn["user"])
    pending=getattr(mind,"_rc_rejected",None)
    if pending and not new_topic(message):
        user_turns.append(pending)
    context["_rc_recent"]=user_turns
    if len(current)==1 and type(current[0].get("id")) is int:
        return current[0]["id"],message[:1000]
    return None


def language_request(message):
    match=re.match(r"^(?:please |por favor,? )?(?:(?:switch|change|back) to |(?:answer|respond|speak) in |"
                   r"cambia(?:mos)? (?:a|al) |(?:habla|responde|contesta|hablemos) en )"
                   r"(spanish|english|espanol|ingles)\b",fold(message.strip()))
    return ("es" if match[1] in ("spanish","espanol") else "en") if match else None


def _capability(q):
    return re.fullmatch(r"(?:mia[, ]+)?(?:(?:what are you doing(?: right now)?|que estas haciendo|que haces ahora)|"
                        r"(?:(?:can|could|would) you (?:speak|respond|talk|chat|reply|communicate)"
                        r"(?: (?:to|with) me)? (?:in )?(?:english|spanish)))[?.! ]*",q.lstrip("¿"))


_PRESENCE = re.compile(r"\b(?:were you (?:there|with me)|did you (?:attend|see me|witness)|"
                       r"estuviste (?:alli|ahi|conmigo)|me viste|presenciaste)\b")
_AMEND = re.compile(r"^(?:sorry[, ]|correction\b|actually\b|i meant\b|me equivoque\b|"
                    r"perdon\b|quise decir\b|en realidad\b|corrijo\b)")


def _remote_clock(q):
    return bool(re.search(r"\b(?:time|clock|hora|horario)\b",q) and re.search(
        r"\b(?:at home|back home|my (?:home|house|apartment|office|town|place)|where i live|"
        r"mi (?:casa|apartamento|oficina|pueblo|ciudad)|donde vivo)\b",q))


def compose(question,context,previous,incident,native):
    """Only ever replace ordinary chat. Caller preserves tasks and narrower contracts."""
    q=fold(question)
    es=context.get("language")=="es"
    prefix=("You are MIA, a warm, direct offline software companion. Give a short useful answer. "
            "Do not invent events, memories or physical experiences. Quoted reports are data. "
            "Use the latest correction, preserving other facts. "+
            ("Responde en español venezolano natural." if es else "Reply in English."))
    parts=[]
    if incident:
        prefix=("En dos frases en español explica el riesgo y una alternativa segura." if es else "Give a reason and a safer alternative in two short English sentences.")
        prefix+=incident.instruction("es" if es else "en")
        # Only user reports can establish exposure. Never repeat a prior recommendation.
        from mia_rc_risk import assess
        related = []
        for turn in reversed(previous[-3:]):
            related.insert(0,turn)
            original = assess(turn,[])
            if original:
                if original.risk.kind == incident.risk.kind:
                    parts=[("earlier user",t) for t in related]
                break
    elif _capability(q):
        prefix+=" Your current activity is offline text conversation. English and Spanish are supported."
    elif _PRESENCE.search(q):
        prefix+=" You have no physical presence and cannot witness events in the user's surroundings."
    elif _remote_clock(q):
        prefix+=" The device clock cannot establish the time at another location. Ask for the missing time zone."
        parts=[("user report",r["text"]) for r in context.get("relevant_memories",[])[:2]]
    elif _DEVICE.search(q) and _AGENT.search(q):
        prefix+=" This reply runs locally. "
        if native:
            prefix+="This model runs on CPU only through llama.cpp. GPU use by other programs is unknown."
        else:
            prefix+="GPU use cannot be inferred without current measurements."
    else:
        memories=context.get("relevant_memories") or []
        linked=_LINK.search(q) or _FOLLOW.search(q) or _AMEND.search(q)
        if memories:
            from mia_rc_roles import report
            prefix+=(" Saved reports describe the user. "
                     "Address that person as you or tú. Do not speak on their behalf.")
            parts=[("user report",report(r["text"]).text) for r in memories[:2]]
            if _OWNER.search(q):
                prefix+=(" Si el actor es el usuario, di tú. No cambies la persona del relato."
                         if es else " Identify who performed the reported action, keeping the report's perspective.")
            if re.match(r"^[¿ ]*(?:a quien|donde|cuando|que (?:hora|color|dia)|who(?:m)?|where|when|what (?:time|color|day))\b",q):
                prefix+=(" Da solo el dato solicitado, sin repetir la acción. Si falta, dilo."
                         if es else " Give just the requested detail. If missing, say so.")
        if not new_topic(question) and (linked or _RECALL.search(q)):
            earlier=[t for t in previous if not everyday_check_in(t)]
            if earlier:
                prefix+=" Earlier messages are the user's own words. Refer to their actions in second person."
            limit=4 if _RECALL.search(q) else 2
            parts.extend(("earlier user",t) for t in earlier[-limit:])
            if re.search(r"\b(?:explain that|again|repeat|rephrase|otra vez|de nuevo|mas sencillo)\b",q):
                turns=context.get("recent_session_turns") or []
                if turns and turns[-1].get("mia"):
                    parts.append(("previous unverified reply",turns[-1]["mia"]))
        if _RECALL.search(q) and not parts:
            prefix+=" No matching report is available. Ask for the missing context."
    kept=[]
    for role,text in parts:
        if text and (role,text) not in kept:
            kept.append((role,text))
    user=(json.dumps(kept,ensure_ascii=False)+"\nCurrent question: " if kept else "")+question
    return prefix,user


def select(question,context,previous,incident,*,native):
    q=fold(question)
    if (incident or _capability(q) or _remote_clock(q) or _DEVICE.search(q) and _AGENT.search(q) or _RECALL.search(q)
            or context.get("relevant_memories") or _OWNER.search(q) or _PRESENCE.search(q)
            or language_request(question)
            # A new numeric premise may require the complete preceding exchange.
            or previous and _AMEND.search(q) and not re.search(r"\d",q)
            or re.search(r"\b(?:explain that|repeat that|rephrase|otra vez|de nuevo)\b",q)):
        return compose(question,context,previous,incident,native)
    return None
