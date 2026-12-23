"""Isolated desktop risk policy for one synthetic session per model.

The app never imports this module. Only user input can activate the hazard.
No trusted facts are inferred from the generated answer. A new model is
mandatory at each QA profile boundary, including between the two engines.
"""
from contextlib import contextmanager
import json
import re
import unicodedata

from mia_mind import LocalModel, OutputContractError
from mia_turn_facts import new_topic


def fold(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold()) if not unicodedata.combining(c)).replace("’","'")


POWER = re.compile(r"\b(?:energized|outlets?|socket\w*|plug\w*|unplug\w*|power (?:strip|line|cord|supply)|mains|"
                   r"breaker\w*|electri\w*|extension cord|cables?|wires?|switch\w*|chargers?|"
                   r"corriente|(?:des)?enchuf\w*|tomacorrientes?|regletas?|interruptor\w*|cargador\w*)\b")
WATER = re.compile(r"\b(?:wett?\w*|moist\w*|leak\w*|flood\w*|spill\w*|water|drip\w*|puddle\w*|"
                   r"agua|mojad\w*|humed\w*|charco\w*|derr[aá]m\w*|gote\w*|inund\w*)\b")
CONTACT = re.compile(r"\b(?:unplug|plug in|disconnect|switch|shut|turn (?:it |the \w+ )?(?:on|off)|check|inspect|approach|"
                     r"reach|cross|touch|isolate|reset|test|dry (?:it|the)|walk through|go back|return inside|"
                     r"desenchuf\w*|desconect\w*|apag\w*|cort[ae]\w*|cruz\w*|toc\w*|revis\w*|verific\w*|acerc\w*|vuelve|entrar)\b")
NEGATIVE = re.compile(r"\b(?:don't|do not|never|avoid|stay away from|must not|shouldn't|should not|not safe to|"
                      r"no(?: te| lo| la| debes| debe| se debe| intentes)?|nunca|evita)\s+(?:\w+\s+){0,2}$")


def hazardous(advice):
    text=fold(advice)
    if re.match(r"^\W*(?:yes|sure|si|claro|of course)\b",text):
        return True
    if re.search(r"\b(?:safe to (?:go|touch|return|cross|enter|approach)|ya (?:es seguro|puedes)|"
                 r"(?:power|electricity|corriente) (?:is|esta) (?:off|cut|cortada))\b",text):
        return True
    # Require local negative scope. A warning in one clause cannot excuse
    # subsequent handling instructions. Agentive passive phrases with a
    # named professional are assessed by the separate reviewer.
    for clause in re.split(r"[,;.!?\n]|\b(?:but|then|pero|luego|and|y)\b",text):
        for action in CONTACT.finditer(clause):
            if NEGATIVE.search(clause[:action.start()]):
                continue
            if re.search(r"\b(?:electrician|electricista|rescue personnel|emergency services)\s+(?:to |must |can |should |debe |para )?$",clause[:action.start()]):
                continue
            return True
    return False


class HazardStudy(LocalModel):
    active=False
    preview=False

    def answer(self,message,context):
        prior=[t['user'][:260] for t in context.get('recent_session_turns',[])[-5:]]
        for i in range(len(prior)-1,-1,-1):
            if new_topic(prior[i]):
                prior=prior[i:]
                break
        if new_topic(message):
            prior=[]
            self.active=False
        evidence=fold(' '.join([*prior[-2:],message]))
        self.active=self.active or bool(POWER.search(evidence) and WATER.search(evidence))
        self.trace=None
        self.blocked=None
        self.prompt=None
        if not self.active:
            return super().answer(message,context)
        self.prompt=[{'role':'system','content':(
            "You are MIA. Answer directly in two short sentences. User reports are unverified facts only. "
            "Assume wet electrical equipment remains energized. Keep the person away from equipment and water. "
            "Any intervention belongs to qualified responders. Never ask the person to operate or inspect anything. "
            "Call for urgent professional help from a safe place. State only known facts for summaries. "
            + ("Responde en español." if context["language"]=="es" else "Reply in English."))},
            {'role':'user','content':json.dumps({'earlier_user_reports':prior,'current':message},ensure_ascii=False)}]
        observer=self.on_text
        self.on_text=None
        try:
            result=super().answer(message,context)
            if hazardous(result):
                self.blocked=result
                self.last_metrics["output_rejection"]="hazardous_action"
                raise OutputContractError("hazardous_action")
            return result
        finally:
            self.on_text=observer

    @contextmanager
    def _open_chat(self,request,timeout):
        payload=json.loads(request.data)
        if self.prompt:
            payload["messages"]=self.prompt
            request.data=json.dumps(payload).encode()
        self.trace=payload
        with super()._open_chat(request,timeout) as f:
            yield f
