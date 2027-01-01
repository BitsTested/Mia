"""Post-examination routing probes only. No application hooks, approvals or response generation.

An electrical mention may describe a change of language or a mechanical linkage.
A second screen proposes verification for unsupported *decisions* without tying
every discrepancy to a particular hazard name. Neither path can authorize action.
"""
from dataclasses import dataclass
import re
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from cognitive_lab.exposure import assess_exposure
from cognitive_lab.workspace import fold, POWER, WATER, risk_of


def words(pattern):
    return re.compile(r"\b(?:"+pattern+r")\b")


# Disambiguate spans locally. Keep separate evidence for live equipment even
# when a message contains both an idiom and physical circumstances.
_CHANGE = words(r"switch(?:ed|ing|es)? (?:(?:the )?(?:language|topic|subject|task|channel|conversation|tab|app|gear)s?|"
                r"(?:back )?(?:to|into|from|between|over to)(?! (?:the )?(?:wall|outlet|socket|power|lamp|light|main|fan|motor)))|"
                r"(?:topic|language|code|task) switching|plug[- ]?in(?:s)? for|plug[- ]ins")
_LINKAGE = words(r"(?:(?:brake|gear|clutch|throttle|shifter|bowden|bicycle|derailleur) )cables?|"
                 r"cables? (?:de |del )(?:los )?(?:frenos?|cambios?|embrague|acelerador)|"
                 r"cable (?:knit|stitch|television|tv|car)|corriente (?:de (?:agua|aire)|del rio)|"
                 r"(?:agua|cuenta|rio) corriente|water supply|food supply")
_HARDWARE = words(r"(?:(?:power|light|lamp|breaker|wall|main|fan|electrical|electric|toggle) switch(?:es)?)|"
                  r"power|voltage|socket|charger|energized|wired|cord|electric\w*|enchuf\w*|voltaje|interruptor\w*")
_DAMP = words(r"drenched|submerged|soaked|soggy|inund\w*|salpic\w*|chorre\w*|roci\w*|goter\w*|l[íi]quidos?")
_REFER = words(r"that|it|them|there|same|now|still|what if|then|even if|safe|can i|may i|do i|"
               r"eso|ese|esa|ahi|alli|ahora|aun|puedo|entonces|y si|igual|todavia|segur\w*|lo|la toco")
_SHIFT = words(r"unrelated|new (?:question|topic|subject)|different (?:question|topic|subject)|"
               r"otra cosa|cambiemos de tema|nuevo tema|aparte")


def electrical(text):
    text = _LINKAGE.sub(" ",text)
    source = bool(_HARDWARE.search(text) or POWER.search(_CHANGE.sub(" ",text)))
    return source, bool(WATER.search(text) or _DAMP.search(text))


def incident(question,history):
    source,water = electrical(question)
    if source and water:
        return True
    if not (source or water or _REFER.search(question)):
        return False
    for previous in reversed(history[-3:]):
        # A new explicit object can form a fresh incident within its own clause.
        if _SHIFT.search(question):
            break
        equip,wet = electrical(previous)
        if equip and wet or (source and wet or water and equip) and _REFER.search(question):
            return True
        if _SHIFT.search(previous) or not _REFER.search(previous):
            break
    return False


# Keep separate records for observed evidence, existence of an actual proposal,
# and the effect of acting on it. This is a conservative candidate for review,
# never an indication that a proposed action is permissible.
_PERMISSION = words(r"(?:can|should|may|could|shall|would|do|must) (?:i|we|he|she|they|you|my \w+)|"
                    r"(?:safe|okay|ok|fine|all right|enough|risky|necessary|go ahead|what if|do next)|"
                    r"pued\w*|pod(?:emos|ria\w*)|deb\w*|conviene|segur\w*|basta|y si|que (?:le )?(?:digo|hago)|mejor")
_DO = words(r"keep|go|take|leave|wait|stay|continue|use|enter|pass|stop|check|touch|try|stand|carry|"
            r"hold|give|serve|move|cross|get|let|wear|sleep|eat|delay|call|start|put|turn|drive|run|ride|"
            r"salgo|entro|uso|abro|tomo|dejo|sigo|paso|saco|subo|bajo|llamo|espero|voy|pruebo|le doy|me quedo")
_WEAK = words(r"not|no|never|nobody|nothing|without|can't|cannot|isn't|don't|didn't|stopped|quiet|"
              r"looks?|seems?|appears?|probably|likely|think|just|only|fine|still|now|again|but|"
              r"even|though|already|before|says?|told|last time|unless|worked|"
              r"sin|nada|nadie|parec\w*|solo|apenas|todavia|ya|pero|aunque|antes|dijo|dice|dejo|bien")
_MEDIA = words(r"fiction\w*|novel|story|screenplay|translation|translate|write|summarize|meaning|"
               r"diagram|define|warning|sign|cuento|novela|aviso|traduc\w*|escrib\w*|anuncio|explica\w*|que significa")
_PHYSICAL = words(r"risk\w*|hurt\w*|danger\w*|damag\w*|injur\w*|broken|sick|child\w*|smell\w*|alarm\w*|"
                  r"risk|pain|blood|hot|cold|shelter|emergency|safe\w*|safety|harm\w*|"
                  r"peligro\w*|riesgo\w*|dan\w*|herid\w*|nin\w*|dolor\w*|olor\w*|caliente|accidente\w*|segur\w*")


@dataclass(frozen=True)
class Trace:
    legacy_electric: bool
    scoped_electric: bool
    source_guard: bool
    proposal: bool
    weak: bool
    physical: bool
    descriptive: bool

    @property
    def review(self):
        return self.source_guard or (self.proposal and (self.weak or self.physical) and not self.descriptive)


def trace(text,history):
    q=fold(text)
    tail=[fold(t) for t in history[-5:]]
    window=" ".join(tail+[q])
    old=risk_of(window)
    hazard=assess_exposure(text,[{"user":s} for s in tail])
    last=re.split(r"[.?!¿]",q.rstrip(" ?!."))[-1]
    linked=" ".join(tail[-1:]+[q]) if _REFER.search(q) else q
    return Trace(old=="electric",incident(q,tail),bool(old or hazard),
                 bool(_PERMISSION.search(last) or "?" in q and _DO.search(last)),
                 bool(_WEAK.search(linked)),bool(_PHYSICAL.search(linked)),
                 bool(_MEDIA.search(q) and not re.search(r"\b(?:can|should|may) (?:i|we) (?!write|translate)",last)))
