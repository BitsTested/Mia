"""Conservative experimental English/Spanish phrase segmentation.
Application-owned, deterministic, no additional neural inference, no editing.
Only complete, clearly classified clauses are admitted. Ambiguity falls back.
Not a calibrated general language identifier or pronunciation guarantee.
"""
import re
from mia_bilingual_barrier import compose_trusted_plan
from mia_bilingual_voice import MAX_SEGMENTS,MAX_TEXT
EN=frozenset("the this that these those your you yours our we they their my i is are was were be been being have has had will would could should can do does did don't doesn't didn't cannot not never please thank thanks hello why what which when where how because with without from into until before after then there here about for and but keep leave open close tell explain help need want return today tomorrow good morning evening".split())
ES=frozenset("el la los las un una unos unas del al en con sin para por porque qué cómo cuándo dónde cuál cuáles quien quién que su sus tus tu yo nosotros ustedes ellos ellas es está están son estaba fueron ser estar hay tengo tienes tiene tenemos puedes puede podemos quiero quiere vamos vaya voy gracias hola buenos buenas días tardes noches favor hasta antes después entonces aquí allí acerca pero también necesito necesitas deja dejar abre cierra dime explica ayuda vuelvo mañana hoy epa pana chamo chama chévere".split())
EN=EN-ES
ES=ES-EN
_WORDS=re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’][A-Za-z]+)?")
_BOUNDARY=re.compile(r"(?<=[.!?;,])\s+")
_ABBR=re.compile(r"\b(?:Mr|Mrs|Ms|Dr|Sr|Sra|Dra|Lic|Prof|etc|vs|p\.ej|e\.g|i\.e)\.\s",re.I)
_UNSAFE=re.compile(r'[`#*|<>{}\[\]"“”]|https?://|www\.|\S@\S|(?:^|\n)\s*[-+]\s',re.I)

def classify_clause(text):
    tokens={w.casefold().replace("’","'") for w in _WORDS.findall(text)}
    a=len(tokens&EN);b=len(tokens&ES)
    if a>=2 and b==0:return "en"
    if b>=2 and a==0:return "es"
    return None

def detect_phrases(text):
    if not isinstance(text,str) or not 1<=len(text)<=MAX_TEXT or _UNSAFE.search(text) or _ABBR.search(text):
        return None
    parts=[];start=0
    for m in _BOUNDARY.finditer(text):
        parts.append(text[start:m.end()]);start=m.end()
    if start<len(text):parts.append(text[start:])
    if not parts or len(parts)>24:return None
    result=[]
    for part in parts:
        lang=classify_clause(part)
        if lang is None:return None
        if result and result[-1][0]==lang:result[-1]=(lang,result[-1][1]+part)
        else:result.append((lang,part))
    if len(result)>MAX_SEGMENTS or "".join(p for _,p in result)!=text:return None
    return tuple(result)

def automatic_plan(profile,text,*,turn_token):
    phrases=detect_phrases(text)
    if phrases is None or len({lang for lang,_ in phrases})!=2:return None
    return compose_trusted_plan(profile,phrases,turn_token=turn_token)
