"""B arm. One inference, a bounded side path for evidence, no persistent state or new permissions."""
from contextlib import contextmanager
import re
from unittest.mock import patch
import mia_foundation as app
from mia_rc_dialogue import fold

_DRAFT = re.compile(
    r"\b(?:write|draft|update|relay|summari[sz]e|quote|describe|tell|report|text|"
    r"avis[oa]|mand\w*|envi\w*|resum\w*|escrib\w*|cuent\w*|informa\w*|redact\w*|comunica\w*|digo)\b")
_MEDIUM = re.compile(
    r"\b(?:note|update|report|alert|message|warning|text|email|log|announcement|"
    r"aviso|nota|informe|parte|alerta|grupo|mensaje|chat|correo|resumen)\b")
_RELATION = re.compile(
    r"\b(?:borro\w*|lent|loan\w*|lend\w*|owe|whose|owner|belongs?|return\w*|"
    r"prest\w*|devuel\w*|devol\w*|duen[oa]|pertenec\w*)\b")
_CORRECT = re.compile(
    r"\b(?:actually|instead|correction|meant|changed|moved|sorry|"
    r"perdon|equivoq\w*|mal|corrij\w*|correccion|cambi\w*|en realidad)\b")
_EXCLUDE = re.compile(
    r"\b(?:poem|fiction\w*|joke|story|pretend|roleplay|translate|translation|song|"
    r"cuento|chiste|ficti\w*|poema|tradu\w*|cancion)\b")

def purpose(question, prior):
    q=fold(question)
    if len(q)>420 or _EXCLUDE.search(q):
        return None
    if _DRAFT.search(q) and _MEDIUM.search(q):
        return "report"
    if _RELATION.search(q) or (len(q)<170 and any(_RELATION.search(fold(t)) for t in prior[-2:])):
        return "roles"
    if prior and _CORRECT.search(q):
        return "revision"
    return None

def prepare(question, context, trace):
    prompts,risk=app_messages(question,context)
    if risk or "input_mode" in context:
        return prompts,risk
    prior=[r["user"] for r in context["recent_session_turns"][-4:]]
    intent=purpose(question,prior)
    if not intent or prompts[-1]["content"]!=question or sum(map(len,prior))>820:
        return prompts,risk
    # Retain private notes and approved safety checks. Never turn a draft into an observation.
    tips={
        "report":"Draft only. Attribute sources, retain unknowns. Never add actions or assurances.",
        "roles":"Distinguish owner from current holder. Follow each transfer. Quoted I is the quoted speaker.",
        "revision":"Replace only what the user corrected. Preserve unchanged facts."
    }
    tip=tips[intent]
    trace.update(intent=intent)
    if intent=="report":
        prompts[0]=dict(role="system",content=prompts[0]["content"].replace(" Address user actions in second person.",""))
    if intent=="report" and prior and not re.search(r"\b(?:previous (?:draft|message)|your|tu respuesta)\b",fold(question)):
        # Retain any selected older user source. Drop only previous generated drafts.
        earlier=[r['content'] for r in prompts[1:-1] if r['role']=='user']
        if earlier and len(earlier)<=5:
            excerpt="\n".join(f"User {i+1}: {x}" for i,x in enumerate(earlier))
            prompts=[prompts[0],dict(role="user",content=excerpt+"\nCurrent: "+question)]
    prompts[-1]=dict(role="user",content=prompts[-1]["content"]+"\n"+tip)
    return prompts,risk

app_messages=app.messages

@contextmanager
def pathway(trace):
    with patch.object(app,"messages",lambda q,c:prepare(q,c,trace)):
        yield
