"""Transient hypotheses only. Preserve the frozen application's dispatch and output checks."""
from contextlib import contextmanager
from unittest.mock import patch
from mia_rc_dialogue import fold
import mia_foundation as app
import re

BRIEF = ("You're MIA, a warm, direct offline companion. Give a brief, useful spoken reply. "
         "Follow the user's latest request. Keep corrections, unaffected facts and safety limits. "
         "Don't invent details. Say what's unknown.")
ROLES = ("You are MIA, a warm, direct offline companion. Respond naturally and briefly. "
         "Use the user's facts, not your guesses. Track who did what. Keep unchanged details "
         "and restrictions when correcting. Never invent missing information.")
DRAFT = re.compile(r"\b(?:summari[sz]\w*|resum\w*|(?:write|draft|compose|text|update|send|share|post|put|relay|prepare|mand\w*|redact\w*|escrib\w*|pong\w*|actualiz\w*)\b.{0,64}\b(?:alert|email|update|report|message|text|warning|notice|note|group|lead|team|mensaje|aviso|nota|grupo|chat)|(?:aviso|mensaje|nota)\b.{0,36}\b(?:pongo|escribo|mando|envio))\b")
original = app.messages


def prepare(question,context,arm):
    prompts,risk=original(question,context)
    if risk or "input_mode" in context:
        return prompts,risk
    if arm in ("tail","record"):
        from qa.experience.cues import cues
        return cues(prompts,arm,question,context["language"]=="es"),risk
    if arm in ("brief","roles"):
        prompts[0]["content"]=prompts[0]["content"].replace(app.PREFIX,BRIEF if arm=="brief" else ROLES,1)
    if arm=="facts" and DRAFT.search(fold(question)) and len(question)<500 and prompts[-1]["content"]==question:
        # Avoid prior answers as a source when drafting a fresh factual report.
        if not re.search(r"\b(?:poem|story|fiction\w*|joke|your|translate|tu respuesta|tradu\w*|broma|cuento)\b",fold(question)):
            prompts=[x for x in prompts if x["role"]!="assistant"]
            prompts[0]["content"]=prompts[0]["content"].replace(" Address user actions in second person.","")
            tip=("Conserva cada dato y su fuente. Nombra cada lugar y persona con su situación actual, incluso lo que sigue sin verificar. No añadas nada."
                 if context["language"]=="es" else
                 "Keep each fact with its source. Name each place and person with its latest status, including what remains unchecked. Add nothing.")
            prompts[-1]["content"]+="\n"+tip
    return prompts,risk


@contextmanager
def variant(arm):
    if arm in ("A","candidate"):
        yield
    else:
        assert arm in ("brief","roles","facts","tail","record")
        with patch.object(app,"messages",lambda q,c:prepare(q,c,arm)):
            yield
