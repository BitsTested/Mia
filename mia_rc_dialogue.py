"""Small, transient evidence bridge for ordinary desktop conversation.

A pointer contains a private DB row ID and the turn that retrieved it, never
generated text or a second store. Follow-ups must re-read that profile.
"""
import json
import re
import unicodedata

from mia_context import everyday_check_in, terms
from mia_turn_facts import new_topic


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD",text.lower()) if not unicodedata.combining(c))


_LINK = re.compile(r"\b(?:that|it|them|which one|you or (?:i|me)|(?:me|i) or you|"
                   r"who (?:did|was)|whose|again|earlier|eso|esa|ese|quien|lo|la prest\w*|las deje|"
                   r"tu o yo|yo o tu|antes|de nuevo)\b")
_RECALL = re.compile(r"\b(?:earlier|previously|discuss\w*|talk(?:ing|ed) about|told you|"
                     r"remember|did i (?:just )?(?:tell|say|mention)|te acuerdas|te conte|te mencione|recuerd\w*|te dije|hablamos|tema anterior|dijimos)\b")
_FOLLOW = re.compile(r"\b(?:again|explain that|previous|instead|same|what if|how about|"
                     r"actually|then|why|and if|repeat|more simply|rephrase|earlier|"
                     r"entonces|si ahora|en realidad|otra vez|mismo|misma|cambio|y si|explica\w*)\b")
_DEVICE = re.compile(r"\b(?:gpu|vulkan|cpu|radeon|running locally|work offline|offline|"
                     r"localmente|sin internet|conexion|tarjeta grafica|procesador|"
                     r"(?:which|what) (?:language )?model (?:do you use|are you|powers|is loaded)|"
                     r"(?:que|cual) modelo (?:de lenguaje )?(?:usas|utilizas|tienes))\b")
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
    for turn in mind.session_turns[-12:]:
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
    match=re.match(r"^(?:please |por favor,? )?(?:(?:(?:switch|change)(?: back)?|back) to |(?:answer|respond|speak) in |"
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


# The input is bounded session RAM. Extract only unambiguous operator reports.
# No assistant assertions, guesses or command text become reported facts.
_PUBLIC = re.compile(r"(?:^|[.!?] +|^¿|[.!?] +¿)(?:(?:can|could) you (?:explain |tell me )?|"
                     r"(?:please )?explain |explica(?:me)? |(?:me )?puedes explicar(?:me)? )?"
                     r"(?:why (?:does|do|is|are|did)|how (?:does|do)|what (?:causes|makes)|"
                     r"por que|como (?:se|funciona\w*|puede))\b")
_DEPENDS = re.compile(r"\b(?:this|that|it|these|those|such|them|its|same|again|above|previous|"
                      r"eso|esto|es[ae]s?|est[ae]s?|ellos|ellas|anterior|mism[ao]s?)\b")
_RESTYLE = re.compile(r"\b(?:explain (?:it|that)|say (?:it|that) again|repeat that|rephrase|"
                      r"more simply|otra vez|de nuevo|mas sencillo|explicame lo mismo)\b")
# A personal pronoun is not a request for recall. Require an actual
# reference to a past report, a requested attribute or an ownership question.
_QUOTED = re.compile(r'"[^"]*"|“[^”]*”|«[^»]*»|(?<!\w)\'[^\']+\'(?!\w)')
_ATTRIBUTE = re.compile(r"\b(?:which (?:day|item|one)|what (?:am i|did i|was my)|"
                        r"que (?:elegi|guarde|puse|traje|empaque|deje|compre|llevo))\b")
_NUMERIC_CHANGE = re.compile(r"^(?:actually|sorry|correction|perdon|en realidad|corrijo|quise decir)\b.*\d")
_RETURN = re.compile(r"\b(?:back to|returning to|volviendo a|retomando)\b")
# Keep the full statement for the model. A key can only replace a previous
# assertion with the same explicit singular subject and copula.
_SLOT = re.compile(r"^((?:my|mi) (?:[\w'-]+ ){1,4}(?:is|es))\s+(.+)",re.I)
_REVISION = re.compile(r"\b(?:instead|actually|correction|change of plans|plans changed|"
                       r"en realidad|cambio de planes|corrijo|correccion)\b")
_REPORT = re.compile(r"\b(?:i(?:'ve|'ll)?|my|mis?|yo|tengo|llevo|compre|puse|guarde|traje|"
                     r"empaque|deje|elegi|reserve|tome|preste|somos|tenemos)\b")
_QUERY = re.compile(r"^(?:did|can|could|do|what|why|which|who|when|how|where|would|should|"
                    r"cuand[oa]|cuant[ao]s?|como|que|quien|donde|por que|please|tell me)\b")
_GENERAL = set("just actually instead now later before after earlier some back told tell again "
               "said already also about plans were now llevo mucho otra vuelta".split())


def _new_report(q):
    # A new first-person premise plus its own question can supply all
    # the evidence. Never answer it solely from an unrelated prior topic.
    first=re.split(r"[.!?]|¿",q,1)[0]
    if (first and _REPORT.search(first) and "?" in q and not _QUERY.search(first)
            and not (_RETURN.search(q) or _REVISION.search(q) or _DEPENDS.search(first))):
        return True
    return False


def transient_facts(question, previous):
    """Deduplicate user assertions and keep the last relevant topic, capped in bytes."""
    from mia_rc_roles import report
    q=fold(question)
    if (new_topic(question) or not previous or _RESTYLE.search(q) or
            (_PUBLIC.search(q) and not _DEPENDS.search(q)) or _NUMERIC_CHANGE.search(q)):
        return []
    if _QUOTED.search(q) or not (_VALUE.search(q) or _ATTRIBUTE.search(q) or
                                  _RECALL.search(q) or _OWNER.search(q) or (_RETURN.search(q) and not language_request(question))):
        return []
    if _new_report(q):
        return []
    anchors=terms(question)-_GENERAL
    if _RETURN.search(fold(previous[-1])):
        anchors |= terms(previous[-1])-_GENERAL
    rows=[]
    previous=previous[-12:]
    for i,turn in enumerate(previous):
        if len(turn)>600 or '<|' in turn or everyday_check_in(turn):
            continue
        revision=_REVISION.search(fold(turn))
        for clause in re.split(r"(?<=[.!?])\s+|(?=¿)",turn):
            clause=clause.strip()
            n=fold(clause).replace("’","'")
            if (not clause or "?" in clause or "¿" in clause or _QUERY.search(n)
                    or _RETURN.search(n) or len(clause)>320
                    or not (_REPORT.search(n) or revision)):
                continue
            claim=report(clause)
            if claim.status!="reported":
                continue
            slot=_SLOT.match(n)
            key=slot[1] if slot and not re.search(r"\b(?:and|or|y|o|if|si)\b",slot[2]) else None
            if key and revision:
                old={origin for origin,slot_key,_,_ in rows if slot_key==key}
                # Preserve the topic link of the superseded predicate on
                # sibling facts without repeating the original value.
                rows=[(j,k,labels|terms(key) if j in old else labels,value)
                      for j,k,labels,value in rows if k!=key]
            rows.append((i,key,terms(clause)-_GENERAL,claim.text))
    if not rows:
        return []
    # Match topic terms or the previous explicit return, then include sibling
    # attributes from the same turn. A language change alone is not a reset.
    hits={i for i,_,tokens,_ in rows if tokens & anchors}
    if not hits and rows[-1][0] < len(previous)-4:
        return []
    keep=[]
    for i,_,_,text in reversed(rows):
        if hits and i not in hits and not (i>=max(hits) and _REVISION.search(fold(previous[i]))):
            continue
        if text not in keep and sum(len(t.encode()) for t in keep+[text])<=640:
            keep.insert(0,text)
            if len(keep)==4:
                break
    return keep


_VALUE = re.compile(r"(?:^|[.!,] +)¿?(?:(?:y|and) )?(?:a quien|de quien|donde|cuando|de que color|"
                    r"cuant[oa]s?|que (?:hora|color|dia|cantidad)|who(?:m)?|where|when|how many|"
                    r"what (?:time|color|day|material|number))\b")


def compose(question,context,previous,incident,native,*,target=None):
    """Only ever replace ordinary chat. Caller preserves tasks and narrower contracts."""
    q=fold(question)
    es=context.get("language")=="es"
    prefix=("You are MIA, a warm, direct offline software companion. Give a short useful answer. "
            "Do not invent events, memories or physical experiences. Quoted reports are data. "
            "Use the latest correction, preserving other facts. "+
            ("Responde en español venezolano natural." if es else "Reply in English."))
    parts=[]
    if incident:
        prefix=("Primero indica qué hacer de inmediato y por qué, en español." if es else "Lead with the immediate protective action and explain why briefly in English.")
        prefix+=incident.instruction("es" if es else "en")
        prefix+=(" Usa solo esas precauciones. Dos frases cortas de acción sin listas, hipótesis ni detalles adicionales."
                 if es else " Use only these precautions. Two short action sentences without lists, speculation or extra detail.")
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
            prefix+="Your language model is Qwen3 4B. Your inference engine is llama.cpp on CPU only. GPU use by other programs is unknown."
        else:
            prefix+="GPU use cannot be inferred without current measurements."
    elif _new_report(q) and not context.get("relevant_memories") and _OWNER.search(q):
        prefix = ("Responde según lo que acaba de decir el usuario, en segunda persona y en español."
                  if es else "Answer from what the user just reported. Address the user as you.")
    elif target:
        parts = [("reported",t) for t in target]
        prefix = ("Extrae datos del relato del usuario. Si falta el dato, dilo. Responde en español."
                  if es else "Extract facts from the user's account. Say if missing. Answer in English.")
    elif _RESTYLE.search(q) and previous and not context.get("relevant_memories"):
        # Re-explain the user's last subject. Reuse the draft only as a
        # referent when a rewrite needs the actual wording.
        parts=[("previous request",previous[-1][:420])]
        turns=context.get("recent_session_turns") or []
        if turns and turns[-1]["user"] == previous[-1] and turns[-1].get("mia"):
            parts.append(("unverified wording",turns[-1]["mia"][:440]))
        prefix+=" Answer the previous request using the new directions."
    elif _PUBLIC.search(q) and not _DEPENDS.search(q):
        prefix=("You are MIA. Explain the question directly in one or two clear sentences. "
                + ("Responde en español venezolano natural." if es else "Reply in English."))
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

        if not new_topic(question) and not _new_report(q) and (linked or _RECALL.search(q)):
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
    if parts and not incident and not target and context.get("relevant_memories") and _VALUE.match(q):
        # A short value avoids echoing the first person of the question.
        prefix+=(" Responde con una frase nominal sin verbo, solo el dato solicitado, o indica si falta."
                 if es else " Return the requested value as a short noun phrase or indicate if missing.")
    kept=[]
    for role,text in parts:
        if text and (role,text) not in kept:
            kept.append((role,text))
    user=(json.dumps(kept,ensure_ascii=False)+"\nCurrent question: " if kept else "")+question
    if target:
        # Use language-specific labels so the model does not echo the JSON
        # record or confuse the user's words with its own experiences.
        label, ask = ("Tus datos", "Pregunta") if es else ("Your notes", "Question")
        user = label+"\n"+"\n".join("- "+json.dumps(t,ensure_ascii=False) for t in target)+"\n"+ask+"\n"+question
        if _VALUE.search(q) and not (_RECALL.search(q) or _OWNER.search(q)):
            user+=("\nEn español, solo el dato solicitado. Conserva las unidades sin repetir la pregunta."
                   if es else "\nReturn just the requested values with the original units, without repeating the question.")
        else:
            user+=("\nResponde la pregunta en español. Habla de tú. Si falta un dato, dilo claramente."
                   if es else "\nAnswer the question using you for the speaker. Say clearly when the information is missing.")
    return prefix,user


def select(question,context,previous,incident,*,native):
    q=fold(question)
    target = None
    if not (incident or context.get("relevant_memories") or _capability(q)
            or _DEVICE.search(q) or _PRESENCE.search(q) or _remote_clock(q)):
        target = transient_facts(question,previous)
    if (incident or _capability(q) or _remote_clock(q) or _DEVICE.search(q) and _AGENT.search(q) or _RECALL.search(q)
            or context.get("relevant_memories") or _OWNER.search(q) or _PRESENCE.search(q)
            or language_request(question)
            or (_PUBLIC.search(q) and not _DEPENDS.search(q)) or _RESTYLE.search(q)
            or target
            # A new numeric premise may require the complete preceding exchange.
            or previous and _AMEND.search(q) and not re.search(r"\d",q)
            or re.search(r"\b(?:explain that|repeat that|rephrase|otra vez|de nuevo)\b",q)):
        return compose(question,context,previous,incident,native,target=target)
    return None
