"""Process-local QA interceptor. Never imported by the application.

Exercise a proposal before changing reply language or memory selection.
Only a weak incidental occupation/possession match may be left out of an
ordinary prompt. Never modify SQLite, explicit recalls or confirmed facts.
"""
from pathlib import Path
import re
import sys

root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
sys.path.insert(0,str(root/"qa"/"096"))

import mia_cognition
from mia_cognition import normalize, requested_language
from mia_mind import LocalModel, terms
import paired

detect=mia_cognition.conversational_language
answer=LocalModel.answer


def language(text,fallback="en"):
    original=detect(text,fallback)
    if requested_language(text) or re.search(r"\b(?:reply|respond|answer|responde|contesta) (?:in|en)\b",normalize(text)):
        return original
    # Derive evidence only from the speaker's own framing.
    bare=re.sub(r'“[^”]*”|«[^»]*»|"[^"]*"', ' ', text)
    if '¿' in bare or '¡' in bare:
        return original
    words=set(re.findall(r"[a-z]+",normalize(bare)))
    en=len(words & set("they she he her his we their that will do did does is are was have has how when would could should what which if of to on in at the for my you".split()))
    es=len(words & set("ella el los las su sus una un para le se la del por como que hace tienen con esta estoy tengo puedo quiero si cuando mi mis".split()))
    if en>=2 and en>=es+2:
        return 'en'
    if es>=2 and es>=en+2:
        return 'es'
    return original


def scoped(message,context):
    if any(context.get(k) for k in ('grounded_recall','reasoning_evidence','_turn_facts','shared_memories','selected_file')):
        return context
    words=terms(message)-{'have','own','work','tengo','trabajo'}
    if len(words)<5 or re.search(r'\b(?:remember\w*|recall|saved|told|earlier|before|my own|recuerd\w*|guard\w*|dije|antes|about me|sobre mi)\b',normalize(message)):
        return context
    def keep(row):
        fact=normalize(row['text'])
        if not re.fullmatch(r"(?:i have (?:a|an)|i own (?:a|an)|i work (?:in|at) (?:a|an)|tengo un[ao]?|trabajo en un[ao]?) [a-z]+(?: [a-z]+)?[.!]?",fact):
            return True
        if re.search(r'\b(?:allerg\w*|alerg\w*|condition|disability|asthma|asma|diagnos\w*|illness|intolerance|intolerancia|diet\w*)\b',fact):
            return True
        return len(terms(fact)&words)!=1
    return {**context,'relevant_memories':[row for row in context.get('relevant_memories',[]) if keep(row)]}


def instrumented(self,message,context):
    return answer(self,message,scoped(message,context))


if __name__=='__main__':
    mia_cognition.conversational_language=language
    LocalModel.answer=instrumented
    paired.main()
