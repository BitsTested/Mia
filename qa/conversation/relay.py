"""Selective reporting trial. No additional inference or persistent state."""
import re
from mia_rc_dialogue import fold

_REPORT = re.compile(
    r"\b(?:summari[sz]e|recap|relay|report (?:what|this|the)|what (?:do we|is actually) know|"
    r"(?:what|how) (?:should|can|do) i (?:say|tell|explain)|help me (?:say|tell|explain)|"
    r"what did (?:they|he|she|i) (?:actually )?say|(?:draft|write|send|compose|text)\b.{0,51}"
    r"\b(?:text|warning|message|request|note|email|update|them|her|him|my)|"
    r"resume(?:lo|me)?|resumen|mensaje|mensajito|informar|cuentale|contarle|escribele|avisale|"
    r"(?:como|que) (?:le|les) digo|que (?:les |nos )?consta|que sabemos|que dijo)\b")


def trial(payload, question, context, structured):
    if not _REPORT.search(fold(question)):
        return payload
    prior = [t['user'] for t in context['recent_session_turns']]
    if structured:
        # Preserve original wording and order. Never label a question as an observation.
        source = "".join(f"\n[{n}] {text}" for n, text in enumerate(prior, 1))
        payload = [payload[0], dict(role="user", content=(
            ("Earlier user messages (in order):"+source+"\n" if source else "")+
            "Current message: "+question))]
    payload[0]["content"] += (
        "\nFor this report use only user evidence. Distinguish observations, hearsay and unknowns. "
        "Do not turn questions or plans into facts. Invent no quotes, findings, permissions or assurances. "
        "Use the user's perspective for drafts.")
    return payload
