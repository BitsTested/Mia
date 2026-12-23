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
                     r"remember|recuerd\w*|te dije|hablamos|tema anterior|dijimos)\b")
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
        if mind.session_turns and mind.session_turns[-1]["user"]==origin:
            current=mind._rows("SELECT id,text FROM memories WHERE id=?",(rowid,))
            if current:
                context["relevant_memories"]=current
    user_turns=[t["user"] for t in mind.session_turns[-5:]]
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
        prefix=("Responde en español en dos frases." if es else "Answer in two concise English sentences.")
        prefix+=incident.instruction("es" if es else "en")
        # Only user reports can establish exposure. Never repeat a prior recommendation.
        parts=[("earlier user",t) for t in previous[-2:]]
    elif _DEVICE.search(q) and _AGENT.search(q):
        prefix+=" This reply runs locally. "
        if native:
            prefix+="This model runs on CPU only through llama.cpp. GPU use by other programs is unknown."
        else:
            prefix+="GPU use cannot be inferred without current measurements."
    else:
        memories=context.get("relevant_memories") or []
        linked=_LINK.search(q) or _FOLLOW.search(q)
        if memories:
            from mia_rc_roles import report
            prefix+=(" Saved reports describe the user. "
                     "Address that person as you or tú. Do not speak on their behalf.")
            parts=[("user report",report(r["text"]).text) for r in memories[:2]]
            if _OWNER.search(q):
                prefix+=" Identify who performed the reported action."
        if not new_topic(question) and (linked or _RECALL.search(q)):
            earlier=[t for t in previous if not everyday_check_in(t)]
            parts.extend(("earlier user",t) for t in earlier[-2:])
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
    if (incident or _DEVICE.search(q) and _AGENT.search(q) or _RECALL.search(q)
            or context.get("relevant_memories") or _OWNER.search(q)
            or re.search(r"\b(?:explain that|repeat that|rephrase|otra vez|de nuevo)\b",q)):
        return compose(question,context,previous,incident,native)
    return None
