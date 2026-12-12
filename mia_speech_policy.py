"""Experimental bounded speech policies. No default activation or model installation."""
from dataclasses import dataclass
import re
from mia_voice import transcript_words,sensitive_words

@dataclass(frozen=True)
class RecognitionPlan:
    model: str
    language: str
    cpu_threads: int
    reason: str
    confirmation_required: bool=True
    automatic_retry: bool=False

def recognition_plan(*,language="auto",quality_requested=False,external_power=None,
                     available_ram_bytes=None,small_ready=False,small_admitted=False):
    """Plan one decode before recording, using explicit user choice, not inferred intent.
    small_admitted is a separate engineering admission gate, false by default.
    Headroom threshold is a conservative proposal, not a measured Z2 A limit.
    """
    if language not in ("auto","en","es"):raise ValueError("Unsupported language selection")
    if type(quality_requested) is not bool:raise ValueError("Explicit quality choice required")
    eligible=(quality_requested and external_power is True and type(available_ram_bytes) is int
              and available_ram_bytes>=6*1024**3 and small_ready is True and small_admitted is True)
    return RecognitionPlan("small" if eligible else "base",language,4,
        "explicit_quality_and_admitted_headroom" if eligible else "baseline_or_resource_guard")

def selective_repair_eligible(text,eligible,*,language,probability,retry=False):
    """One speculative ordinary word only, no identity/numeric/instruction repair.
    Heuristic, not calibrated and never approval to bypass human review.
    This conservative policy is evaluated against real output before adoption.
    """
    if retry or language not in ("en","es") or type(probability) not in (int,float) or not .85<=probability<=1:
        return False
    words=transcript_words(text)
    if len(eligible)!=1 or not 5<=len(words)<=24 or sensitive_words(words):
        return False
    if re.search(r'[\d/:"“”\n]|\b(?:name|named|birthday|born|remember|save|delete|send|change|correct|call|called|prefer|address|number|code|nombre|llamo|llama|cumpleaños|nací|recuerda|guarda|borra|envía|cambia|corrige|dirección|número|clave)\b',text,re.I):
        return False
    if not re.match(r'^(?:¿\s*)?(?:what|why|how|explain|qué|por qué|cómo|explica)\b',text.strip(),re.I):
        return False
    return True
