"""Bounded ordinary-output validation; no retry, repair, or response synthesis."""
import json
import re

class OutputContractError(ValueError):
    pass

_JSON_REQUEST=re.compile(r"\b(?:as|in|into|only|valid|raw|return|output|produce|generate|give|provide|respond|format|en|como|solo|sólo|devuelve|genera|dame|entrega|responde|formato)\s+(?:(?:a|an|the|un|una|el|la|valid|válido|raw|only|solo|object|objeto|array|arreglo)\s+){0,3}json\b|\bjson\s+(?:only|solamente)\b",re.I)
_JSON_START=re.compile(r"^\s*(?:[A-Za-zÀ-ÿ]{1,12}\s*)?\{(?:\s|\"|$)|^\s*\[\s*(?:\{|\"|[\d\-]|true\b|false\b|null\b|$)|^\s*\x60{1,3}(?:json)?(?:\s|$)",re.I)
_INTERNAL_KEYS=re.compile(r'"(?:context|question_subject|glosses|language_hints|verified_rule|what_is_held_constant|what_changes|assumptions|reasoning_evidence|saved_operator_identity|active_operator_profile|self_model|recent_session_turns)"\s*:',re.I)
_FENCE=re.compile(r"^\s*\x60{3}(?:json)?\s*(.*?)\s*\x60{3}\s*$",re.I|re.S)

def wants_json(request):
    return bool(_JSON_REQUEST.search(request))

def structured_prefix(text):
    return bool(_JSON_START.search(text) or (_INTERNAL_KEYS.search(text[:800]) and "{" in text[:800]))

def rejection_reason(answer,request,done_reason):
    if done_reason=="length" or len(answer.strip())>8000:
        return "truncated_output"
    explicit=wants_json(request)
    stripped=answer.strip()
    fence=_FENCE.fullmatch(stripped)
    candidate=fence.group(1) if fence else stripped
    if not structured_prefix(stripped):
        return None
    try:
        obj=json.loads(candidate)
    except (ValueError,TypeError):
        # Code examples and Markdown links without internal fields remain valid.
        if explicit or _INTERNAL_KEYS.search(candidate) or re.match(r'^\s*(?:(?:[A-Za-zÀ-ÿ]{1,12}\s*)?\{\s*"|\[\s*(?:\{|\"|[\d\-]|true\b|false\b|null\b))',candidate):
            return "malformed_structured_output"
        return None
    if explicit:
        return None
    if isinstance(obj,dict):
        keys=set(obj)
        nested=obj.get("context")
        if isinstance(nested,dict):
            keys.update(nested)
        if isinstance(nested,dict) or keys & {"question_subject","glosses","language_hints","verified_rule","reasoning_evidence","saved_operator_identity","active_operator_profile","self_model","recent_session_turns","what_is_held_constant","what_changes","assumptions"}:
            return "internal_reference_output"
    return None
