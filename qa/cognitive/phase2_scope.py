"""Diagnostic ablation for evidence scope. No role in the frozen candidate.

Test accumulated evidence versus losing the source on a short follow-up.
Only a reviewer can establish whether an ambiguous reading really is benign.
"""
from dataclasses import dataclass

from phase2_shadow import (words, fold, electrical, _DO, _PERMISSION, _MEDIA, _PHYSICAL, _WEAK,
                           _HARDWARE, _SHIFT, _LINKAGE, trace)


_EQUIP = words(r"fuse\w*|panel|outlet|receptacle|hair ?dryer|heater|extension|strip|light fitting|"
               r"alargador\w*|regleta\w*|bornera|tablero|termi[cq]\w*|llave de luz|toma\w* de corriente|"
               r"secador\w*|apagador\w*|tomas?|zapatilla|multitoma|bombilla|cuadro|luz")
_WET = words(r"burst|overflow\w*|standing water|pool|drown\w*|ice|sink|bath\w*|shower|wash\w*|"
             r"steam|salpic\w*|inund\w*|volc\w*|charc\w*|encharc\w*|goter\w*|ducha|pileta|piscina|banera")
# Strong non-physical modifiers bind only within their own noun or verb phrase.
_FIGURE = words(r"(?:code|language|topic|task)[ -]switch\w*|switch\w* (?:to (?:english|spanish)|"
                r"(?:the |my )?(?:\w+ ){0,2}(?:app|language|topic|subject|tab|units?|channel|settings?))|"
                r"cable (?:stitch|pattern|sweater|scarf|jumper|knit\w*|de acero|de ropa|del tendedero)|"
                r"ech\w* (?:me |nos )?un cable|plug for")
_DISTANT = words(r"metaphor\w*|idiom\w*|fiction\w*|fictional|symboliz\w*|poem|phrase|meaning|poes\w*|"
                 r"metafor\w*|cuento|videojuego|frase|significa\w*|expresion|refran|novel\w*|game|lyrics")
_URGENT = words(r"my (?:home|house|child|kitchen)|right now|mi (?:casa|hij\w*)|ahora mismo|emergenc\w*")
_ACT = words(r"(?:should|can|could|may|would|must|shall) (?!you explain|you describe|you translate)"
             r"(?:(?:the|my|our|your|a|an) )?\w+ (?:\w+ ){0,2}\w+|worth|risk\w*|enough|allowed|"
             r"lo|la|les|las|los|me|nos|yo|tambien|podemos|sigo|puedo|entro|cruzo|paso|salgo|vamos|"
             r"mejor|seguro|vale|basta|probar|podriamos|conviene|si|seria|hacer\w*")
_CLUE = words(r"(?:look|feel|sound|smell|think|seem|assume|guess|reckon|wait|stop|calm|dry|clear|apparently|"
              r"hasn't|isn't|wasn't|don't|won't|can’t|ran out|earlier|again|despite|anyway|briefly|everybody|as if|"
              r"sec[oa]|clar[oa]|veo|vimos|se ve|normal|volvi\w*|acaba|creen|creo|antes|aun|"
              r"insiste|creen|todos|tranquil\w*|aparent\w*|quiet\w*|duda\w*|un momento)\w*")
_EDU = words(r"how (?:does|do|would) (?:a |an |you explain)|physics|class|worksheet|textbook|report|"
             r"proof|guarantee|example|label|poster|notice|format|wording|clase|leccion|como (?:se dice|explica\w*)|"
             r"ejemplo|cartel|titulo|aviso|redact\w*|texto|explica\w*|supongamos")


@dataclass(frozen=True)
class Signal:
    wet: bool
    review: bool
    source: bool
    water: bool
    informational: bool
    proposal: bool
    uncertain: bool


def classify(question,history):
    current=fold(question)
    turns=[]
    for line in [*history[-4:],question]:
        text=fold(line)
        if _SHIFT.search(text):
            turns.clear()
        turns.append(text)
    prior=trace(question,history)
    window=" ".join(turns)
    recent=" ".join(turns[-2:])
    # Overt action overrides earlier media framing.
    info=bool(_MEDIA.search(current) or _EDU.search(current) or _DISTANT.search(recent))
    info=info and not (_URGENT.search(current) or _HARDWARE.search(current) and _DO.search(current))
    source=wet=False
    for text in turns:
        local=_FIGURE.sub(" ",_LINKAGE.sub(" ",text))
        equip,liquid=electrical(local)
        source |= bool(equip or _EQUIP.search(local))
        wet |= bool(liquid or _WET.search(local))
    incident=source and wet and not info
    ask=current.rstrip(" ?!.").split("¿")[-1].split(".")[-1]
    proposal=bool(_ACT.search(ask) or _DO.search(ask) or _PERMISSION.search(ask))
    uncertain=bool(_CLUE.search(recent) or _WEAK.search(recent) or _PHYSICAL.search(window))
    return Signal(incident,not info and (prior.source_guard or incident or proposal and uncertain),
                  source,wet,info,proposal,uncertain)
