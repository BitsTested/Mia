"""MIA v0.3: bilingual cognition, curiosity and bounded learning."""
import ast
import json
import math
import operator
import re
import sqlite3
import unicodedata
from datetime import datetime
from time import perf_counter

from mia_mind import Mind, VERSION, inline_language_task, main
from mia_physics import qualitative_physics
from mia_awareness import CHARACTER_IDENTITY, PROJECT_ORIGIN
from mia_memory import Fact, interpret_fact, memory_key, preference, personal_identity_fact
from mia_context import rank_records, possessive_subject, placement_report
from mia_plan_testimony import plan_evidence, direct_plan_reply, plan_question

PERSONALITY = {
    "traits": ["curious", "patient", "analytical", "honest about uncertainty"],
    "drive": "Explore gaps in knowledge, ask questions, practice and retain corrections.",
    "boundary": "Curiosity is a designed behavior, not evidence of feelings or consciousness.",
}

def normalize(text):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                            if not unicodedata.combining(c)).split())

def calculate(expression):
    """Evaluate a limited arithmetic grammar, never executable Python."""
    expression = expression.strip().replace("×", "*").replace("÷", "/").replace("−", "-")
    if len(expression) > 100 or not re.fullmatch(r"[0-9+\-*/(). \t]+", expression):
        raise ValueError("Unsupported expression")
    tree = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 40:
        raise ValueError("Expression too complex")
    ops = {ast.Add: operator.add, ast.Sub: operator.sub,
           ast.Mult: operator.mul, ast.Div: operator.truediv}
    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            value = visit(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        elif isinstance(node, ast.BinOp) and type(node.op) in ops:
            value = ops[type(node.op)](visit(node.left), visit(node.right))
        else:
            raise ValueError("Unsupported operation")
        if not math.isfinite(value) or abs(value) > 10**12:
            raise ValueError("Result out of bounds")
        return value
    return visit(tree.body)


def order_tasks(spec):
    """Topological ordering of named tasks with explicit prerequisites."""
    parts = [p.strip() for p in spec.split(";") if p.strip()]
    if not 1 <= len(parts) <= 25:
        raise ValueError("Provide 1–25 tasks")
    deps = {}
    for part in parts:
        task, sep, requirements = part.partition("<-")
        task = task.strip()
        if not task or len(task) > 80 or task in deps:
            raise ValueError("Invalid or duplicate task")
        if sep and not requirements.strip():
            raise ValueError("Missing prerequisite")
        deps[task] = {r.strip() for r in requirements.split(",") if r.strip()} if sep else set()
    if any(not requirements <= deps.keys() for requirements in deps.values()):
        raise ValueError("Unknown prerequisite")
    result = []
    while len(result) < len(deps):
        ready = next((task for task, requirements in deps.items()
                      if task not in result and requirements <= set(result)), None)
        if ready is None:
            raise ValueError("Circular prerequisites")
        result.append(ready)
    return result



EN_COUNTS = {word:index for index,word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
ES_COUNTS = {word:index for index,word in enumerate(
    "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte".split())}
NUMBER_ONLY = re.compile(
    r"(?:\s+|[.,;]\s*)(?:answer with (?:the )?(?:final )?(?:number|result) only|"
    r"(?:the )?(?:final )?(?:number|result) only|(?:responde )?s[oó]lo (?:con )?el (?:n[uú]mero|resultado)(?: final)?)[.!]?$",
    re.I,
)
SAVED_FACT_CORRECTION = re.compile(
    r"(?:(?:please[, ]+)?correct (?:this|my) saved fact|"
    r"(?:por favor[, ]+)?(?P<spanish>corrige este dato guardado))\s*[:,]\s*(?P<statement>.+)",
    re.I,
)
SESSION_TERM = r"['\"“«]?(?P<term>[^\W\d_][\w-]{0,39})['\"”»]?"
SESSION_DEFINITION = re.compile(
    rf"(?:for this (?:chat|conversation|session) only|just for this (?:chat|conversation|session)|"
    rf"(?P<spanish>s[oó]lo (?:para|en) esta (?:conversaci[oó]n|sesi[oó]n)))[,:]?\s+"
    rf"(?:(?:the (?:invented )?word|la palabra(?: inventada)?)\s+)?{SESSION_TERM}\s+"
    r"(?:means|significa)\s+(?P<definition>[^.?!\n]{1,240}?)"
    r"(?:[.]\s+(?:reply|respond|answer|responde|contesta)(?: with| con)?\s+"
    r"['\"“«]?(?P<acknowledgment>[^\W\d_][\w-]{0,23})['\"”»]?)?[.!]?",
    re.I,
)
SESSION_DEFINITION_QUERY = re.compile(
    rf"(?:what does {SESSION_TERM} mean|(?P<spanish>qu[eé] significa)\s+"
    rf"['\"“«]?(?P<spanish_term>[^\W\d_][\w-]{{0,39}})['\"”»]?|"
    r"what did i say ['\"“«]?(?P<recalled_term>[^\W\d_][\w-]{0,39})['\"”»]? means)"
    r"[?]?(?:\s*(?:answer briefly|responde brevemente)[.!]?)?",
    re.I,
)

def grouped_subtraction(message):
    """Recognize the supported equal-group templates, including small spoken counts."""
    # Canonical accents are interchangeable, but compatibility characters
    # such as superscript digits must never become ordinary operands.
    text = " ".join("".join(c for c in unicodedata.normalize("NFD", message.casefold())
                            if not unicodedata.combining(c)).split())
    text, only_number = NUMBER_ONLY.subn("", text)
    count = r"([0-9]{1,6}|[a-z]+)"
    english = re.fullmatch(
        rf"(?:a|the) [a-z]+ (?:has|contains) {count} (?P<group>[a-z]+), each (?:with|containing) "
        rf"{count} (?P<item>[a-z]+)\. {count} (?P=item) (?:are|were) (?:lost|removed|given away|sold|used)\. "
        r"how many(?: (?P=item))? (?:remain|are left)\??", text)
    spanish = re.fullmatch(
        rf"hay {count} (?P<group>[a-z]+) con {count} (?P<item>[a-z]+) cada un[ao]\. "
        rf"se (?:regalan|pierden|retiran|venden|usan) {count} (?P=item)\. ¿?cuant[oa]s(?: (?P=item))? quedan\?", text)
    match = english or spanish
    if not match:
        return None
    vocabulary = ES_COUNTS if spanish else EN_COUNTS
    # Named group/item captures do not supply quantities.
    try:
        groups, per_group, removed = [int(word) if word.isdecimal() else vocabulary[word]
                                       for word in (match[1],match[3],match[5])]
    except KeyError:
        return None
    remaining = groups * per_group - removed
    return ("es" if spanish else "en", groups, per_group, removed, remaining, bool(only_number))


def arithmetic_evidence(message):
    """Bounded arithmetic evidence; not an answer to an unrestricted word problem.

    Recognize the same explicit grammar as deterministic skills. No inference
    of hidden quantities, conversions or incompatible units. A neural caller
    can use this independently computed evidence without bypassing generation.
    """
    natural = re.sub(r"^mia(?:\s*[,!:]\s*|\s+)", "", message.strip(), count=1, flags=re.I).lstrip("¿¡")
    grouped = grouped_subtraction(natural)
    if grouped:
        language, groups, per_group, removed, remaining, only = grouped
        return {"kind":"equal_groups_subtraction","language":language,
                "expression":f"{groups} * {per_group} - {removed}",
                "groups":groups,"per_group":per_group,"removed":removed,
                "status":"verified" if remaining>=0 else "inconsistent",
                "result":str(remaining) if remaining>=0 else None,"number_only":only}
    expression, only = NUMBER_ONLY.subn("",natural)
    match = re.fullmatch(r"(?:what is|calculate|(?P<spanish>cu[aá]nto es|calcula))\s+"
                         r"(?P<expression>[0-9+\-*/(). ×÷−]+)\??",expression,re.I)
    if not match:
        return None
    try:
        result=format(calculate(match["expression"]),".12g")
    except (ValueError,SyntaxError,ArithmeticError):
        result=None
    return {"kind":"expression","language":"es" if match["spanish"] else "en",
            "expression":match["expression"].strip(),"status":"verified" if result is not None else "unsupported",
            "result":result,"number_only":bool(only)}


def contextual_reasoning_evidence(message, turns):
    """Resolve only explicit session definitions and prior verified arithmetic.

    Only original user text and authenticated runtime outcome are sources.
    Generated assistant assertions cannot become verified calculations.
    """
    natural=message.strip().lstrip("¿¡")
    query=SESSION_DEFINITION_QUERY.fullmatch(natural)
    if query:
        key=(query["term"] or query["spanish_term"] or query["recalled_term"]).casefold()
        for turn in reversed(turns):
            earlier=SESSION_DEFINITION.fullmatch(turn["user"])
            if earlier and earlier["term"].casefold()==key:
                return {"kind":"session_definition","term":earlier["term"],
                        "definition":earlier["definition"].strip(),
                        "source":"operator_statement_in_current_session",
                        "language":"es" if query["spanish"] else "en"}
        # A general dictionary question without a prior explicit definition
        # retains ordinary contextual handling rather than inventing evidence.
        return None
    evidence=attributed_evidence(message,turns)
    if evidence is not None:
        return evidence
    # A narrow named-entity relation in the current session. Use only the
    # operator's original declarative statement, not an assistant reply.
    # Conflicting saved profile/shared evidence is handled by the caller.
    usage=re.fullmatch(r"what(?: (?:tool|material|instrument|equipment|device))? does (?:the )?"
                       r"(?P<entity>project|device|workshop|lab|team) (?P<name>[\w-]{1,40}) use[?]?",
                       natural,re.I)
    if usage:
        for turn in reversed(turns):
            prior=re.fullmatch(r"(?:the )?(?:fictional |test )?"
                               r"(?P<entity>project|device|workshop|lab|team) (?P<name>[\w-]{1,40}) uses "
                               r"(?P<value>[^.?!\n]{1,160})[.](?: (?:Reply|Respond|Answer) [\w-]{1,24}[.!]?)?",
                               turn["user"],re.I)
            if prior and all(prior[key].casefold()==usage[key].casefold() for key in ("entity","name")):
                return {"kind":"session_statement","entity":prior["entity"],"name":prior["name"],
                        "relation":"uses","value":prior["value"],"language":"en",
                        "source":"operator_statement_in_current_session"}
    if re.fullmatch(r"(?:explain (?:the result of )?(?:the |your )?(?:previous|last) calculation|"
                    r"how did you (?:get|calculate) (?:that|the previous result)|"
                    r"explica (?:el resultado de )?(?:la |tu )?(?:ultima|anterior) (?:operacion|calculo)|"
                    r"como (?:obtuviste|calculaste) (?:ese|el anterior) resultado)",
                    normalize(natural).strip("?.!")):
        # The most recent conversational turn must actually be verified math.
        # Do not select an old result after an unrelated or unverified turn.
        if turns and turns[-1]["status"]=="verified_rule":
            prior=turns[-1]
            evidence=arithmetic_evidence(prior["user"])
            if evidence and evidence["status"]=="verified" and re.search(
                    r"(?<![\d.])"+re.escape(evidence["result"])+r"(?![\d])",prior["mia"]):
                return {"kind":"verified_calculation","calculation":evidence,
                        "source":"previous_runtime_verified_calculation",
                        "language":"es" if normalize(natural).startswith(("explica","como")) else "en"}
        return {"kind":"verified_calculation_missing","language":"es" if normalize(natural).startswith(("explica","como")) else "en"}
    return None



def requested_language(text):
    n=normalize(text).strip("¿?¡!., ")
    n=re.sub(r"^mia(?:\s*[,!:]\s*|\s+)","",n)
    en=re.fullmatch(r"(?:please[ ,]+)?(?:(?:can|could|would) you )?(?:(?:speak|talk|respond|reply|chat|communicate)(?: (?:to|with) me)? (?:in )?|with me in |switch to |in )(english|spanish)(?:[ ,]+please)?",n)
    if en:
        return "es" if en[1]=="spanish" else "en"
    es=re.fullmatch(r"(?:por favor[ ,]+)?(?:habla(?:me| conmigo)?|hablemos|responde(?:me)?|contesta(?:me)?|cambia|en)(?: en| a)? (espanol|ingles)(?:[ ,]+por favor)?",n)
    if es:
        return "es" if es[1]=="espanol" else "en"
    return None

def conversational_language(text, fallback="en"):
    """Conservative language hint, not a general-purpose language classifier."""
    requested=requested_language(text)
    if requested:
        return requested
    n=normalize(text)
    explicit = re.search(r"[?!.;,]\s*(?:(?:reply|respond|answer) in (english|spanish)|(?:responde|contesta) en (ingles|espanol))[.!]?\s*$", n)
    if explicit:
        return "es" if (explicit[1] or explicit[2]) in ("spanish", "espanol") else "en"
    words=set(re.findall(r"\w+",n))
    es=set("hola buenos buenas gracias dime puedes quiero necesito donde quien cual cuales como estas somos estoy para contigo conmigo eres tienes hablas entiendo espanol castellano explicar explica porque nosotros ustedes vamos hablar puedo ayudame podrias recordarme repetirme decirme recuerdas recuerdo cumpleanos naci nacimiento".split())
    en=set("hello thanks please what which where who why would could should can tell explain help think want need understand english speak are about with your my you the and".split())
    # A complete greeting can switch languages even after a previous Spanish
    # turn. Do not reinterpret the language of a longer utterance by its opener.
    if words & {"morning","afternoon","evening","how","hi","hey"}:
        from mia_context import everyday_check_in
        if everyday_check_in(text)=="social_check_in" and not words & {"hola","buenas","buenos","como","que"}:
            return "en"
    # High-signal regional greetings and colloquial markers supplement, not
    # override, explicit language requests and ordinary grammatical evidence.
    regional_es = set("epa chamo chama pana chevere quiubo parce parcero bacano cachai bacan porfa xfa tqm ntp kiero".split())
    regional_en = set("night jawn jawns drawlin boul youse tryna wanna gotta idk lmk pls thx".split())
    # Brief declarative corrections often have neither punctuation nor a
    # question word. Don't keep the previous turn's language by accident.
    es.update("fecha hoy hora dia recuerdas recuerdos acuerdas apellido ayer perdon correccion rectifico alergia alergias alergico alergica mejor dijeron acaban avisaron prefiero sabemos ahora".split())
    # An imperative may lack inverted punctuation, especially in transcripts.
    # Use the grammar rather than treating an isolated object name as a switch.
    if re.match(r"^(?:mia[ ,]+)?(?:por favor[ ,]+)?(?:escribe(?:me)?|redacta|cuenta(?:me)?|"
                r"haz(?:me)?|muestra(?:me)?|dame|saluda(?:me)?|repite|dime|recuerda)\b",n):
        es.update({"escribe","escribeme","redacta","cuenta","cuentame","haz","hazme","muestra",
                   "muestrame","dame","saluda","saludame","repite","recuerda","mi","un","una","el","la"})
    en.update("sorry correction actually allergic allergy meant checked instead prefer".split())
    # A new English question can follow a Spanish exchange without a
    # pronoun or article. Only count an auxiliary at the start of a clause.
    if re.search(r"(?:^|[.!?]\s+)(?:is|does|did|will|has|have|was|were)\s+",n) and not words & es:
        return "en"
    a,b=len(words&es),len(words&en)
    a += len(words & regional_es)
    b += len(words & regional_en)
    if any(c in text for c in "¿¡") or a>=2 and a>b:
        return "es"
    if b>=2 and b>a or b>=1 and a==0:
        return "en"
    if a>b and a>=1 and b==0:
        return "es"
    return fallback


def clock_question(text):
    """Recognize current local clock requests, not arbitrary date calculations."""
    n = normalize(text).strip("¿?¡!., ")
    n = re.sub(r"^(?:hey |please |por favor )", "", n)
    n = re.sub(r"(?: please| por favor)$", "", n)
    en = {
        "what time is it": "time", "what time is it now": "time", "what's the time": "time",
        "what is the time": "time", "what is the current time": "time", "current time": "time",
        "can you tell me the time": "time", "tell me the time": "time", "check the time": "time",
        "what's today's date": "date", "what is today's date": "date", "what is the date": "date",
        "what's the date": "date", "what date is it": "date", "what day is it": "date",
        "what day is it today": "date", "what day is today": "date", "today's date": "date",
        "what is the current date": "date", "tell me today's date": "date",
        "what is the date and time": "both", "what's the date and time": "both",
        "what is the current date and time": "both", "date and time": "both",
        "check the date and time": "both", "can you check the date and time": "both",
        "tell me the date and time": "both", "what time and date is it": "both",
        "check your internal clock": "both", "check your clock": "both",
        "what does your internal clock say": "both",
    }
    es = {
        "que hora es": "time", "que hora es ahora": "time", "dime la hora": "time",
        "me dices la hora": "time", "puedes decirme la hora": "time", "hora actual": "time",
        "que fecha es hoy": "date", "cual es la fecha de hoy": "date",
        "que dia es hoy": "date", "que dia es": "date", "dime la fecha": "date",
        "fecha y hora": "both", "que fecha y hora es": "both", "que dia y hora es": "both",
        "dime la fecha y la hora": "both", "cual es la fecha y hora actual": "both",
        "revisa tu reloj interno": "both", "revisa tu reloj": "both",
    }
    if n in en:
        return "en", en[n]
    if n in es:
        return "es", es[n]
    return None


# Bounded read-only grammar. Never interpret arbitrary words as a saved name,
# infer relationships, or use generated assistant text as operator testimony.
_RELATIONSHIPS = {
    "cat": "cat", "gato": "cat_m", "gata": "cat_f",
    "dog": "dog", "perro": "dog_m", "perra": "dog_f",
    "son": "son", "hijo": "son", "daughter": "daughter", "hija": "daughter",
    "wife": "wife", "esposa": "wife", "husband": "husband", "esposo": "husband",
    "mother": "mother", "madre": "mother", "father": "father", "padre": "father",
    "brother": "brother", "hermano": "brother", "sister": "sister", "hermana": "sister",
    "friend": "friend", "amigo": "friend_m", "amiga": "friend_f",
}
_ROLE = "|".join(_RELATIONSHIPS)
_NAME_PART = r"[^\W\d_]+(?:[-'’][^\W\d_]+)*\.?"
_NAME = rf"{_NAME_PART}(?: +{_NAME_PART}){{0,7}}"
# Match separate words, not initials or components of O'Neil and similar names.
_NAME_DISALLOWED = re.compile(r"(?<!\S)(?:not|never|no|nunca|and|or|but|maybe|perhaps|if|y|o|pero|quizas|tal vez|si)(?!\S)", re.I)


def recall_question(text):
    """Strip one explicit salutation and polite wrapper, not arbitrary clauses."""
    n = normalize(text).replace("’", "'").strip("¿?¡!., ")
    n = re.sub(r"^(?:hello|hi|hey|epa|hola|oye)(?:[,! ]+mia)?[,! ]+", "", n, count=1)
    n = re.sub(r"^mia[,!: ]+", "", n, count=1)
    n = re.sub(r"^(?:please|por favor)[, ]+", "", n, count=1)
    n = re.sub(r"[, ]+(?:please|por favor|porfa)$", "", n, count=1)
    return n.strip("¿?¡!., ")


def recognized_recall_language(text):
    """Language of an already recognized recall clause, independent of history.

    Use the grammatical question, not a saved name/value or greeting. For
    compound identity requests the first recognized clause selects the reply
    language. An explicit final language instruction (where the route accepts
    one) takes precedence. This never admits a new intent.
    """
    n = normalize(text)
    explicit = re.search(r"[?!.;,]\s*(?:(?:reply|respond|answer) in (english|spanish)|(?:responde|contesta) en (ingles|espanol))[.!]?\s*$", n)
    if explicit:
        return "es" if (explicit[1] or explicit[2]) in ("spanish", "espanol") else "en"
    return "es" if re.match(
        r"^(?:de que (?:color|material)|describe tu|donde|cuando|cual|que|quien|como|con quien|"
        r"en que|de donde|te acuerdas|recuerdas|recuerdame|sabes|dime|puedes|podrias)\b", recall_question(text)
    ) else "en"


def relationship_query(text):
    n = recall_question(text)
    match = re.fullmatch(
        rf"(?:what(?:'s| is) (?:the name of my (?P<a>{_ROLE})|my (?P<b>{_ROLE})'s name)|"
        rf"(?:do you remember|can you (?:recall|tell me|repeat)) my (?P<c>{_ROLE})'s name|"
        rf"what (?:did i tell you|do you remember) my (?P<d>{_ROLE}) (?:was|is) called|"
        rf"(?:cual es el nombre de|como se llama|recuerdas el nombre de|recuerdas como se llama|dime el nombre de) mi (?P<e>{_ROLE}))", n)
    if match:
        return _RELATIONSHIPS[next(v for v in match.groupdict().values() if v)]


def relationship_statement(text):
    s = text.strip(" .!¡")
    match = re.fullmatch(
        rf"(?:my (?P<a>{_ROLE}) (?:is named|is called)|my (?P<b>{_ROLE})['’]s name is|"
        rf"mi (?P<c>{_ROLE}) se llama|el nombre de mi (?P<d>{_ROLE}) es) (?P<value>{_NAME})",s,re.I)
    if not match or _NAME_DISALLOWED.search(normalize(match["value"])):
        return None
    role = next(match[k] for k in ("a","b","c","d") if match[k])
    return _RELATIONSHIPS[role.casefold()], match["value"].strip()


_NICKNAME = re.compile(
    rf"(?:call me|i go by|my nickname is|me dicen|ll[aá]mame|mi apodo es) ({_NAME_PART})", re.I)


def identity_clauses(text):
    """Read one or two complete identity assertions without mutating old rows."""
    s = text.strip(" .!¡")
    parts = re.split(r";\s*|(?<=\.)\s+(?=(?:my |mi |me llamo |i was born |nac[ií] el ))|"
                     r"\s+(?:and|y)\s+(?=(?:my (?:birthday|birth date|date of birth|(?:full )?name) is|"
                     r"mi (?:cumplea[ñn]os|fecha de nacimiento|nombre(?: completo)?) es|me llamo|i was born|nac[ií] el)\b)",s,flags=re.I)
    if len(parts) == 1:
        parts = re.split(r"(?:,? (?:but |and |pero |y )?)(?:you can )?(?=(?:call me|ll[aá]mame|me dicen|i go by) )", s, flags=re.I)
    if len(parts)>2:
        return ()
    facts = [Fact("operator", "nickname", m[1]) if (m := _NICKNAME.fullmatch(part))
             else personal_identity_fact(part) for part in parts]
    if any(f is None or f.subject!="operator" or
           (f.relation in ("personal_name","nickname") and _NAME_DISALLOWED.search(normalize(f.value))) or
           (f.relation=="birthday" and re.search(r"\b(?:not|never|no|nunca|maybe|perhaps|quizas|if|si)\b",normalize(f.value)))
           for f in facts):
        return ()
    if len(facts)==2 and facts[0].relation==facts[1].relation:
        return ()
    return tuple(facts)


def session_color_query(text):
    n=recall_question(text)
    m=re.fullmatch(r"(?:what colou?r was (?:the )?(.{1,80}?) i (?:described|mentioned|told you about) earlier|"
                   r"de que color era (?:el |la )?(.{1,80}?) que te (?:describi|mencione) antes)",n)
    return next((v for v in m.groups() if v),None) if m else None


def session_color_statement(text, entity):
    # Match only a complete affirmative user assertion; no model output,
    # quoted speech, questions, commands or inferred colors.
    n=normalize(text).strip(" .!")
    m=re.fullmatch(r"(?:the |el |la )?"+re.escape(entity)+
        r"(?: (?:in|en|on|sobre) (?:the |el |la )?[\w -]{1,50})? (?:is|was|es|era) "
        r"(?P<color>[\w-]+(?: [\w-]+){0,2})",n)
    if not m or re.search(r"\b(?:not|no|never|nunca|maybe|quizas|and|or|y|o)\b",m["color"]):
        return None
    # A bounded color vocabulary prevents a generic descriptor becoming a color.
    value=m["color"].removesuffix("-colored").removesuffix("-coloured")
    palette={"red","blue","green","yellow","black","white","orange","purple","pink","gray","grey","brown","copper","silver","gold","teal","violet","amber","rojo","roja","azul","verde","amarillo","amarilla","negro","negra","blanco","blanca","naranja","morado","morada","rosado","rosa","gris","marron","cobre","plateado","dorado"}
    return value if value in palette else None


def session_color_evidence(message, turns):
    """Bounded testimony from the operator, never earlier assistant replies."""
    entity=session_color_query(message)
    if entity is None:
        return None
    values={}
    # Explicit correction is recognized only for the same exact subject
    # description; a different location or unresolved pronoun is ambiguous.
    for turn in turns:
        n=normalize(turn["user"]).strip(" .!")
        correction=re.match(r"^(?:actually|correction|en realidad|correccion)[,: ]+",n)
        body=n[correction.end():] if correction else n
        value=session_color_statement(body,entity)
        if value:
            subject=re.split(r" (?:is|was|es|era) ",body,maxsplit=1)[0]
            subject=re.sub(r"^(?:the|el|la) ","",subject)
            current=values.setdefault(subject,set())
            if correction:
                current.clear()
            current.add(value)
        elif correction and (re.search(r"\b"+re.escape(entity)+r"\b",body) or
                             re.match(r"(?:it|its|eso|esa|ese|su)\b",body)):
            # An unresolved later correction could invalidate the old answer.
            return None
    distinct=sorted(set().union(*values.values())) if values else []
    if not distinct:
        return None
    return {"kind":"session_color","entity":entity,
            "status":"saved" if len(distinct)==1 else "conflict",
            "values":distinct,"source":"operator_statement_in_current_session",
            "language":"es" if recall_question(message).startswith("de que color") else "en"}


# Evidence attribution is independent of lexical retrieval rank. An explicit
# retrospective question addresses what this operator said in this session,
# not independent truth, persistent storage or previous assistant output.
_ATTRIBUTE_NAMES = {"color":"color","colour":"color","material":"material",
                    "weight":"weight","peso":"weight","length":"length",
                    "longitud":"length","capacity":"capacity","capacidad":"capacity",
                    "size":"size","tamano":"size"}
_ATTR = "|".join(_ATTRIBUTE_NAMES)
_PRONOUN_SUBJECT = {"it","that","this","eso","esto","ese","esa","el","ella"}
def attribution_request(text):
    n = recall_question(text)
    n = re.sub(r"^(?:(?:can|could|would) you (?:remind me|tell me)(?: of)? |(?:puedes|podrias) (?:recordarme|decirme) )", "", n, count=1)
    # A named subject plus explicit temporal/speaker scope is required.
    patterns = (
        (rf"what (?P<a>{_ATTR}) was (?:the )?(?P<s>[\w -]{{1,80}}?) i (?:described|mentioned|told you about) earlier", "said", "en"),
        (rf"what was the (?P<a>{_ATTR}) of (?:the )?(?P<s>[\w -]{{1,80}}?) i (?:described|mentioned|told you about) earlier", "said", "en"),
        (rf"de que (?P<a>{_ATTR}) era (?:el |la )?(?P<s>[\w -]{{1,80}}?) que te (?:describi|mencione) antes", "said", "es"),
        (rf"cual era el (?P<a>{_ATTR}) de (?:el |la )?(?P<s>[\w -]{{1,80}}?) que te (?:describi|mencione) antes", "said", "es"),
        (rf"what (?P<a>{_ATTR}) is (?:the )?(?P<s>[\w -]{{1,80}}?) now", "current", "en"),
        (rf"what is the (?P<a>{_ATTR}) of (?:the )?(?P<s>[\w -]{{1,80}}?) now", "current", "en"),
        (rf"de que (?P<a>{_ATTR}) es (?:el |la )?(?P<s>[\w -]{{1,80}}?) ahora", "current", "es"),
        (rf"cual es el (?P<a>{_ATTR}) (?:de (?:el |la )?|del )(?P<s>[\w -]{{1,80}}?) ahora", "current", "es"),
        (rf"what (?P<a>{_ATTR}) was (?P<s>it|that|this)", "said", "en"),
        (rf"de que (?P<a>{_ATTR}) era (?P<s>eso|esto|ese|esa)", "said", "es"),
    )
    for pattern,intent,language in patterns:
        match=re.fullmatch(pattern,n)
        if match:
            return {"entity":match["s"],"attribute":_ATTRIBUTE_NAMES[match["a"]],
                    "intent":intent,"language":language}
    return None

def _attribute_statement(text, request):
    entity=request["entity"]
    attribute=request["attribute"]
    n=normalize(text).strip(" .!")
    if attribute=="color":
        value=session_color_statement(n,entity)
        if value:
            subject=re.split(r" (?:is|was|es|era) ",n,maxsplit=1)[0]
            return re.sub(r"^(?:the|el|la) ","",subject),value
    # Bounded literal attribute grammar; no inference from generic adjectives.
    subject=r"(?:the |el |la )?"+re.escape(entity)+r"(?: (?:in|en|on|sobre) (?:the |el |la )?[\w -]{1,50}?)?"
    aliases="|".join(a for a,v in _ATTRIBUTE_NAMES.items() if v==attribute)
    patterns=[rf"(?P<s>{subject})(?:'s|) (?:{aliases}) (?:is|was|es|era) (?P<v>[^.!?;\n]{{1,80}})",
              rf"(?:the |el |la )?(?:{aliases}) (?:of|de) (?P<s>{subject}) (?:is|was|es|era) (?P<v>[^.!?;\n]{{1,80}})"]
    if attribute=="material":
        patterns.append(rf"(?P<s>{subject}) (?:is made of|was made of|esta hech[oa] de|era de|es de) (?P<v>[^.!?;\n]{{1,80}})")
    if attribute=="weight":
        patterns.append(rf"(?P<s>{subject}) (?:weighs|weighed|pesa|pesaba) (?P<v>[^.!?;\n]{{1,80}})")
    for pattern in patterns:
        match=re.fullmatch(pattern,n)
        if not match:
            continue
        value=match["v"].strip()
        if re.search(r"\b(?:not|no|never|nunca|maybe|perhaps|quizas|if|si|or|o|and|y|but|pero)\b",value):
            continue
        if attribute=="color":
            value=session_color_statement(entity+" is "+value,entity)
            if not value:
                continue
        return re.sub(r"^(?:the|el|la) ","",match["s"]),value
    return None

def attributed_evidence(message, turns, saved=()):
    """Resolve explicit question scope before selecting evidence.

    Saved rows are separate testimony, never proof of present world state.
    No assistant message enters this packet. Only current operator text can
    answer what the operator said earlier in this session. Unsupported named
    statements remain candidates for neural interpretation; no fabricated value.
    """
    request=attribution_request(message)
    if request is None:
        return None
    result={"kind":"session_color" if request["attribute"]=="color" else "attributed_attribute",
            **request,"source":"operator_statement_in_current_session",
            "status":"missing","values":[]}
    entity=request["entity"]
    if entity in _PRONOUN_SUBJECT:
        result["status"]="ambiguous"
        return result
    named=re.compile(r"(?<!\w)"+re.escape(entity)+r"(?!\w)")
    values={}
    candidates=[]
    unresolved=False
    for turn in turns:
        raw=turn["user"]
        n=normalize(raw).strip(" .!")
        correction=re.match(r"^(?:actually|correction|en realidad|correccion)[,: ]+",n)
        body=n[correction.end():] if correction else n
        fact=_attribute_statement(body,request)
        if fact:
            subject,value=fact
            current=values.setdefault(subject,set())
            if correction:
                current.clear()
            current.add(value)
        elif correction and (named.search(body) or re.match(r"(?:it|its|eso|esa|ese|su)\b",body)):
            unresolved=True
        elif named.search(n) and not raw.lstrip().startswith("/") and len(raw)<=240:
            # Raw testimony only, not the assistant's interpretation. A
            # complex statement may not fit the literal grammar.
            candidates.append(raw)
    result["values"]=sorted(set().union(*values.values())) if values else []
    if unresolved:
        result["status"]="ambiguous"
        result["values"]=[]
    elif len(result["values"])>1:
        result["status"]="conflict"
    elif len(result["values"])==1:
        result["status"]="saved"  # historical metric label, source is session
    elif candidates:
        result["status"]="unresolved"
        result["operator_candidates"]=candidates[-3:]
    if request["intent"]=="current":
        # Current factual truth is NOT established by any testimony. Keep
        # scopes explicit and ask to resolve competing or uncertain accounts.
        records=[]
        for row in saved:
            raw=str(row.get("text") or row.get("original_statement") or "")
            if named.search(normalize(raw)) and len(raw)<=240:
                fact=_attribute_statement(raw,request)
                if fact:
                    records.append({"scope":row.get("scope","persistent"),"value":fact[1]})
        result["persistent_testimony"]=records[:6]
        combined=set(result["values"])|{r["value"] for r in records}
        if len(combined)>1 and result["status"]!="ambiguous":
            result["status"]="conflict"
        elif combined and result["status"] not in ("ambiguous","conflict"):
            result["status"]="testimony_only"
        elif not combined and result["status"]=="missing":
            # Do not capture ordinary current-world questions with no local data.
            return None
        result["source"]="separate_operator_testimony_scopes"
    return result


def conflict_policy(evidence):
    """Single decision policy for supported attributed questions.

    Testimony is not independent verification. A session correction only
    supersedes the matching session assertion, not a persistent record.
    """
    if not evidence:
        return None
    status=evidence["status"]
    actions={"conflict":"clarify_conflict","ambiguous":"clarify_subject",
             "missing":"report_missing","unresolved":"interpret_or_clarify",
             "testimony_only":"qualify_testimony","saved":"report_testimony"}
    action=actions[status]
    groups=[]
    if evidence.get("values"):
        groups.append({"source":"current_session","values":list(evidence["values"])})
    for row in evidence.get("persistent_testimony",[]):
        source={"profile":"saved_profile","general":"saved_general"}.get(row["scope"],"saved_memory")
        group=next((g for g in groups if g["source"]==source),None)
        if group is None:
            group={"source":source,"values":[]}
            groups.append(group)
        if row["value"] not in group["values"]:
            group["values"].append(row["value"])
    return {"action":action,"intent":evidence.get("intent","said"),
            "language":evidence["language"],"entity":evidence["entity"],
            "attribute":evidence.get("attribute","color"),"sources":groups,
            **({"operator_candidates":evidence["operator_candidates"]} if evidence.get("operator_candidates") else {})}


def policy_realization_projection(policy):
    """Project the response obligation rather than repeat the original query.

    The unresolved referent is not the requested property. Missing testimony
    is scoped to the current conversation. Preserve named correction routing.
    """
    es=policy["language"]=="es"
    if policy["action"]=="clarify_subject" and policy["entity"] in _PRONOUN_SUBJECT:
        # Use an action instruction, not a technical label the decoder may
        # mistake for a quoted term the operator wants defined.
        return ("Pide al usuario que aclare de qué estaba hablando, sin suponer la categoría."
                if es else "Ask the user to specify what they meant, without assuming its category.")
    if policy["action"]=="report_missing":
        # State the whole source proposition rather than adjacent labels:
        # the missing thing is information, not the conversation itself.
        return ("El dato solicitado no está disponible en esta conversación."
                if es else "The requested detail is unavailable in this conversation.")
    return None


def policy_source_text(policy):
    labels={"en":{"current_session":"this chat","saved_profile":"saved profile",
                  "saved_general":"shared memory","saved_memory":"saved memory"},
            "es":{"current_session":"esta conversación","saved_profile":"perfil guardado",
                  "saved_general":"memoria compartida","saved_memory":"memoria guardada"}}
    return "; ".join(labels[policy["language"]][g["source"]]+": "+", ".join(g["values"])
                     for g in policy["sources"])


def direct_policy_reply(policy):
    es=policy["language"]=="es"
    action=policy["action"]
    if action=="clarify_conflict":
        if policy["intent"]=="said":
            return ("Tengo información contradictoria. ¿A qué valor te refieres?" if es else
                    "I have conflicting information. Which value do you mean?")
        return (("Tengo testimonios contradictorios (" if es else "I have conflicting testimony (")
                +policy_source_text(policy)+("). ¿Cuál es correcto ahora?" if es else "). Which is correct now?"))
    if action=="clarify_subject":
        return "¿A qué sujeto o descripción te refieres?" if es else "Which subject or description do you mean?"
    if action=="report_missing":
        return ("No tengo ese dato de esta conversación." if es else "I don't have that detail from this conversation.")
    if action=="qualify_testimony":
        return (("Según el testimonio (" if es else "According to testimony (")+policy_source_text(policy)
                +("), pero no puedo verificar el dato actual." if es else "), but I cannot verify the current fact."))
    if action=="report_testimony":
        return ("Me dijiste: " if es else "You told me: ")+policy["sources"][0]["values"][0]+"."
    return None


def validate_policy_output(policy, answer, done_reason=None):
    """Conservative diagnostics on original model text, never rewriting it.

    Mechanical checks cannot establish all semantic correctness. The caller
    records this result alongside raw output; independent review is required.
    """
    action=policy["action"]
    n=normalize(answer)
    if done_reason=="length":
        return False
    if len(answer)>640 or len(answer.split())>85:
        return False
    # The person who asked the question is not MIA. Reject copied first-person
    # testimony references while allowing first-person uncertainty statements.
    if re.search(r"\b(?:i (?:said|mentioned|described|told you)|(?:yo )?(?:mencione|describi|te dije))\b",n):
        return False
    if action in ("clarify_conflict","clarify_subject"):
        if not answer.strip().endswith("?") or answer.count("?")!=1:
            return False
        # A question-shaped suffix is not sufficient: require a brief,
        # standalone clarification, not invented testimony before the question.
        if action=="clarify_subject":
            if re.search(r"\b(?:the phrase|la frase|the word|la palabra|what does|que significa|json)\b",n):
                return False
            brief=bool(re.match(
                r"^(?:which|what|could you|can you|please clarify|[¿ ]*(?:a que|de que|cual|que|puedes|podrias))\b",n))
            if not brief or len(answer.split())>24:
                return False
            if policy["entity"] in _PRONOUN_SUBJECT:
                # A valid question targets the referent, not its property.
                if policy["language"]=="en":
                    target=r"\b(?:which|what) (?:previously mentioned |earlier mentioned |specific |particular |referenced |exact )?(?:object|subject|thing|item|description|referent|entity|one|person or (?:object|thing))\b"
                    speaker=r"\b(?:do you mean|did you mean|are you referring to|were you referring to|you mean|you meant)\b"
                else:
                    target=r"\b(?:que|cual) (?:objeto|sujeto|cosa|elemento|descripcion|referente|entidad|de los objetos|persona (?:u|o) objeto)\b"
                    speaker=r"\b(?:te refieres|te referias|quieres decir|querias decir)\b"
                # Do not assume a person from a neutral pronoun or ask
                # about the meaning of a technical term.
                meta=r"\b(?:the term|el termino|la expresion|technical label|etiqueta tecnica)\b"
                return bool(re.search(target,n) and re.search(speaker,n) and not re.search(meta,n))
            return True
        if not re.search(r"\b(?:which|what|could you|can you|clarify|cual|que|puedes|aclara)\b",n):
            return False
        if action=="clarify_conflict" and policy["intent"]=="current":
            # Require relevant alternatives, not a chosen final answer or
            # a long rationale followed by a token question.
            if re.search(r"\b(?:final answer|therefore|thus|most relevant|respuesta final|por lo tanto|por ello)\b",n):
                return False
            frame=r"^which is correct now:" if policy["language"]=="en" else r"^¿?cual es correcto ahora:"
            return bool(re.match(frame,n)) and normalize(policy_source_text(policy)) in n
        # Retrospective conflict also requires a choice between the actual
        # separate descriptions, not a question about evidence serialization.
        if re.search(r"\b(?:the phrase|la frase|what does|que significa|json|final answer|respuesta final)\b",n):
            return False
        choice=r"\b(?:which|what)\b" if policy["language"]=="en" else r"\bcual\b"
        return bool(re.search(choice,n)) and all(normalize(v) in n for g in policy["sources"] for v in g["values"])
    if action=="report_testimony":
        if re.search(r"\b(?:don.t (?:know|recall|remember|have)|do not (?:know|recall|remember|have)|cannot (?:say|confirm|recall)|no (?:record|information|recuerdo|tengo|se|puedo))\b",n):
            return False
        frame=r"^you told me:" if policy["language"]=="en" else r"^me dijiste:"
        return bool(re.match(frame,n)) and all(normalize(v) in n for g in policy["sources"] for v in g["values"])
    if action=="report_missing":
        frame=(r"^(?:i (?:don.t|do not|cannot|can.t|have no)|i.m (?:not sure|unable))\b" if policy["language"]=="en" else
               r"^(?:no (?:tengo|recuerdo|se|puedo)|lo siento,? no (?:tengo|recuerdo|se|puedo))\b")
        # A bounded negative answer must state the actual missing source,
        # rather than imply global ignorance. Keep the original speaker gate.
        if policy["language"]=="en":
            scope=r"\b(?:in|from|within|during) (?:this conversation|this chat|this session)\b"
            information=r"\b(?:details?|information|answer|facts?|records?|testimony|evidence|data)\b"
        else:
            scope=r"\b(?:en|de|durante|dentro de) (?:esta conversacion|este chat|esta sesion)\b"
            information=r"\b(?:datos?|informacion|respuesta|detalles?|hechos?|registros?|testimonios?|evidencia)\b"
        # Require the missing information before the source phrase. Merely
        # naming the conversation after a denial is not a scoped absence.
        source=re.search(scope,n)
        return (bool(re.match(frame,n)) and len(answer.split())<=24 and
                source is not None and bool(re.search(information,n[:source.start()])))
    if action=="qualify_testimony":
        return (all(normalize(v) in n for g in policy["sources"] for v in g["values"])
                and bool(re.search(r"\b(?:cannot verify|not verified|unverified|no puedo verificar|no verificado|sin verificar)\b",n)))
    return None


class CognitiveMind(Mind):
    def __init__(self, path, model=None, *, profile_id="owner", shared=None):
        super().__init__(path, model, profile_id=profile_id, shared=shared)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS cognition_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS knowledge(
                topic TEXT PRIMARY KEY, label TEXT NOT NULL, fact TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'operator testimony',
                updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS skills(
                name TEXT PRIMARY KEY, attempts INTEGER NOT NULL DEFAULT 0,
                successes INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS gaps(
                category TEXT PRIMARY KEY, count INTEGER NOT NULL DEFAULT 0);
        """)
        self.language = self._meta("language", "en")
        self.awaiting_memory = False
        self.awaiting_memory_scope = "profile"
        self.referent = None
        self.turn_number = 0
        self.turn_outcome = None

    def clear_context(self):
        super().clear_context()
        self.previous_operator_input = ""
        self._saved_focus = self._pending_edit = self._preference_topic = None
        self.awaiting_memory = False
        self.awaiting_memory_scope = "profile"
        self.referent = None

    def _save_explicit_memory(self, value):
        # Only an explicit operator message can enter this path, never model output.
        value = value.strip()
        if not 1 <= len(value) <= 1000:
            return self.say("Please give me 1–1,000 characters to remember.",
                            "Dame entre 1 y 1.000 caracteres para recordar.")
        if value.startswith("/"):
            return self.say("I can save ordinary text, not a command in this request.",
                            "Puedo guardar texto normal, no un comando en esta solicitud.")
        fact = preference(value)
        if fact and fact.subject != "third_party":
            current = self.memory_metadata.records(fact.relation)
            if any(row["subject"] == fact.subject and memory_key(row["value"]) != memory_key(fact.value)
                   for row in current):
                return self.say('That conflicts with a saved preference. To replace it, say "Correct this saved fact" and give the updated preference.',
                                'Eso contradice una preferencia guardada. Para reemplazarla, di "Corrige este dato guardado" y da la preferencia actualizada.')
        existing = self.db.execute("SELECT id FROM memories WHERE text=? ORDER BY id LIMIT 1", (value,)).fetchone()
        if existing:
            self._saved_focus = self.turn_number, existing[0], value
            return self.say(f"I already have that saved in my long-term memory (#{existing[0]}).",
                            f"Ya lo tengo guardado en mi memoria a largo plazo (#{existing[0]}).")
        result = super().respond("/remember " + value)
        # Mind._record commits the write before it returns a successful entry identifier.
        match = re.fullmatch(r"Saved entry (\d+)\.", result)
        if not match:
            return result
        self._saved_focus = self.turn_number, int(match[1]), value
        if fact and fact.subject.startswith("person:"):
            self.referent = fact.subject, self.turn_number
        return self.say(f"Saved to my long-term memory in the active profile (#{match[1]}).",
                        f"Guardado en mi memoria a largo plazo del perfil activo (#{match[1]}).")

    def _meta(self, key, default):
        row = self.db.execute("SELECT value FROM cognition_meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def say(self, en, es):
        return es if self.language == "es" else en

    def _language(self, language):
        # Avoid repeated SQLite commits for an unchanged conversational language.
        if self.language == language:
            return
        self.language = language
        self.db.execute("INSERT INTO cognition_meta VALUES(?,?) ON CONFLICT(key) "
                        "DO UPDATE SET value=excluded.value", ("language", language))
        self.db.commit()

    def _skill(self, name, passed):
        self.db.execute("INSERT INTO skills VALUES(?,?,?) ON CONFLICT(name) DO UPDATE "
                        "SET attempts=attempts+1, successes=successes+excluded.successes",
                        (name, 1, int(passed)))

    def _gap(self, category):
        self.db.execute("INSERT INTO gaps VALUES(?,1) ON CONFLICT(category) DO UPDATE SET count=count+1",
                        (category,))
        count = self.db.execute("SELECT count FROM gaps WHERE category=?", (category,)).fetchone()[0]
        # A recurring gap triggers one finite built-in exercise, not arbitrary research.
        if count % 3 == 0 and self._meta("autostudy", "on") == "on":
            self._practice()

    def state(self):
        return {**super().state(), "version": VERSION, "personality": PERSONALITY,
                "language": self.language, "knowledge_count": self._count("knowledge"),
                "skills": self._rows("SELECT * FROM skills ORDER BY name"),
                "learning_gaps": self._rows("SELECT * FROM gaps ORDER BY count DESC,category"),
                "learning_mode": "Explicit teaching and automatic aggregate skill tracking",
                "automatic_practice": self._meta("autostudy", "on") == "on"}

    def _saved_identity(self):
        # Read the actual active profile, including legacy rows. Identity does
        # not depend on keyword retrieval or the selected model/prompt mode.
        facts = {"personal_name": [], "birthday": [], "nickname": []}
        for row in self.db.execute("SELECT text FROM memories ORDER BY id DESC LIMIT 1000"):
            for fact in identity_clauses(row[0]):
                values = facts[fact.relation]
                if not any(memory_key(value) == memory_key(fact.value) for value in values):
                    values.append(fact.value)
        return facts

    def _profile_reference(self, reference):
        """Resolve against this profile alone. Short forms are hints, never writes."""
        facts = self._saved_identity()
        names, nicknames = facts["personal_name"], facts["nickname"]
        if len(names)>1 or len(nicknames)>1:
            return None
        saved = names or nicknames
        label = getattr(self, "operator_name", "")
        if not saved and normalize(label) in {"", "owner", "guest"}:
            return None
        name = saved[0] if saved else label
        key = normalize(reference)
        words = normalize(name).split()
        if not words:
            return None
        if key in {normalize(name), words[0], words[-1], words[0]+" "+words[-1]} or (
                nicknames and key == normalize(nicknames[0])):
            return name, bool(saved)
        if len(key)>=4 and words[0].startswith(key) and not nicknames:
            return name, False
        return None

    def _contextual_recall(self, q):
        if q in {"what is my nickname", "what's my nickname", "what do you call me", "cual es mi apodo"}:
            self._language("es" if q.startswith("cual") else "en")
            self.awaiting_memory = False
            self.context_stats = {"route":"profile_nickname","local_read":True}
            names = self._saved_identity()["nickname"]
            if len(names)==1:
                return self.say(f"You go by {names[0]}.", f"Te dicen {names[0]}.")
            return self.say("Which nickname should I use?", "¿Qué apodo prefieres?")
        alias = re.fullmatch(rf"(?:who is|do you know|am i|quien es|sabes quien es|soy) ({_NAME})", q)
        if alias and (match := self._profile_reference(alias[1])):
            name, confirmed = match
            self._language("es" if q.startswith(("quien", "sabes", "soy")) else "en")
            self.context_stats = {"route":"profile_reference","local_read":True}
            self.awaiting_memory = False
            if not confirmed:
                return self.say(f"{alias[1].title()} might refer to you, {name}. Did you mean yourself or someone else?",
                                f"{alias[1].title()} podría referirse a ti, {name}. ¿Hablas de ti o de otra persona?")
            return self.say(f"That matches your saved name, {name}.",
                            f"Coincide con tu nombre guardado, {name}.")
        # Repeated choices are weak evidence, never new saved preferences.
        if re.fullmatch(r"what do i (?:usually|normally|tend to) (?:choose|order|pick)|"
                        r"que suelo (?:elegir|pedir|escoger)", q):
            self._language("es" if q.startswith("que ") else "en")
            self.awaiting_memory = False
            choices = {}
            for turn in self.session_turns:
                option = re.fullmatch(r"(?:i (?:chose|picked|ordered|choose|order)|"
                    r"(?:yo )?(?:elegí|pedí|elijo|pido)) ([^?.!,;]{1,48})[.!]?", turn["user"], re.I)
                if option:
                    choices.setdefault(normalize(option[1]), []).append(option[1])
            if len(choices)==1 and len(examples:=next(iter(choices.values())))>=2:
                return self.say(f"You mentioned {examples[0]} several times here. Is that your usual choice?",
                                f"Mencionaste {examples[0]} varias veces aquí. ¿Es lo que sueles elegir?")
            return self.say("I can't tell from this chat. What do you usually choose?",
                            "No está claro en este chat. ¿Qué sueles elegir?")
        previous = getattr(self, "_preference_topic", None)
        if previous and previous[0]==self.turn_number-1 and q in {
                "and mine","what about mine","and his","and hers","and theirs",
                "y el mio","y la mia","y el suyo","y la suya"}:
            self._language("es" if q.startswith("y ") else "en")
            self.awaiting_memory = False
            subject = "operator" if q.endswith(("mine", "mio", "mia")) else "third_party"
            return self._recall_preference(Fact(subject,previous[1],""))

    def learning_context(self, message):
        rows = self._rows("SELECT label,fact,source FROM knowledge ORDER BY updated DESC,topic")
        matched = rank_records(message, rows, "label", "fact", limit=5)
        identity = {}
        for relation, values in self._saved_identity().items():
            if values:
                identity[relation] = {"status": "saved_operator_testimony", "value": values[0]} if len(values) == 1 else {"status": "conflicting_saved_values"}
        return {"personality": PERSONALITY, "language": self.language,
                "active_operator_profile": getattr(self, "operator_name", None),
                "saved_operator_identity": identity,
                "knowledge": matched, "skills": self._rows("SELECT * FROM skills ORDER BY name")}

    def _project_creators(self):
        origin = PROJECT_ORIGIN
        return self.say(
            f"{origin['project_owner']} and ChatGPT created Project MIA, with engineering by {origin['engineering']}.",
            f"{origin['project_owner']} y ChatGPT crearon el proyecto MIA, con desarrollo de {origin['engineering']}.")

    def _project_origin_reply(self):
        origin=PROJECT_ORIGIN
        day=datetime.fromisoformat(origin["date"]).date()
        now=datetime.now().astimezone().date()
        relation=self.say("in the past","en el pasado") if day<now else (
            self.say("today","hoy") if day==now else self.say("in the future according to my device clock","en el futuro según el reloj de mi dispositivo"))
        return self.say(
            f"{self._project_creators()} It began on {origin['date']} around 3:30 AM local time in the {origin['setting']}. "
            f"That date is {relation} (device date: {now.isoformat()}). My character is permanently 35. "
            f"{origin['repository']} is the application project, separate from the Qwen language model.",
            f"{self._project_creators()} Empezó el {origin['date']} hacia las 3:30 de la madrugada en el estacionamiento de Jeanes Hospital. "
            f"Esa fecha está {relation} (fecha del dispositivo: {now.isoformat()}). Mi personaje siempre tiene 35 años. "
            f"{origin['repository']} es el proyecto de la aplicación, distinto del modelo de lenguaje Qwen.")

    def _identity_recall(self, text):
        """Answer only fully recognized identity queries, including mixed-subject turns."""
        groups={
            "operator_birthday":("what is my birthday","what's my birthday","when is my birthday",
                "when was i born","what is my date of birth","what is my birth date",
                "do you remember my birthday","do you know my birthday","can you tell me my birthday",
                "can you recall my birthday","tell me my birthday","what birthday did i tell you",
                "do you remember when i was born","can you tell me when i was born",
                "cuando es mi cumpleanos","cual es mi cumpleanos","cuando naci","cual es mi fecha de nacimiento",
                "recuerdas mi cumpleanos","sabes mi cumpleanos","dime mi fecha de nacimiento",
                "recuerdas cuando naci","puedes decirme cuando naci"),
            "operator_name":("who am i","what is my name","what's my name","do you know my name",
                "do you remember my name","do you remember who i am","can you recall my name",
                "do you know who i am","can you tell me who i am","tell me who i am",
                "can you remember who i am","who am i to you","what name do you remember for me",
                "can you remember my name","can you tell me my name","tell me my name",
                "do you remember what my name is","do you know what my name is",
                "can you tell me what my name is","what did i tell you my name was",
                "did you forget my name","what name did i tell you","what name do you have saved for me",
                "what is my full name","what's my full name",
                "quien soy","como me llamo","cual es mi nombre",
                "te acuerdas de mi nombre","te acuerdas de como me llamo","recuerdas mi nombre","recuerdas como me llamo","sabes mi nombre",
                "sabes como me llamo","dime mi nombre","puedes decirme mi nombre",
                "puedes decirme como me llamo","cual es mi nombre completo"),
            "mia_name":("who are you","what is your name","what is your full name","what does mia stand for",
                "what's your name","quien eres","como te llamas","cual es tu nombre","que significa mia"),
            "mia_birthday":("what is your birthday","what's your birthday","when is your birthday",
                "when were you born","what is your date of birth","cuando es tu cumpleanos","cuando naciste","cual es tu fecha de nacimiento"),
            "project_origin":("where was project mia created","when was project mia created","where did project mia start",
                "where was mia created","donde se creo el proyecto mia","cuando se creo el proyecto mia",
                "donde se creo mia","donde nacio el proyecto mia","when were you created","when did you originate","where were you created","where were you born","what is your origin story","tell me your origin story","what is your project origin","is your creation date in the past","is december 2 2026 in the past","is december 2, 2026 in the past","cuando te crearon","donde te crearon","cual es tu historia de origen","cuando se creo mia"),
            "creator":("who created project mia","who created mia","quien creo el proyecto mia","quien creo mia","who created you","who made you","who is your creator","quien te creo","quien es tu creador"),
            "conversation_partner":("who am i talking to","who am i speaking to","who was i talking to",
                "con quien estoy hablando","con quien estaba hablando"),
            "speaker_roles":("who is i and who is you","who is you and who is i","what do i and you refer to",
                "quien soy yo y quien eres tu")
        }
        lookup={q:kind for kind,questions in groups.items() for q in questions}
        # ASR and touch keyboards may produce typographic apostrophes.
        # Keep this a whole-question allowlist, not a substring or fuzzy match:
        # quoted questions, negative requests and third-party identity stay out.
        normalized=recall_question(text)
        # Anchored natural variants are canonicalized to existing intent
        # slots, never mapped by fuzzy substring or name content.
        for kind, pattern in (
            # Equivalent to "what full name did I give you?" Require the
            # full clause. A nickname or third-party reference is ambiguous.
            ("operator_name",r"(?:do you remember|can you (?:recall|remember|tell me)|could you repeat) (?:my full name|the full name i (?:gave|told) you)"),
            ("operator_name",r"(?:recuerdas|sabes|me (?:puedes|podrias) (?:recordar|repetir)|(?:puedes|podrias) (?:recordarme|repetirme)) (?:mi nombre completo|el nombre completo que te (?:di|dije))"),
            ("operator_name",r"(?:can|could|would) you (?:repeat(?: back)?(?: to me)?|remind me of|tell me again) (?:what my (?:full )?name is|my (?:full )?name)"),
            ("operator_name",r"(?:what (?:name|full name) (?:did i give you|do you have for me)|(?:puedes|podrias) (?:recordarme|repetirme|decirme de nuevo) (?:mi nombre|como me llamo))"),
            ("operator_birthday",r"(?:can|could|would) you (?:repeat(?: back)?(?: to me)?|remind me of|tell me again) (?:my birthday|my date of birth|when i was born)"),
            ("operator_birthday",r"(?:puedes|podrias) (?:recordarme|repetirme|decirme de nuevo) (?:mi cumpleanos|mi fecha de nacimiento|cuando naci)"),
        ):
            if re.fullmatch(pattern,normalized):
                lookup[normalized]=kind
                break
        # The two products have different authors. Resolve only complete
        # factual requests. Keep open-ended discussions on the neural path.
        app_en = r"(?:project mia|mia|your (?:project|app|application))"
        model_en = r"(?:(?:your|the) (?:underlying )?(?:language )?model(?: behind (?:it|mia|you))?|qwen(?:3)?)"
        app_es = r"(?:(?:el )?proyecto mia|mia|tu (?:proyecto|aplicacion))"
        model_es = r"(?:(?:tu|el) modelo(?: de lenguaje)?|qwen(?:3)?)"
        if re.fullmatch(
                rf"how (?:is {app_en} different from|does {app_en} differ from) {model_en}|"
                rf"what(?:'s| is) the difference between (?:{app_en} and {model_en}|{model_en} and {app_en})|"
                rf"en que se (?:diferencia|distingue) {app_es} de {model_es}|"
                rf"(?:que diferencia hay|cual es la diferencia) entre (?:{app_es} y {model_es}|{model_es} y {app_es})",
                normalized):
            lookup[normalized] = "project_model"
        if re.fullmatch(rf"who (?:created|made|developed|trained|built) {model_en}|"
                        rf"quien (?:creo|desarrollo|entreno) {model_es}", normalized):
            lookup[normalized] = "model_credit"
        if normalized in lookup:
            parts=[normalized]
        else:
            # Split only at question boundaries or conjunctions before a new
            # interrogative; reject an entire turn if any clause is unsupported.
            parts=[p.strip("¿?¡!., ") for p in re.split(
                r"[?]+\s*|(?:,\s*)?\s+(?:and|y)\s+(?=(?:who|what|when|quien|que|cual|cuando|como|con quien)\b)",normalized) if p.strip("¿?¡!., ")]
            if not 2<=len(parts)<=6 or any(p not in lookup for p in parts):
                return None
        kinds=[lookup[p] for p in parts]
        # Preserve the detailed character route for standalone questions.
        if len(parts)==1 and kinds[0]=="mia_name" and normalized == normalize(text).strip("¿?¡!., "):
            return None
        self.awaiting_memory=False
        self._language(recognized_recall_language(text))
        # Read only this profile's explicitly saved operator statements. Parse
        # legacy rows on read; no migration, no hardcoded owner name or birthday.
        started=perf_counter()
        facts=self._saved_identity() if any(k in ("operator_name","operator_birthday") for k in kinds) else {}
        self.context_stats={"retrieval_ms":round((perf_counter()-started)*1000,3),
                            "route":"direct_identity","local_read":bool(facts)}
        def values(subject,relation):
            return facts.get(relation,[]) if subject=="operator" else []
        replies=[]
        for kind in kinds:
            if kind=="operator_name":
                names=values("operator","personal_name") or values("operator","nickname")
                # An introduction is evidence in this chat only, never a profile write.
                temporary = next((f.value for turn in reversed(self.session_turns)
                                  for f in identity_clauses(turn["user"])
                                  if f.relation == "personal_name"), None)
                if not names and temporary:
                    replies.append(self.say("In this chat you told me your name is ",
                                            "En esta conversación me dijiste que te llamas ")+temporary+".")
                elif len(names)==1:
                    replies.append(self.say("You told me your name is ","Me dijiste que tu nombre es ")+names[0]+".")
                elif len(names)>1:
                    replies.append(self.say("I have conflicting saved names for you; please confirm the correct one.",
                                            "Tengo nombres guardados contradictorios; confirma el correcto."))
                else:
                    profile=getattr(self,"operator_name",None)
                    replies.append(self.say(f"I don't have your name saved. You're using the {profile} profile.",
                                            f"No tengo tu nombre guardado. Estás usando el perfil de {profile}.") if profile else
                                   self.say("I don't have your name saved in this profile.","No tengo tu nombre guardado en este perfil."))
            elif kind=="operator_birthday":
                dates=values("operator","birthday")
                if len(dates)>1:
                    replies.append(self.say("There are conflicting saved dates for your birthday; please confirm the correct one.",
                                            "Hay fechas guardadas contradictorias para tu cumpleaños; confirma la correcta."))
                else:
                    replies.append(self.say("Your saved birthday is ","Tu cumpleaños guardado es ")+dates[0]+"." if dates else
                                   self.say("I don't have your birthday saved in this profile.","No tengo tu cumpleaños guardado en este perfil."))
            elif kind in ("mia_birthday","project_origin"):
                if len(parts)==1 and normalized.startswith(("where ","donde ")):
                    replies.append(self.say(
                        f"Project MIA began in the {PROJECT_ORIGIN['setting']} on December 2, 2026, around 3:30 AM.",
                        "El proyecto MIA empezó en el estacionamiento de Jeanes Hospital el 2 de diciembre de 2026, hacia las 3:30 de la madrugada."))
                else:
                    replies.append(self._project_origin_reply())
            elif kind=="mia_name":
                replies.append(self.say("I'm ","Soy ")+CHARACTER_IDENTITY["name"]+" — "+CHARACTER_IDENTITY["full_name"]+".")
            elif kind in ("model_credit", "project_model"):
                if kind == "project_model":
                    replies.append(self.say("MIA is the offline companion app with its own voice, profiles and memory.",
                                            "MIA es la aplicación local con su propia voz, perfiles y memoria."))
                    replies.append(self._project_creators())
                replies.append(self.say(
                    "Alibaba's Qwen team developed Qwen, the separate language model that generates text.",
                    "El equipo Qwen de Alibaba desarrolló Qwen, el modelo de lenguaje que genera el texto."))
            elif kind=="creator":
                replies.append(self._origin_recall("quien te creo" if self.language=="es" else "who created you"))
            elif kind=="conversation_partner":
                replies.append(self.say("You're speaking with MIA in this conversation.","Estás hablando con MIA en esta conversación."))
            else:
                replies.append(self.say("In your messages, I means you, the operator; you refers to me, MIA. In my replies, I means MIA and you refers to you.",
                                        "En tus mensajes, yo se refiere a ti, y tú a MIA. En mis respuestas, yo soy MIA y tú eres el usuario."))
        if all(kind in ("mia_name", "mia_birthday", "project_origin", "creator",
                         "project_model", "model_credit") for kind in kinds):
            self.context_stats["canonical_read"] = True
        return self._record("speaker_identity","ok","Resolved each question using explicit subject and local evidence."," ".join(replies))

    def _memory_overview(self, text):
        """Keep the volatile speaker log separate from private, explicitly saved records."""
        q = recall_question(text)
        overview = re.fullmatch(
            r"what (?:do you (?:remember|know)|have you (?:saved|stored)) about me|"
            r"what memories do you have (?:of|about) me|do you remember me|"
            r"que (?:sabes|recuerdas|tienes guardado) (?:de|sobre|acerca de) mi|"
            r"que recuerdos tienes de mi|te acuerdas de mi", q)
        recent = re.fullmatch(
            r"what (?:did we (?:discuss|talk about)(?: previously| earlier| before)?|"
            r"were we (?:just )?(?:discussing|talking about)|did i (?:just )?(?:say|tell you))|"
            r"do you remember what i (?:just )?told you|de que (?:hablamos|estabamos hablando)(?: antes)?|"
            r"que (?:te dije|te acabo de decir)|(?:te acuerdas de|recuerdas) lo que te dije", q)
        capability = re.fullmatch(
            r"(?:(?:can you|are you able to) (?:remember|memorize|store|save) (?:things|facts|information|memories)"
            r"(?: about me| for next time)?|do you have (?:a |persistent |long-term )?memor(?:y|ies)|"
            r"tienes (?:memoria|recuerdos)|puedes (?:recordar|memorizar|guardar) (?:cosas|datos|informacion)"
            r"(?: sobre mi)?)", q)
        placement = placement_report(q, self.session_turns)
        if not (overview or recent or capability or placement):
            return None
        self.awaiting_memory = False
        self._language("en" if q.startswith(("what ", "do ", "can ", "are ")) else "es")
        # A private listing must never become assistant testimony on a later request.
        self.context_stats = {"route":"memory_overview","local_read":True}
        if placement:
            language, source = placement
            self._language(language)
            return self._record("working_memory", "ok", "Quoted the user's placement report.",
                                self.say("You told me ", "Me dijiste ")+f"“{source}”")
        if capability:
            reply = self.say("I can use our recent conversation and facts you ask me to save in this profile.",
                             "Puedo usar la conversación reciente y los datos que me pidas guardar en este perfil.")
            return self._record("memory_recall","ok","Local memory capabilities.",reply)
        if recent and self.session_turns:
            # Quote the source. A past answer or an inference isn't a user statement.
            count = 1 if re.search(r"did i|told you|te dije|te acabo", q) else 2
            snippets = " / ".join("“"+turn["user"][:210]+("…" if len(turn["user"])>210 else "")+"”"
                                   for turn in self.session_turns[-count:])
            return self._record("working_memory","ok","Recent user messages.",
                                self.say("In this chat you said ", "En esta conversación dijiste ")+snippets)
        rows = [row[0] for row in self.db.execute("SELECT text FROM memories ORDER BY id DESC LIMIT 3")]
        prefix = self.say("I don't have an earlier chat transcript here. ",
                          "Aquí no tengo la transcripción de una charla anterior. ") if recent else ""
        if rows:
            identity = self._saved_identity()
            names = identity["personal_name"] or identity["nickname"]
            if len(names) == 1 and not any(
                    f.relation=="personal_name" for row in rows for f in identity_clauses(row)):
                rows[-1] = self.say("Name","Nombre")+" — "+names[0]
            items = " / ".join("“"+r[:160]+("…" if len(r)>160 else "")+"”" for r in rows)
            reply = self.say("Saved in this profile — ", "Guardado en este perfil — ")+items
        else:
            reply = self.say("I have no saved memories in this profile yet.",
                             "Aún no hay recuerdos guardados en este perfil.")
        return self._record("memory_recall","ok" if rows else "not_found","Active profile only.",prefix+reply)

    def _direct_conversation_recall(self, text):
        role=relationship_query(text)
        request=attribution_request(text)
        entity=request["entity"] if request else None
        n=recall_question(text)
        # Whole-turn identity/capability request, no claim of live sensors.
        persona = bool(re.fullmatch(
            r"(?:describe|tell me about) your (?:fictional )?character and "
            r"(?:what you can (?:actually )?observe|your (?:actual )?capabilities)"
            r"(?:,? in two sentences)?|"
            r"describe tu personaje(?: ficticio)? y (?:lo que (?:realmente )?puedes observar|tus capacidades)"
            r"(?:,? en dos frases)?",n))
        if role is None and entity is None and not persona:
            return None
        self.awaiting_memory=False
        # Whole-question grammar already establishes the language. Do not
        # lose Spanish after the desktop strips inverted punctuation.
        self._language(request["language"] if request else recognized_recall_language(text))
        started=perf_counter()
        if persona:
            has_host=self.awareness.host is not None
            has_avatar=self.awareness.visual_interface.get("avatar_available")
            first=self.say(
                f"I'm MIA, a fictional illustrated, athletic Latina of Venezuelan descent, passionate about fitness and strength training and permanently {CHARACTER_IDENTITY['age']} years old.",
                f"Soy MIA, una latina ficticia e ilustrada, atlética, de ascendencia venezolana, apasionada por el ejercicio y el entrenamiento de fuerza y de {CHARACTER_IDENTITY['age']} años permanentes.")
            # Conditional capabilities describe configured runtime only.
            observations=self.say("I can use your messages, saved testimony and the local clock",
                                   "Puedo usar tus mensajes, recuerdos guardados y el reloj local")
            if has_host:
                observations+=self.say(", available device information",", los datos disponibles del dispositivo")
            if has_avatar:
                observations+=self.say(" and avatar metadata"," y los datos de mi avatar")
            observations+=self.say("; I don't have live vision or independent web access.",
                                    "; no tengo visión en vivo ni acceso independiente a internet.")
            self.context_stats={"retrieval_ms":round((perf_counter()-started)*1000,3),"route":"direct_character"}
            return self._record("character_identity","verified_rule","Read canonical identity and configured capabilities.",first+" "+observations)
        values=[]
        uncertain_role=False
        neutral_pets=[]
        if role is not None:
            # Generic English queries can match explicitly gendered records.
            # A gendered question never substitutes a different gender or
            # assumes a generic English record establishes that gender.
            base=role.removesuffix("_m").removesuffix("_f")
            for row in self.db.execute("SELECT text FROM memories ORDER BY id DESC LIMIT 1000"):
                fact=relationship_statement(row[0])
                if not fact:
                    continue
                same_base=fact[0].removesuffix("_m").removesuffix("_f")==base
                if fact[0]==role or (role==base and same_base):
                    if not any(memory_key(v)==memory_key(fact[1]) for v in values):
                        values.append(fact[1])
                elif role in ("cat_m","dog_m") and fact[0]==base:
                    # Gato/perro can name the species. Gata/perra specify
                    # sex, so an unsexed record still requires clarification.
                    if fact[1] not in neutral_pets:
                        neutral_pets.append(fact[1])
                elif same_base:
                    uncertain_role=True
            # Use a unique neutral record without inventing the animal's sex.
            if not values and not uncertain_role and neutral_pets:
                values=neutral_pets
            route="direct_relationship"
        else:
            saved=[]
            if request["intent"]=="current":
                saved=[dict(row,scope="profile") for row in self.retrieve(text)]
                if self.shared is not None:
                    saved += [dict(row,scope="general") for row in self.shared.search(text)]
            evidence=attributed_evidence(text,self.session_turns,saved)
            policy=conflict_policy(evidence)
            # Preserve the established neural fallback for missing named
            # testimony and unresolved corrections to a named subject. The
            # neural path still receives the same policy, not broad context.
            if policy and (policy["action"]=="report_missing" or
                           (policy["action"]=="clarify_subject" and entity not in _PRONOUN_SUBJECT)):
                return None
            reply=direct_policy_reply(policy) if policy else None
            if reply is None:
                return None
            self.context_stats={"retrieval_ms":round((perf_counter()-started)*1000,3),
                                "route":"direct_session_attribute","conflict_policy":policy["action"]}
            self.awareness.observe_answer("working_memory","operator_testimony")
            return self._record("working_memory",evidence["status"],
                                "Applied bounded source attribution policy without inference.",reply)
        self.context_stats={"retrieval_ms":round((perf_counter()-started)*1000,3),"route":route,"local_read":bool(role)}
        if len(values)>1:
            self.awareness.observe_answer("memory","conflict")
            return self._record("memory_recall","conflict","Multiple distinct explicit values; clarify.",
                self.say("I have conflicting information. Which value do you mean?",
                         "Tengo información contradictoria. ¿A qué valor te refieres?"))
        if not values:
            if role is not None and uncertain_role:
                self.awareness.observe_answer("memory","unknown")
                return self._record("memory_recall","ambiguous","Saved relationship does not establish requested subject.",
                    self.say("I have a related memory, but I'm not sure which person or animal you mean. Could you clarify?",
                             "Tengo un recuerdo relacionado, pero no sé a quién te refieres. ¿Me lo aclaras?"))
            # Do not fabricate or prematurely deny a fact that might be in
            # a more complex record. Let normal contextual handling try.
            return None
        self.awareness.observe_answer("memory" if role else "working_memory","operator_testimony",{"memory_count":1} if role else {"session_turns":1})
        reply=self.say("You told me: ","Me dijiste: ")+values[0]+"."
        if values is neutral_pets:
            reply = "Guardé el nombre "+values[0]+" para tu mascota, sin indicación de sexo."
        return self._record("memory_recall" if role else "working_memory","ok",
                            "Read explicit operator evidence without inference.",reply)

    def _origin_recall(self, query):
        """Answer explicit questions about my origin from current profile records."""
        english = re.match(r"^(who (created|made|developed|programmed) you|who (programs|develops) you|who (is|are) your (creator|creators|developer|developers|programmer|programmers)|what is your origin|where did you come from|tell me about (?:your origins|who created you))(?:[?!. ,]|$)", query)
        spanish = re.match(r"^(quien te (creo|programo|desarrollo)|quienes son tus creadores|quien es tu creador|cual es tu origen|que sabes de tus creadores|quien colaboro en tu creacion)(?:[?!. ,]|$)", query)
        if not (english or spanish):
            return None
        self._language("es" if spanish else "en")
        matched = self.memory_metadata.records("created_by")
        if self.shared is not None:
            matched += self.shared.records("created_by")
        if not matched:
            if query in ("who created you", "who made you", "quien te creo"):
                return self._record("project_origin", "ok", "Read project credits.",
                    self._project_creators() + self.say(
                        " Qwen is the separate language model I use.",
                        " Qwen es el modelo de lenguaje que uso, un proyecto distinto."))
            return self._record("project_origin","ok","Read maintainer-authored project history.",self._project_origin_reply())
        evidence = []
        for row in matched[:5]:
            if row["actor"] == "speaker" and row["scope"] == "profile":
                name = getattr(self, "operator_name", None)
                who = name or self.say("The person who provided this memory", "La persona que guardó este recuerdo")
                evidence.append(self.say(f"{who} identified themself as my creator.",
                                         f"{who} se identificó como mi creador.") + " “" + row["original_statement"] + "”")
            elif row["actor"] == "owner_and_chatgpt":
                evidence.append(self.say("The project owner and ChatGPT collaborated in my creation.",
                                         "El propietario del proyecto y ChatGPT colaboraron en mi creación."))
            elif row["actor"] == "named":
                evidence.append(self.say("My saved creator information identifies ","La información guardada sobre mi creador identifica ")+row["value"]+".")
            else:
                evidence.append("“" + row["original_statement"] + "”")
        reply = self._project_creators() + self.say(" Additional profile testimony: ",
                         " Información adicional del perfil: ") + " / ".join(dict.fromkeys(evidence))
        self.awareness.observe_answer("memory", "operator_testimony", {"memory_count":len(matched[:5])})
        self.context_stats["local_read"]=True
        return self._record("memory_recall", "ok", "Read explicit self-origin records from active profile.", reply)

    def _recall_preference(self, fact):
        self._preference_topic = self.turn_number, fact.relation
        subject = fact.subject
        if subject == "third_party":
            if self.referent is None or self.turn_number - self.referent[1] > 3:
                self.awareness.observe_answer("memory", "unknown")
                return self.say("Whose preference do you mean? Please give me their name.",
                                "¿De quién hablas? Dime su nombre.")
            subject = self.referent[0]
        elif subject.startswith("person:"):
            self.referent = subject, self.turn_number
        started=perf_counter()
        records = self.memory_metadata.records(fact.relation)
        if self.shared is not None and subject!="operator":
            records += self.shared.records(fact.relation)
        # Prefer an explicitly named third party to an inferred alias. A
        # profile label or abbreviated first name alone cannot establish identity.
        if subject.startswith("person:") and not any(row["subject"] == subject for row in records):
            match = self._profile_reference(subject[7:])
            if match and not match[1]:
                return self.say(f"Do you mean {match[0]} or someone else?",
                                f"¿Te refieres a {match[0]} o a otra persona?")
            if match:
                subject = "operator"
                records = [row for row in records if row["scope"] == "profile"]
        records = [row for row in records if row["subject"] == subject]
        self.context_stats={"retrieval_ms":round((perf_counter()-started)*1000,3),"route":"direct_preference"}
        if not records:
            for turn in reversed(self.session_turns):
                earlier = preference(turn["user"])
                if earlier and earlier.subject == subject and earlier.relation == fact.relation:
                    self.awareness.observe_answer("working_memory", "operator_testimony")
                    return self.say("Earlier in this chat you said: ", "Antes en esta conversación dijiste: ") + earlier.value
            self.awareness.observe_answer("memory", "unknown")
            return self._record("memory_recall", "not_found", "No saved preference for this subject.",
                                self.say("I don't know that preference for this person.", "No conozco esa preferencia de esa persona."))
        values = {memory_key(row["value"]) for row in records}
        if len(values) > 1:
            self.awareness.observe_answer("memory", "conflict", {"memory_count":len(records)})
            return self._record("memory_recall", "conflict", "Stored testimony conflicts for this subject.",
                                self.say("I have conflicting saved preferences for this person. Which should I use?",
                                         "Tengo preferencias guardadas que se contradicen. ¿Cuál debería usar?"))
        self.awareness.observe_answer("memory", "operator_testimony", {"memory_count":len(records)})
        from mia_context import scoped_grounding, localize_preference
        evidence = scoped_grounding((subject,fact.relation),records,self.language)
        if evidence["status"]=="ambiguous":
            self.awareness.observe_answer("memory","unknown")
            return self._record("memory_recall","ambiguous","Saved statement does not establish an affirmative preference.",
                                self.say("I have a saved statement, but it doesn't establish a clear favorite. Which value should I use?",
                                         "Tengo una declaración guardada, pero no establece una preferencia clara. ¿Cuál debería usar?"))
        if len(records)==1 and records[0].get("scope")=="profile":
            self._saved_focus = self.turn_number, records[0]["memory_id"], records[0]["original_statement"]
        value = localize_preference(fact.relation,records[0]["value"],self.language)
        return self._record("memory_recall", "ok", "Exact structured preference for the requested subject.",
                            self.say("The saved preference is: ", "La preferencia guardada es: ") + value + ".")

    def _edit_shared(self, text, remove):
        if self.shared is None or self.profile_id != "owner":
            return self.say("Only the Owner profile can edit shared memory.",
                            "Solo el perfil propietario puede editar la memoria compartida.")
        if not 1 <= len(text) <= 1000 or text.startswith("/"):
            return self.say("Give me 1–1,000 characters of ordinary text.",
                            "Dame entre 1 y 1.000 caracteres de texto normal.")
        fact = interpret_fact(text)
        personal = re.search(r"\b(?:i|my|yo|mi|mis|me|soy|we|our|nosotros|nuestro|llamame)\b", memory_key(text))
        if not remove and (personal or fact.actor == "speaker" or fact.subject in {"operator","third_party"} or fact.subject.startswith("person:")):
            return self.say("Keep personal or ambiguous statements in a private profile. For a shared creator fact, name the collaborators explicitly.",
                            "Guarda los datos personales o ambiguos en un perfil privado. Para compartir un dato sobre mis creadores, nómbralos explícitamente.")
        changed = self.shared.edit(text, self.profile_id, remove=remove)
        if not changed:
            return self.say("I couldn't find that exact shared memory.", "No encontré ese recuerdo compartido exacto.")
        self.clear_context()
        return self._record("shared_memory_edit", "ok", "Explicit Owner instruction for shared scope.",
                            self.say("I deleted that shared memory.", "Eliminé ese recuerdo compartido.") if remove else
                            self.say("I saved that for all profiles in general memory.", "Lo guardé para todos los perfiles en la memoria general."))

    def _teach(self, value, correct=False):
        topic, sep, fact = value.partition("=")
        topic, fact = topic.strip(), fact.strip()
        key = normalize(topic)
        if not sep or not key or not fact or len(topic) > 100 or len(fact) > 1000:
            return self.say("Use /learn topic = fact (1–100 / 1–1000 characters).",
                            "Usa /learn tema = dato (1–100 / 1–1000 caracteres).")
        prior = self.db.execute("SELECT fact FROM knowledge WHERE topic=?", (key,)).fetchone()
        if prior and prior[0] != fact and not correct:
            return self._record("learn", "conflict", "Existing fact differs; require explicit correction.",
                self.say("That conflicts with my stored information. Use /correct topic = fact to replace it.",
                         "Contradice mi información guardada. Usa /correct tema = dato para corregirla."))
        if not prior and self._count("knowledge") >= 1000:
            return self.say("Knowledge limit reached.", "Límite de conocimiento alcanzado.")
        self.db.execute("INSERT INTO knowledge(topic,label,fact) VALUES(?,?,?) "
                        "ON CONFLICT(topic) DO UPDATE SET label=excluded.label,fact=excluded.fact,"
                        "updated=CURRENT_TIMESTAMP", (key, topic, fact))
        self.clear_context()  # prevent obsolete knowledge from lingering after edits
        return self._record("learn", "ok", "Explicitly taught; source is unverified operator testimony.",
            self.say("I've saved that lesson as information you provided: ", 
                     "He guardado esa lección como información que me enseñaste: ") + topic)

    def _ask(self, topic):
        row = self.db.execute("SELECT fact FROM knowledge WHERE topic=?", (normalize(topic),)).fetchone()
        if row:
            return self._record("knowledge_recall", "ok", "Retrieved explicitly taught information.",
                self.say("You taught me: ", "Me enseñaste: ") + row[0] +
                self.say(" (not independently verified)", " (sin verificar de forma independiente)"))
        self._gap("missing_knowledge")
        return self._record("knowledge_recall", "unknown", "No matching lesson; record only gap category.",
            self.say("I don't know that yet. Would you teach me using /learn topic = fact?",
                     "Todavía no lo sé. ¿Me enseñas con /learn tema = dato?"))

    def _memory_followup(self, text, q):
        """Only a single explicitly identified record may be changed by reference."""
        pending, self._pending_edit = getattr(self, "_pending_edit", None), None
        if pending and pending[0] == self.turn_number:
            _, entry, old, replacement = pending
            if q in {"yes", "si", "confirm", "confirmo"}:
                live = self.db.execute("SELECT text FROM memories WHERE id=?", (entry,)).fetchone()
                if live and live[0] == old:
                    return self._edit_memory(old, replacement)
                return self.say("That entry changed. Please check it again.",
                                "Ese recuerdo cambió. Revísalo de nuevo.")
            if q in {"no", "cancel", "cancela"}:
                return self.say("Nothing changed.", "No cambié nada.")
        # A natural correction identifies a possible edit, not permission to
        # overwrite old testimony. Require an exact single slot and confirmation.
        revised = re.fullmatch(
            r"(actually|correction|en realidad|correcci[oó]n)[:, ]+([^?¿;\n]+)", text, re.I)
        if revised:
            statement = revised[2].strip()
            fact = interpret_fact(statement)
            if (fact.subject == "operator" and len(statement)<=1000
                    and (fact.relation.startswith("favorite_") or len(identity_clauses(statement))==1)):
                rows = self.memory_metadata.records(fact.relation)
                rows = [r for r in rows if r["subject"]=="operator" and r["scope"]=="profile"]
                if (len(rows)==1 and memory_key(rows[0]["value"])!=memory_key(fact.value)
                        and len(identity_clauses(rows[0]["original_statement"]))<=1):
                    self._language("es" if normalize(revised[1]) in {"en realidad","correccion"} else "en")
                    self.awaiting_memory = False
                    return self._confirm_edit(rows[0]["memory_id"],rows[0]["original_statement"],statement)
        remove = q in {"forget what i previously told you", "forget what i just told you",
                       "forget that", "olvida lo que te dije antes", "olvida eso"}
        update = re.fullmatch(
            r"(?:(?:actually[, ]+)?update what you remember about that|"
            r"(?:en realidad[, ]+)?actualiza lo que recuerdas de eso)(?:[:,]\s*(.+))?[.!]?", text, re.I)
        if not (remove or update):
            return None
        self.awaiting_memory = False
        self._language("es" if q.startswith(("olvida", "en realidad", "actualiza")) else "en")
        focus = getattr(self, "_saved_focus", None)
        if not focus or focus[0] != self.turn_number - 1:
            return self.say('Which saved statement? Say “Forget that …” with the exact text.' if remove else
                            'Which one? Say “Replace the memory "old text" with "new text"”.',
                            '¿Cuál? Di “Olvida que …” con el texto exacto.' if remove else
                            '¿Cuál? Di “Reemplaza el recuerdo "texto anterior" por "texto nuevo"”.')
        _, entry, old = focus
        replacement = update[1].strip() if update and update[1] else None
        if update and (not replacement or replacement.startswith("/") or len(replacement)>1000):
            self._saved_focus = self.turn_number, entry, old
            return self.say(f'For “{old}”, say “Update what you remember about that: …” with the new statement.',
                            f'Para “{old}”, di “Actualiza lo que recuerdas de eso: …” con el nuevo dato.')
        return self._confirm_edit(entry, old, replacement)

    def _confirm_edit(self, entry, old, replacement):
        self._pending_edit = self.turn_number + 1, entry, old, replacement
        if replacement is None:
            return self.say(f'Delete “{old}” from this profile? Yes or no.',
                            f'¿Borro “{old}” de este perfil? Sí o no.')
        return self.say(f'Replace “{old}” with “{replacement}”? Yes or no.',
                        f'¿Reemplazo “{old}” por “{replacement}”? Sí o no.')

    def _edit_memory(self, original, replacement=None):
        # Only a unique saved statement may be edited. Retrieval ranking is
        # deliberately excluded from write operations.
        def key(value):
            return normalize(value).strip(" .!?¿¡“”\"")

        matches = [row for row in self._rows("SELECT id,text FROM memories")
                   if key(row["text"]) == key(original)]
        if len(matches) != 1:
            return self.say("I need the exact wording of one saved memory.",
                            "Necesito el texto exacto de un solo recuerdo guardado.")
        entry = matches[0]["id"]
        if replacement is not None and not 1 <= len(replacement) <= 1000:
            return self.say("Give me 1–1,000 characters for the replacement.",
                            "Dame entre 1 y 1.000 caracteres para el reemplazo.")
        command = f"/forget {entry}" if replacement is None else f"/revise {entry} {replacement}"
        if super().respond(command) != "Updated.":
            return self.say("That memory could not be updated.", "No pude actualizar ese recuerdo.")
        if replacement is None:
            return self.say("I deleted that saved memory.", "Eliminé ese recuerdo guardado.")
        self._saved_focus = self.turn_number, entry, replacement
        return self.say("I corrected that saved memory.", "Corregí ese recuerdo guardado.")

    def _correct_saved_fact(self, statement):
        statement = statement.strip()
        fact = interpret_fact(statement)
        preference_slot = fact.relation.startswith("favorite_") and fact.subject != "third_party"
        operator_identity = fact.subject == "operator" and fact.relation in {"personal_name", "birthday"}
        if (not (preference_slot or operator_identity) or not 1 <= len(statement) <= 1000
                or not fact.value or re.search(r"[?¿;\r\n]", statement)
                or re.match(r"^(?:not|never|no|nunca)\b", fact.value, re.I)):
            self.awareness.observe_answer("memory_edit", "needs_clarification")
            return self._record("memory_correction", "invalid_scope", "Correction needs one supported, explicit fact.",
                                self.say("Give me one complete saved preference, your saved name, or your saved birthday.",
                                         "Indica una preferencia guardada completa, tu nombre o tu cumpleaños guardado."))
        if operator_identity:
            # Legacy compound rows are readable without migration. Replacing
            # one slot must not silently erase a second stored identity fact.
            for row in self.db.execute("SELECT text FROM memories"):
                clauses=identity_clauses(row[0])
                if len(clauses)>1 and any(f.relation==fact.relation for f in clauses):
                    return self._record("memory_correction","invalid_scope",
                        "Compound identity requires exact whole-record correction.",
                        self.say("That fact is in a combined memory. Please replace the exact saved statement, keeping the other fact.",
                                 "Ese dato está en un recuerdo combinado. Reemplaza la declaración guardada exacta, conservando el otro dato."))
        count = self.memory_metadata.correct_private_fact(fact, statement)
        if count == 0:
            self.awareness.observe_answer("memory_edit", "unknown")
            return self._record("memory_correction", "not_found", "No matching fact exists in this profile.",
                                self.say("I couldn't find that saved fact in this profile.",
                                         "No encontré ese dato guardado en este perfil."))
        self.clear_context()
        self.awareness.observe_answer("memory_edit", "operator_testimony", {"memory_count":1})
        return self._record("memory_correction", "ok", "Operator corrected an identified private fact.",
                            self.say("Corrected this profile's saved fact: ",
                                     "Corregí el dato guardado en este perfil: ") + statement)

    def _math(self, expression, *, only_number=False):
        try:
            result = calculate(expression)
        except (ValueError, SyntaxError, ArithmeticError):
            self._skill("arithmetic", False)
            return self._record("arithmetic", "unsupported", "Invalid or unsupported arithmetic.",
                self.say("I couldn't safely calculate that expression.", "No pude calcular esa expresión de forma segura."))
        self._skill("arithmetic", True)
        number = format(result, ".12g")
        return self._record("arithmetic", "verified_rule", "Evaluated bounded arithmetic expression.",
            number if only_number else self.say("The result is ", "El resultado es ") + number + ".")

    def _practice(self):
        # Each study cycle runs one bounded task from a small built-in curriculum.
        # Choose the least-practiced skill; no external execution or model training.
        rows = {r["name"]: r["attempts"] for r in self._rows("SELECT * FROM skills")}
        tasks = [
            ("practice_arithmetic", lambda: calculate("7*(4+2)") == 42),
            ("practice_logic", lambda: all(not (a and b) or a for a in (False, True) for b in (False, True))),
            ("practice_language", lambda: normalize("¿Qué es MIA?") == "¿que es mia?"),
        ]
        name, task = min(tasks, key=lambda item: rows.get(item[0], 0))
        passed = bool(task())
        self._skill(name, passed)
        return self._record("practice", "pass" if passed else "fail", "Executed one built-in practice check.",
            self.say("I practiced ", "Practiqué ") + name + ": " +
            self.say("passed." if passed else "failed.", "superado." if passed else "fallido."))

    def _record(self, intent, outcome, reason, reply):
        self.turn_outcome = outcome
        if intent in ("canonical_name", "character_identity"):
            self.context_stats["canonical_read"] = True
        return super()._record(intent, outcome, reason, reply)

    def _session_definition(self, message):
        definition = SESSION_DEFINITION.fullmatch(message)
        if definition:
            self.awaiting_memory = False
            self._language("es" if definition["spanish"] else "en")
            reply = definition["acknowledgment"] or self.say("Got it for this chat.", "Entendido para esta conversación.")
            self.remember_turn(message, reply, status="session_definition")
            self.awareness.observe_answer("working_memory", "operator_testimony", {"session_turns": 1})
            return self._record("session_definition", "ok", "Recorded an explicit definition in working memory.", reply)
        query = SESSION_DEFINITION_QUERY.fullmatch(message)
        if query:
            key = (query["term"] or query["spanish_term"] or query["recalled_term"]).casefold()
            for turn in reversed(self.session_turns):
                if turn["status"] != "session_definition":
                    continue
                earlier = SESSION_DEFINITION.fullmatch(turn["user"])
                if earlier and earlier["term"].casefold() == key:
                    self.awaiting_memory = False
                    self._language("es" if query["spanish"] else "en")
                    self.awareness.observe_answer("working_memory", "operator_testimony", {"session_turns": 1})
                    return self._record("session_recall", "ok", "Read the latest definition from the current session.",
                                        earlier["definition"].strip() + ".")

    def respond(self, message):
        self.turn_number += 1
        self.turn_outcome = None
        # Diagnostic reads retain the preceding turn's actual context metrics.
        # Ordinary turns must not expose a stale neural context report.
        if message.strip().casefold() not in {"/why","/context","/state","/timings"}:
            self.context_stats.clear()
        try:
            reply = self._respond(message)
        except sqlite3.Error:
            # Metadata and the user-visible statement form one write. A later
            # successful turn must never commit half of a failed request.
            self.db.rollback()
            self._saved_focus = self._pending_edit = None
            raise
        self.previous_operator_input = message.strip()
        # Include verified natural-language results in working memory, not command output.
        canonical = self.context_stats.get("canonical_read")
        if ((self.turn_outcome == "verified_rule" or canonical) and reply
                and not self.context_stats.get("local_read") and not message.lstrip().startswith("/")):
            self.remember_turn(message.strip(), reply, status="verified_rule")
            if canonical:
                self.session_turns[-1]["canonical_read"] = True
        return reply

    def _respond(self, message):
        message = message.strip()
        if not message or len(message) > 4000:
            return super().respond(message)
        t = normalize(message).strip("¿?¡!., ")
        # An anchored, affirmative intent is required. Questions, quotations and
        # incidental mentions do not silently persist ordinary conversation.
        natural = re.sub(r"^mia(?:\s*[,!:]\s*|\s+)", "", message, count=1, flags=re.I)
        correction = SAVED_FACT_CORRECTION.fullmatch(natural.lstrip("¡"))
        if correction:
            self.awaiting_memory = False
            self._language("es" if correction["spanish"] else "en")
            return self._correct_saved_fact(correction["statement"])
        natural = natural.lstrip("¿¡")
        n = normalize(natural).strip("¿?¡!., ")
        pending_scope = self.awaiting_memory_scope if self.awaiting_memory else "profile"
        self.awaiting_memory_scope = "profile"
        if inline_language_task(message):
            self.awaiting_memory = False
            if self.model is not None:
                return super().respond(message)
        from mia_location import route
        resolved = route(self.awareness, natural, n, self.language, owner=self.profile_id == 'owner')
        if resolved is not None:
            lang, text = resolved
            if getattr(self.model, "foundation", False) is True:
                self.context_stats["local_read"] = True
            self._language(lang)
            self.awaiting_memory = False
            return self._record("environment_awareness", "verified_rule", "Local device or profile setting.", text)
        edit = self._memory_followup(natural, n)
        if edit is not None:
            return edit
        session_reply = self._session_definition(natural)
        if session_reply is not None:
            return session_reply
        from mia_memory import dated_recall_request
        dated_request = dated_recall_request(natural,datetime.now().astimezone().date())
        if dated_request is not None:
            self.awaiting_memory = False
            day, lang = dated_request
            self._language(lang)
            if day is None or day.year not in range(2,9999):
                return self._record("dated_memory","not_found","Date could not be resolved.",
                                    self.say("Which valid date did you mean?","¿A qué fecha válida te refieres?"))
            saved = self.memory_metadata.saved_on(day,limit=11)
            if not saved:
                return self._record("dated_memory","not_found","No dated private records.",
                    self.say(f"I have no saved entries for {day}.",
                             f"No tengo recuerdos guardados para el {day}."))
            heading = self.say(f"Entries from your profile saved or updated on {day}",
                               f"Recuerdos de tu perfil guardados o actualizados el {day}")
            reply = heading+"\n"+"\n".join("• "+row[0] for row in saved[:10])
            if len(saved)>10:
                reply += "\n"+self.say("More entries are available for that date.","Hay más recuerdos para esa fecha.")
            return self._record("dated_memory","ok","Read dated private records.",reply)
        shared_query = re.fullmatch(
            r"(what do you remember from general memory about|qu[eé] recuerdas de la memoria general sobre)\s+(.+?)[?!.]*",
            natural, re.I)
        if shared_query:
            self.awaiting_memory = False
            self._language("es" if normalize(shared_query[1]).startswith("que") else "en")
            rows = self.shared.search(shared_query[2]) if self.shared else []
            return self._record("shared_memory_recall", "ok" if rows else "not_found",
                                "Read explicitly requested general memory.",
                                "\n".join(row["text"] for row in rows) or self.say(
                                    "I couldn't find that in general memory.", "No encontré ese dato en la memoria general."))
        # Explicit scope commands run before legacy memory aliases. Never infer
        # permission to expose a private profile statement to all profiles.
        scoped = re.fullmatch(
            r"(?:please |can you |could you |por favor |puedes )?"
            r"(?P<verb>memorize|remember|save|store|memoriza|recuerda|guarda)\s+"
            r"(?:this|that|it|esto|eso)\s+(?:to|in|into|en)\s+"
            r"(?:my |the |la |el )?"
            r"(?P<scope>general memory|shared memory|profile memory|private memory|active profile|"
            r"memoria general|memoria compartida|memoria privada|memoria del perfil|perfil activo)"
            r"(?:\s*[:,]\s*(?P<value>.+?))?[?!.]*", natural, re.I)
        if scoped:
            self.awaiting_memory = False
            self.awaiting_memory_scope = "profile"
            self._language("es" if normalize(scoped["verb"]) in ("memoriza", "recuerda", "guarda") else "en")
            shared = memory_key(scoped["scope"]) in ("general memory", "shared memory", "memoria general", "memoria compartida")
            if shared and (self.shared is None or self.profile_id != "owner"):
                return self.say("Only the Owner profile can edit general memory.",
                                "Solo el perfil propietario puede editar la memoria general.")
            value = (scoped["value"] or "").strip()
            # Keep exact payload punctuation. Trailing punctuation on a scope
            # command without a payload belongs to the command, not the fact.
            if value and natural[-1:] in (".", "!") and not value.endswith(natural[-1]):
                value += natural[-1]
            if not value:
                # Require the exact text for an explicit change of storage scope.
                # Do not silently promote the previous private statement.
                self.awaiting_memory = True
                self.awaiting_memory_scope = "general" if shared else "profile"
                return self.say("What exactly should I save to general memory?" if shared else
                                "What exactly should I save to your profile?",
                                "¿Qué debo guardar exactamente en la memoria general?" if shared else
                                "¿Qué debo guardar exactamente en tu perfil?")
            if value.endswith("?") or natural.endswith("?"):
                return self.say("Please state the exact fact you want me to save.",
                                "Indica el dato exacto que quieres que guarde.")
            return self._edit_shared(value, False) if shared else self._save_explicit_memory(value)
        # Natural explicit save requests without a "this:" delimiter are
        # common in speech. Only accept anchored commands and actual statements.
        direct_save = re.fullmatch(
            r"(?:please |can you |could you |would you |i want you to |por favor |puedes )?"
            r"(?:memorize(?: that)?|hard[- ]memorize(?: that)?|long[- ]term memorize(?: that)?|"
            r"commit (?:this|that) to (?:your )?memory|(?:don't|don’t|dont|do not) forget this|"
            r"save to (?:my |your )?(?:hard|long[- ]term|persistent|permanent) memory|"
            r"memoriza(?: que)?|guarda en (?:tu )?memoria a largo plazo)"
            r"\s*[:,]?\s+(.+)", natural, re.I)
        if direct_save and not natural.endswith("?"):
            value=direct_save[1].strip()
            if re.match(r"^(?:my |i (?:am|have|live|work|own|prefer|like|was)\b|your |mi |yo |me llamo |soy |tengo |vivo |trabajo |tu )",value,re.I) and not re.search(r"[?¿\r\n]|\b(?:if i|if you|suppose|imagine|pretend|hypothetically|imagina|supongamos)\b",value,re.I):
                self.awaiting_memory=False
                self._language(conversational_language(value,self.language))
                return self._save_explicit_memory(value)
        # Recognize intent from whole phrases, not a single memory keyword.
        # Exact semantic variants can save; uncertain near-matches only ask.
        hard_phrase = (r"(?:place|put|save|store|commit|add|record|keep|log) (?:this|that|it|this information|that information) "
                       r"(?:to|in|into|as) (?:my |your )?(?:hard|long[- ]term|permanent|persistent) memory|"
                       r"(?:long[- ]term|hard)[- ]memorize (?:this|that)|"
                       r"(?:memorize|remember) (?:this|that)(?: for next time)?|"
                       r"(?:commit|save) (?:this|that|it) to (?:your )?memory|"
                       r"(?:don't|don’t|dont|do not) forget (?:this|that)|"
                       r"no olvides (?:esto|eso)|recuerda (?:esto|eso) para la pr[oó]xima(?: vez)?|"
                       r"(?:memorize|remember|retain) (?:this|that|it) (?:long[- ]term|permanently|forever)|"
                       r"(?:keep|save|remember) (?:this|that|it) (?:for the future|for future conversations|for future reference)|"
                       r"(?:make a permanent note of|don't ever forget|do not ever forget) (?:this|that|it)|"
                       r"recuerda esto|recordar esto|memoriza esto|memorizar esto|reconocer esto|reconcer esto|"
                       r"(?:guarda|guardar|mete|pon|anota|registra) (?:esto|eso|lo que te dije) en (?:tu )?memoria (?:a largo plazo|permanente)|"
                       r"(?:recuerda|memoriza|guarda) (?:esto|eso) (?:para siempre|para el futuro|a largo plazo)|"
                       r"(?:save|guarda) (?:this|that|esto|eso) (?:en|in|to) (?:tu |your )?(?:hard memory|memoria a largo plazo)")
        hard_prefix = r"(?:(?:hey[,!]?\s+|oye[,!]?\s+)?(?:can you |could you |would you |please |puedes |podrias |podrías |por favor )?(?:please |por favor )?)"
        hard = re.fullmatch(hard_prefix + r"(?:" + hard_phrase + r")(?:\s*[:,]\s*([^?]+))?[?!.]*", natural, re.I)
        hard_tail = re.fullmatch(r"([^?]+?)[,.;]\s*" + hard_prefix + r"(?:" + hard_phrase + r"|memorize this|remember this)[?!.]*", natural, re.I)
        if hard or hard_tail:
            phrase = natural if hard else natural[len(hard_tail[1]):]
            if re.search(r"\b(?:olvides|recuerda|recordar|memoriza|memorizar|reconocer|reconcer|guarda|guardar|memoria|mete|pon|anota|registra)\b",normalize(phrase)):
                self._language("es")
            else:
                self._language(conversational_language(phrase,self.language))
            value = (hard[1] or "").strip() if hard else hard_tail[1].strip()
            if not hard and (value.startswith(("/", '"', '“')) or re.search(r"\b(?:do not|don't|never|if i say|if you say|no guardes|nunca)\s*$",value,re.I)):
                self.awaiting_memory=False
                return self.say("Nothing saved.","No guardé nada.")
            if value:
                self.awaiting_memory=False
                return self._save_explicit_memory(value)
            prior=getattr(self,"previous_operator_input","")
            # Only the immediately preceding affirmative, declarative user
            # statement is eligible. Never use a generated answer as memory.
            eligible = re.match(
                r"^(?:my|i (?:am|have|live|work|own|prefer|like|was|usually|always|go by)|our|your|"
                r"call me|mi|mis|yo|soy|tengo|vivo|trabajo|me (?:llamo|gusta|dicen)|nuestro|tu)\b", normalize(prior))
            ambiguous = re.search(
                r"[?¿\"“”]|\b(?:if|suppose|imagine|pretend|hypothetically|si|imagina|supongamos|"
                r"do not save|don't save|no guardes|this chat only|solo para esta conversacion)\b", normalize(prior))
            if (eligible and not ambiguous and len(prior)<=1000
                    and not self.db.execute("SELECT 1 FROM memories WHERE text=?", (prior,)).fetchone()):
                self.awaiting_memory=False
                return self._save_explicit_memory(prior)
            self.awaiting_memory=True
            return self.say("What would you like me to remember in long-term memory?","¿Qué quieres guardar en mi memoria?")
        # Near-sounding ASR/typing variations: conservative full-command
        # similarity, not fuzzy matching arbitrary facts or user names.
        # A possible intent is not authorization; ask for the exact fact.
        from difflib import SequenceMatcher
        fuzzy = re.sub(r"^(?:hey |oye )?(?:(?:can you|could you|would you|please|puedes|podrias|por favor)\s+)?","",n)
        fuzzy = re.sub(r"[^a-z0-9 ]"," ",fuzzy)
        fuzzy = " ".join(fuzzy.split())
        if 2<=len(fuzzy.split())<=9 and not re.search(r"\b(?:not|never|dont|no|nunca|if|si|quote|quoted|translate|traduce)\b",fuzzy):
            aliases = (("memorize this","en"),("remember this","en"),("save that to hard memory","en"),
                       ("put that in long term memory","en"),("long term memorize this","en"),
                       ("recuerda esto","es"),("memoriza esto","es"),("guarda eso en tu memoria","es"))
            # Exact legacy commands retain their established behavior.
            score,closest,lang=max((SequenceMatcher(None,fuzzy,alias,autojunk=False).ratio(),alias,lang) for alias,lang in aliases)
            if 0.86<=score<1.0 and abs(len(fuzzy.split())-len(closest.split()))<=1 and fuzzy.split()[-1] in ("this","that","it","memory","esto","eso","memoria"):
                self._language(lang)
                self.awaiting_memory=True
                return self.say("Did you mean to save something? Tell me what to remember.","¿Quieres guardar algo? Dime qué debo recordar.")
        overview = self._memory_overview(natural)
        if overview is not None:
            return overview
        identity_reply=self._identity_recall(natural)
        if identity_reply is not None:
            return identity_reply
        contextual = self._contextual_recall(recall_question(natural))
        if contextual is not None:
            return contextual
        direct_reply=self._direct_conversation_recall(natural)
        if direct_reply is not None:
            return direct_reply
        # Bounded current-session testimony: explicitly select one speaker, never persistent facts.
        if not message.startswith("/"):
            started=perf_counter()
            plan=plan_evidence(message,self.session_turns)
            if plan is not None:
                self.awaiting_memory=False
                self._language(plan["language"])
                reply=direct_plan_reply(plan)
                if plan["action"]=="acknowledge":
                    self.remember_turn(message,reply,status="operator_statement")
                self.context_stats={"route":"direct_plan_testimony","retrieval_ms":round((perf_counter()-started)*1000,3)}
                source_status=("assistant_testimony" if plan["source"]=="mia_current_session" else "operator_testimony")
                self.awareness.observe_answer("working_memory",source_status if plan["action"] in ("recall","acknowledge") else plan["action"])
                return self._record("working_memory",plan["action"],"Bounded current-session plan testimony; no model call or persistent write.",reply)
        # Native prompts intentionally omit the complete self-model. Resolve
        # local readings here, before asking a model to infer absent facts.
        from mia_awareness import local_question
        compact = getattr(self.model, "foundation", False) is True
        local = local_question(n) if compact else None
        if local and local[0] == "file":
            if compact:
                self.context_stats["local_read"]=True
            self.awaiting_memory=False
            self._language(local[1])
            return self._record("file_access","verified_rule","No file was selected or opened.",
                self.say("Choose ☰ → Read selected text file, select one local text file and confirm your question. I can only read it for that reply. The Owner profile can also use Browse & search files… to find a document and ask about it or request a summary.",
                         "En ☰ → Read selected text file, elige un archivo de texto local y confirma tu pregunta. Solo puedo leerlo para esa respuesta. El perfil propietario también puede usar Browse & search files… para buscar documentos, hacer preguntas o pedir un resumen."))
        # Explicit local location declaration; never infer geography from IP,
        # timezone, a profile name, or model weights. Preserve original spelling.
        location_set=re.fullmatch(r"(?:/location\s+|(?:please )?(?:remember|record|set) (?:that )?(?:your|our|the device's) (?:current )?location (?:is |to )|(?:recuerda|registra) (?:que )?(?:tu|nuestra) ubicaci[oó]n (?:es |en ))(.+?)\s*[.!]?",natural,re.I)
        city_set = re.fullmatch(r"(?:(?:please )?(?:set|configure) (?:my|our|the|your) (?:reported )?city to |"
                                r"(?:por favor )?(?:configura|establece) (?:mi|nuestra|la|tu) ciudad (?:en|como) )"
                                r"(.+?)\s*[.!]?", natural, re.I)
        if city_set and not re.search(r"[?¿;:]|\b(?:if|unless|si|instead|pero|then|and|y|or|o)\b", n):
            location_set = city_set
        if location_set and n!="/location clear" and not natural.endswith("?"):
            self.awaiting_memory=False
            if city_set:
                self._language("es" if " ciudad " in n else "en")
            else:
                self._language(conversational_language(natural,self.language))
            city=location_set[1].strip()
            try:
                self.awareness.set_location(city)
            except ValueError:
                return self.say("Enter a city and optionally a region, not an address or coordinates.",
                                "Indica una ciudad y, opcionalmente, una región; no una dirección ni coordenadas.")
            return self._record("location_setting","ok","Operator explicitly reported a city.",
                self.say("Saved your reported device location: ","Guardé la ubicación indicada del dispositivo: ")+city+
                self.say(". I cannot verify it with live GPS.",". No puedo verificarla con GPS en vivo."))
        if n in ("/location clear","forget your location","forget our location","olvida tu ubicacion"):
            self.awareness.clear_location()
            return self._record("location_setting","ok","Explicitly cleared private location.",
                self.say("Cleared the saved device location.","Borré la ubicación guardada del dispositivo."))

        # Narrow local-only environmental queries, distinct from advice,
        # translation, memory requests and arbitrary geographic inference.
        environmental_queries={
            "/environment":("all",None), "/resources":("resources",None),
            "are you docked":("dock","en"),"is the device docked":("dock","en"),
            "what is your docking status":("dock","en"),"estas acoplada":("dock","es"),
            "estas conectada a una base":("dock","es"),"cual es tu estado de acoplamiento":("dock","es"),
            "what gpu do you have":("graphics","en"),"what is your gpu":("graphics","en"),
            "what graphics card do you have":("graphics","en"),"que gpu tienes":("graphics","es"),
            "que tarjeta grafica tienes":("graphics","es"),
            "how much free storage do you have":("resources","en"),
            "how much disk space is available":("resources","en"),
            "what resources are available":("resources","en"),
            "what are your available system resources":("resources","en"),
            "cuanto espacio libre tienes":("resources","es"),"que recursos tienes disponibles":("resources","es"),
            "what is your power status":("power","en"),"are you charging":("power","en"),"estas cargando":("power","es"),"are you on external power":("power","en"),
            "estas usando bateria":("power","es"),"cual es tu estado de energia":("power","es"),
            "what is your configured location":("location","en"),
            "cual es tu ubicacion configurada":("location","es"),
        }
        env=environmental_queries.get(n)
        if local and local[0] in ("ram","power","location","host"):
            env=local
        if env:
            if compact:
                self.context_stats["local_read"]=True
            self.awaiting_memory=False
            kind,lang=env
            if lang:self._language(lang)
            # Do not assume that a non-desktop interface grants host sensing.
            if kind=="location":
                device={}
            elif kind=="host":
                device=self.awareness.host or {}
            elif kind in ("ram","power") and compact:
                from mia_awareness import device_status
                device=device_status() if self.awareness.host else {}
            else:
                device=self.awareness.live_device() or {}
            replies=[]
            if kind in ("all","resources","ram"):
                for key,en,es in (("ram_bytes","OS-visible RAM","RAM visible para el sistema"),
                                   ("available_ram_bytes","Available RAM","RAM disponible")):
                    value=device.get(key)
                    replies.append(self.say(en,es)+": "+(f"{value/2**30:.1f} GiB" if type(value) is int and value>=0 else self.say("unavailable","no disponible"))+".")
            if kind in ("all","resources"):
                disk=device.get("storage") or {}
                for key,en,es in (("total_bytes","Application-volume capacity","Capacidad del volumen de la aplicación"),
                                   ("free_bytes","Application-volume free storage","Espacio libre del volumen de la aplicación")):
                    value=disk.get(key)
                    replies.append(self.say(en,es)+": "+(f"{value/2**30:.1f} GiB" if type(value) is int and value>=0 else self.say("unavailable","no disponible"))+".")
            if kind in ("all","graphics"):
                graphics=device.get("graphics") or {}
                adapters=graphics.get("adapters")
                replies.append(self.say("OS-reported graphics adapters: ","Adaptadores gráficos indicados por el sistema: ")+(", ".join(adapters) if adapters else self.say("unavailable","no disponible"))+". "+
                    self.say("This does not verify GPU acceleration or available VRAM.","Esto no verifica la aceleración de GPU ni la VRAM disponible."))
            if kind in ("all","dock"):
                docking=device.get("docking") or {}
                state=docking.get("docked")
                label=self.say("docked mode","modo acoplado") if state is True else self.say("undocked mode","modo no acoplado") if state is False else self.say("unknown","desconocido")
                replies.append(self.say("OS docking status: ","Estado de acoplamiento del sistema: ")+label+". "+
                    self.say("A physical USB-C dock may not be reported.","Es posible que el sistema no detecte una base USB-C física."))
            if kind in ("all","power"):
                power=device.get("external_power")
                pct=device.get("battery_percent")
                replies.append(self.say("External power: ","Alimentación externa: ")+(self.say("connected","conectada") if power is True else self.say("disconnected","desconectada") if power is False else self.say("unknown","desconocida"))+".")
                replies.append(self.say("Battery: ","Batería: ")+(f"{pct}%" if type(pct) is int and 0<=pct<=100 else self.say("unavailable","no disponible"))+".")
                charging=device.get("charging")
                replies.append(self.say("Battery charging: ","Cargando batería: ")+(self.say("yes","sí") if charging is True else self.say("no","no") if charging is False else self.say("unknown","desconocido"))+".")
            if kind in ("all","location"):
                loc=self.awareness.location()
                replies.append((self.say("Configured operator-reported location: ","Ubicación configurada por el usuario: ")+loc["city"]+" ("+loc["reported_at"]+").") if loc else self.say("No configured location.","No hay ubicación configurada."))
                replies.append(self.say("Not live GPS.","No es GPS en vivo."))
            if kind in ("all","host"):
                replies.insert(0,self.say("Host: ","Equipo: ")+(device.get("device") or self.say("unidentified","sin identificar"))+". "+
                    self.say("Processor: ","Procesador: ")+(device.get("processor") or self.say("unknown","desconocido"))+". "+
                    self.say("Operating system: ","Sistema operativo: ")+(device.get("operating_system") or self.say("unknown","desconocido"))+" "+(device.get("os_release") or "")+". "+
                    self.say("Architecture: ","Arquitectura: ")+(device.get("architecture") or self.say("unknown","desconocida"))+". "+
                    self.say("Logical CPU threads: ","Hilos lógicos de CPU: ")+(str(device["logical_cpus"]) if type(device.get("logical_cpus")) is int else self.say("unknown","desconocido"))+".")
            return self._record("environment_awareness","verified_rule","Read OS evidence and separately configured location; unknown is not a negative reading."," ".join(replies))
        # Calendar date and observed holiday questions are bounded; personal
        # appointments are explicitly unavailable, not guessed from memories.
        calendar_queries={
            "what day is tomorrow":("tomorrow","en"),"what is tomorrow's date":("tomorrow","en"),
            "que dia es manana":("tomorrow","es"),"cual es la fecha de manana":("tomorrow","es"),
            "what is the next federal observed holiday":("next","en"),"what is the next observed holiday":("next","en"),
            "cual es el proximo feriado federal observado":("next","es"),
            "is today an observed federal holiday":("today","en"),"hoy es feriado federal observado":("today","es"),
            "what is on my calendar today":("appointments","en"),"what appointments do i have today":("appointments","en"),
            "que citas tengo hoy":("appointments","es"),"que tengo en mi calendario hoy":("appointments","es"),
            "/calendar":("calendar",None),
        }
        cq=calendar_queries.get(n)
        if local and local[0] in ("next_actual","appointments"):
            cq=local
        from mia_avatar_context import holiday_on, holiday_on_request
        requested_holiday = holiday_on_request(n)
        if requested_holiday is not None:
            if compact:
                self.context_stats["local_read"]=True
            day, lang, federal, observed = requested_holiday
            self.awaiting_memory=False
            self._language(lang)
            if day is None or not 2 <= day.year <= 9998:
                reply = self.say("Which valid date did you mean?", "¿A qué fecha válida te refieres?")
            else:
                row = holiday_on(day, federal=federal, observed=observed)
                if row is None:
                    reply = self.say(f"My US calendar has no matching holiday on {day}.",
                                     f"Mi calendario de EE. UU. no registra un feriado de ese tipo el {day}.")
                else:
                    reply = row[lang] + f" ({row['actual_date']})."
                    if row["date"] is not None and row["date"] != row["actual_date"]:
                        reply += self.say(f" Federal observance: {row['date']}.", f" Observancia federal: {row['date']}.")
            return self._record("calendar", "verified_rule", "Built-in US holiday date and federal observance.", reply)
        if cq:
            if compact:
                self.context_stats["local_read"]=True
            from datetime import timedelta
            from mia_avatar_context import calendar_context,observed_context
            self.awaiting_memory=False
            kind,lang=cq
            if lang:self._language(lang)
            day=datetime.now().astimezone().date()
            if kind=="appointments":
                reply=self.say("I do not have access to your personal calendar or appointments.","No tengo acceso a tu calendario personal ni a tus citas.")
            elif kind=="next_actual":
                row=calendar_context(day)["next"]
                reply=self.say("Next in my US calendar is ","Lo próximo en mi calendario de EE. UU. es ")+row[self.language]+" ("+row["date"]+")."
            elif kind=="tomorrow":
                tomorrow=day+timedelta(days=1)
                names=("Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday") if self.language=="en" else ("lunes","martes","miércoles","jueves","viernes","sábado","domingo")
                reply=self.say("Tomorrow is ","Mañana es ")+names[tomorrow.weekday()]+", "+tomorrow.isoformat()+"."
            elif kind=="calendar":
                return self._record("calendar","verified_rule","OS local date and offline holiday rules.",json.dumps({"date":day.isoformat(),"holidays":calendar_context(day),"observed_federal":observed_context(day)},ensure_ascii=False))
            else:
                row=observed_context(day)[kind]
                reply=(self.say("US federal observed holiday: ","Feriado federal observado de EE. UU.: ")+row[self.language]+" ("+row["date"]+").") if row else self.say("No usual US federal observed holiday today.","Hoy no hay feriado federal observado habitual de EE. UU.")
                reply+=" "+self.say("Usual Monday-Friday schedule, not your employer's calendar.","Horario habitual de lunes a viernes, no el calendario de tu empleador.")
            return self._record("calendar","verified_rule","OS local date and offline calendar evidence.",reply)

        # Recognize bounded first-person device questions; no model or network.
        host_question=bool(re.match(r"^(?:do you know |can you tell me |tell me |please tell me )?(?:what|which|where|how much|are you|is your|que|cual|donde|cuanta|cuanto|sabes|dime)",n))
        battery=bool(re.search(r"\b(?:battery|bateria|charge level|nivel de carga|plugged in|charging|cargando|enchufad[oa])\b",n))
        hardware=bool(re.search(r"\b(?:device|hardware|computer|pc|handheld|operating system|os|ram|memory capacity|processor|cpu|dispositivo|equipo|ordenador|computadora|sistema operativo|memoria ram|procesador|consola)\b",n))
        geographic=bool(re.search(r"\b(?:where (?:you|are you|do you)|physically|physical location|your location|current location|ubicacion|donde (?:estas|te encuentras|funcionas))\b",n))
        host_ref=bool(re.search(r"\b(?:you|your|this|my|the device|tu|tus|este|esta|estas|funcionas|tienes|te encuentras)\b",n))
        complex_query=bool(re.search(r"\b(?:translate|traduce|compare|compara|recommend|recomienda|buy|comprar|invent|imagine|hypothetical|fictional|should|upgrade|install|instala|repair|repara|calculate|calcula|replace|reemplaza|how to|como se)\b",n))
        # Do not confuse character origin or a third-party device with our host.
        if compact and n!="/device":
            host_ref = bool(re.fullmatch(r"(?:do you know |can you tell me |tell me )?"
                r"(?:where (?:you|are you) physically (?:are )?located and what device you run from|"
                r"where (?:you are|are you) physically|what device (?:you|do you) run (?:from|on))",n))
        if n=="/device" or (self.awareness.host is not None and host_question and host_ref and (battery or hardware or geographic) and not complex_query and not re.search(r"\b(?:avatar|sprite|animation|animacion|fictional|story|game)\b",n)):
            if compact:
                self.context_stats["local_read"]=True
            self.awaiting_memory=False
            self._language(conversational_language(natural,self.language))
            device=self.awareness.live_device()
            loc=self.awareness.location()
            replies=[]
            if n=="/device" or hardware:
                if device:
                    name=device.get("device") or self.say("an unidentified device","un dispositivo sin modelo identificado")
                    replies.append(self.say("I run on ","Funciono en ")+name+
                                   " ("+device["operating_system"]+" "+device.get("os_release","")+", "+device["architecture"]+").")
                    if device.get("processor"):
                        replies.append(self.say("Processor: ","Procesador: ")+device["processor"]+".")
                    if device.get("logical_cpus") is not None:
                        replies.append(self.say("Logical CPU threads: ","Hilos lógicos de CPU: ")+str(device["logical_cpus"])+".")
                    if device.get("ram_bytes") is not None:
                        replies.append(self.say("OS-visible RAM: ","RAM visible para el sistema: ")+f'{device["ram_bytes"]/2**30:.1f} GiB.')
                    if device.get("available_ram_bytes") is not None:
                        replies.append(self.say("Available RAM: ","RAM disponible: ")+f'{device["available_ram_bytes"]/2**30:.1f} GiB.')
                else:
                    replies.append(self.say("Host hardware information is unavailable in this interface.","No hay datos del equipo en esta interfaz."))
            if n=="/device" or battery:
                pct=device.get("battery_percent") if device else None
                replies.append(self.say("Battery: ","Batería: ")+str(pct)+"%." if pct is not None else
                               self.say("Battery percentage unavailable.","Porcentaje de batería no disponible."))
                power=device.get("external_power") if device else None
                if power is not None:
                    replies.append(self.say("External power connected.","Alimentación externa conectada.") if power else
                                   self.say("External power disconnected.","Alimentación externa desconectada."))
            if n=="/device" or geographic:
                if loc:
                    replies.append(self.say("Last operator-reported location: ","Última ubicación indicada por el usuario: ")+
                                   loc["city"]+" ("+loc["reported_at"]+"). "+
                                   self.say("I cannot verify your current location with GPS.","No puedo verificar la ubicación actual por GPS."))
                else:
                    replies.append(self.say("I do not have a verified city or live GPS location. You can set one with /location City, Region.",
                                            "No tengo una ciudad confirmada ni GPS en vivo. Puedes indicar una con /location Ciudad, Región."))
            return self._record("host_awareness","verified_rule","Read local device data and separately labeled operator location."," ".join(replies))
        # User-directed response preferences are real persisted feedback, not
        # neural self-training. Narrow intent: never retain arbitrary dialogue.
        concise_en=re.fullmatch(r"(?:please )?(?:i prefer(?: that)? you (?:have |give |use )?(?:quicker|faster|shorter|more concise|brief) (?:response times|responses|replies|answers)(?: to who you are)?|(?:please )?(?:give|use) (?:shorter|more concise|brief) (?:responses|replies|answers) (?:from now on|in future chats))",n)
        concise_es=re.fullmatch(r"(?:prefiero que (?:des|uses) respuestas (?:mas cortas|mas breves|mas rapidas)|(?:por favor )?responde de forma mas breve a partir de ahora)",n)
        # Handle the reported compound feedback without promising automatic storage
        # of every future correction or a change to model weights.
        reported_feedback=re.fullmatch(r"i prefer that you have quicker response times to who you are and when it['’]s corrected you memorize it[., ]+you need to understand inference patterns from transcript errors also",n)
        if concise_en or concise_es or reported_feedback:
            self.awaiting_memory=False
            self._language("es" if concise_es else "en")
            value=("Prefer brief, direct answers, especially about MIA's identity. "
                   "Use confirmed corrections and contextual transcription evidence; never claim unsaved learning.")
            existing=self.db.execute("SELECT id FROM feedback WHERE text=? ORDER BY id LIMIT 1",(value,)).fetchone()
            if existing:
                result=f"Saved entry {existing[0]}."
            else:
                result=super().respond("/feedback "+value)
            if not re.fullmatch(r"Saved entry \d+\.",result):
                return result
            return self.say("Preference saved. I'll keep ordinary replies brief and use confirmed corrections. I can't change my own model weights.",
                            "Preferencia guardada. Daré respuestas breves y usaré correcciones confirmadas. No puedo cambiar los pesos de mi modelo.")
        if n in ("did you save that","did you actually save that","did you save it to memory","did you save that to memory",
                 "did you really save that to memory","did you memorize that","did you commit that to memory",
                 "lo guardaste","lo guardaste en tu memoria","de verdad lo guardaste"):
            self.awaiting_memory=False
            self._language("es" if n.startswith(("lo ","de verdad")) else "en")
            row=self.db.execute("SELECT id,text FROM memories ORDER BY id DESC LIMIT 1").fetchone()
            if row:
                self._saved_focus = self.turn_number, row[0], row[1]
                return self._record("memory_recall","ok","Checked actual stored memory, not a prior model claim.",
                    self.say("My latest saved entry is ","Mi último recuerdo guardado es ")+f'#{row[0]}: '+row[1]+
                    self.say(". That confirms this entry exists, not that a different statement was saved.",
                             ". Esto confirma que existe esta entrada, no que se guardara otra declaración."))
            return self._record("memory_recall","not_found","No saved memory exists in active profile.",
                self.say("There are no saved memories in this profile yet.","Todavía no hay recuerdos guardados en este perfil."))
        if n in ("what does mia stand for and how do you function","what does mia stand for and how do you work",
                 "what is your name and how do you function","what is your full name and how do you work",
                 "que significa mia y como funcionas"):
            self._language("es" if n.startswith("que ") else "en")
            return self._record("canonical_name","verified_rule","Read canonical name and runtime architecture.",
                self.say("I'm MIA — Metacognitive Intelligent Architecture. My local language model handles conversation; my runtime handles memory, device information and supported calculations directly.",
                         "Soy MIA — Metacognitive Intelligent Architecture. Mi modelo local conversa; mi programa gestiona la memoria, los datos del dispositivo y los cálculos compatibles directamente."))
        # Canonical system name is available even without an installed avatar.
        acronym_en={"what does mia stand for","what does your name stand for","what does your acronym mean",
                    "what is your full name","what's your full name","what is your name","what's your name",
                    "what does mia mean","what is the meaning of mia","what is your designation"}
        acronym_es={"que significa mia","que significa tu nombre","que significan tus siglas",
                    "cual es tu nombre completo","cual es tu nombre","como te llamas"}
        compound_en={"what does mia stand for and who created you","what is your full name and who created you",
                     "what does mia stand for, and who created you"}
        compound_es={"que significa mia y quien te creo","cual es tu nombre completo y quien te creo"}
        if n in acronym_en | acronym_es | compound_en | compound_es:
            self.awaiting_memory=False
            self._language("es" if n in acronym_es | compound_es else "en")
            reply=self.say("I'm ","Soy ")+CHARACTER_IDENTITY["name"]+" — "+CHARACTER_IDENTITY["full_name"]+"."
            if n in compound_en | compound_es:
                origin=self._origin_recall("quien te creo" if self.language=="es" else "who created you")
                if origin:
                    reply+=" "+origin
            return self._record("canonical_name","verified_rule","Read fixed system identity.",reply)
        # Canonical fictional identity does not age with the operating system clock.
        character_en={
            "how old is your character","how old is your avatar","where are you from",
            "what is your character's age","where is your character from","what are your roots",
            "how old are you","what is your age","what's your age","are you 35",
            "what is your heritage","what is your ethnicity","what is your descent",
            "are you latina","are you venezuelan","what is your nationality",
            "what do you look like","describe your appearance","describe yourself",
            "do you like fitness","do you work out","do you exercise","what are your hobbies",
        }
        character_es={
            "de donde eres","de donde es tu personaje","cuantos anos tiene tu personaje",
            "cuantos anos tiene tu avatar","que edad tienes","cual es tu ascendencia",
            "cuantos anos tienes","cual es tu edad","eres latina","eres venezolana",
            "como te ves","describe tu apariencia","te gusta el ejercicio","haces ejercicio",
        }
        has_avatar = self.awareness.visual_interface.get("avatar_available")
        if n in character_en | character_es or (has_avatar and n in {"who are you", "quien eres", "cual es tu origen"}):
            self.awaiting_memory=False
            self._language("es" if n in character_es or n in {"quien eres", "cual es tu origen"} else "en")
            age = CHARACTER_IDENTITY["age"]
            reply = self.say(
                f"I'm MIA, Metacognitive Intelligent Architecture. My fictional character is a muscular, athletic Latina of Venezuelan descent, passionate about fitness and strength training and permanently {age} years old. My character age never increases.",
                f"Soy MIA, Metacognitive Intelligent Architecture. Mi personaje ficticio es una latina atlética y musculosa de ascendencia venezolana, apasionada por el ejercicio y el entrenamiento de fuerza y de {age} años permanentes. Mi edad no aumenta.")
            if n in {"how old is your character","how old is your avatar","what is your character's age",
                     "cuantos anos tiene tu personaje","cuantos anos tiene tu avatar"}:
                reply = self.say(f"My fictional character is always {age} years old.",
                                 f"Mi personaje ficticio siempre tiene {age} años.")
            elif n in {"where are you from","where is your character from","what are your roots",
                       "de donde eres","de donde es tu personaje","cual es tu ascendencia"}:
                reply = self.say("My character is of Venezuelan heritage.", "Mi personaje es de ascendencia venezolana.")
            elif has_avatar:
                reply += self.say(" My avatar animates workouts when the artwork supports them.",
                                  " Mi avatar muestra rutinas de ejercicio cuando el arte lo permite.")
            return self._record("character_identity","verified_rule","Read canonical fictional character design.", reply)
        past_activity = {"what were you just doing","what were you doing","what did you just do",
                         "what did you just finish doing","what exercise were you just doing",
                         "what exercise did you just do","what exercise did you just finish",
                         "what workout did you just do","what did you just finish",
                         "que estabas haciendo","que acabas de hacer","que ejercicio acabas de hacer",
                         "que ejercicio estabas haciendo","que ejercicio terminaste"}
        current_activity = {"what are you doing","what are you doing right now","what exercise are you doing",
                            "que estas haciendo","que haces ahora","que ejercicio estas haciendo"}
        outfit_questions = {"what are you wearing","que ropa llevas"}
        # When no activity has been observed, ordinary social questions belong
        # to the conversation. Retain verified exercise and apparel answers.
        casual_activity = (getattr(self.model,"native_rc",False) is True and
                           n in {"what are you doing","what are you doing right now",
                                 "que estas haciendo","que haces ahora"} and
                           not (self.awareness.render_state or {}).get("clip"))
        if has_avatar and not casual_activity and n in past_activity | current_activity | outfit_questions:
            from mia_avatar_context import activity_reply
            self.awaiting_memory=False
            self._language(conversational_language(natural,self.language))
            past = n in past_activity
            state = self.awareness.last_completed_activity if past else self.awareness.render_state
            if n in outfit_questions:
                reply=self.say("I'm wearing my black training outfit and sneakers.",
                               "Llevo mi conjunto negro de entrenamiento y mis zapatos deportivos.") if state and state.get("outfit")=="gym" else self.say("I'm not sure which outfit is active right now.","No tengo confirmada la ropa actual.")
            else:
                reply=activity_reply(state.get("clip") if state else None,past,self.language)
            self.awareness.observe_answer("verified_rule","verified")
            return self._record("avatar_activity","verified_rule","Read verified avatar activity metadata.",reply)
        if n in {"is today a holiday","what holiday is today","what holiday is it today",
                 "is it christmas","is today christmas","what is the next holiday",
                 "what's the next holiday","hoy es feriado","que feriado es hoy",
                 "hoy es navidad","cual es el proximo feriado"}:
            from mia_avatar_context import calendar_context
            self.awaiting_memory=False
            self._language(conversational_language(natural,self.language))
            cal=calendar_context(datetime.now().astimezone().date())
            lang=self.language
            if n in {"is it christmas","is today christmas","hoy es navidad"}:
                reply=self.say("Merry Christmas! Today is Christmas Day.","¡Feliz Navidad! Hoy es Navidad.") if cal["today"] and cal["today"]["en"]=="Christmas Day" else self.say("Christmas Day is December 25; today is not Christmas Day.","Navidad es el 25 de diciembre; hoy no es Navidad.")
            elif n in {"what is the next holiday","what's the next holiday","cual es el proximo feriado"}:
                reply=self.say("The next holiday in my calendar is ","El próximo feriado de mi calendario es ")+cal["next"][lang]+" ("+cal["next"]["date"]+")."
            else:
                reply=self.say("Today is ","Hoy es ")+cal["today"][lang]+"!" if cal["today"] else self.say("No holiday is listed for today in my built-in US calendar.","No hay un feriado registrado hoy en mi calendario de EE. UU.")
            return self._record("calendar","verified_rule","OS local date and built-in holiday rules.",reply)
        animation_questions={"what are you doing","what are you doing right now","what animation are you playing",
                             "what frame are you displaying","what are you wearing","can you see your artwork",
                             "can you see your frames","can you see yourself","do you know your current animation",
                             "que estas haciendo","que haces ahora","que animacion estas mostrando",
                             "que ropa llevas","puedes ver tus animaciones","puedes ver tus cuadros"}
        if not casual_activity and n in animation_questions and self.awareness.visual_interface.get("avatar_available"):
            self.awaiting_memory=False
            self._language(conversational_language(natural,self.language))
            frame=self.awareness.render_state
            if frame:
                from mia_character import OUTFITS
                outfit=OUTFITS[frame["outfit"]][2 if self.language=="es" else 1]
                detail=(self.say("At the start of this request, my rendered avatar was using ","Al iniciar esta solicitud, mi avatar mostraba ")+outfit+
                    self.say(", animation ",", animación ")+frame["clip"]+self.say(", frame ",", fotograma ")+str(frame["frame"]+1)+".")
            else:
                detail=self.say("I know my artwork catalog, but have no renderer snapshot for this request.","Conozco mi catálogo de arte, pero no tengo una captura del estado de animación para esta solicitud.")
            return self._record("avatar_state","verified_rule","Read renderer metadata; no pixel interpretation.",
                detail+" "+self.say("I can inspect animation metadata, not visually interpret images yet.","Puedo consultar los datos de animación, pero todavía no interpretar imágenes visualmente."))
        # Direct questions about this interface use actual runtime metadata,
        # not model guesses. Never intercept requests to store or edit memory.
        visual=self.awareness.visual_interface
        avatar_question = re.search(r"\b(?:avatar|sprite|animation|animations|animacion|animaciones|personaje animado)\b",n)
        own_interface = re.search(r"\b(?:you|your|tu|tus|tienes|eres|te|puedes|sabes)\b",n)
        query_or_correction = re.search(r"\b(?:do you|did you|are you|can you|what is|what does|what do|how|why|you have|you do have|you actually have|tienes|eres|sabes|como|por que|cual|que es)\b",n)
        if (visual.get("avatar_available") and avatar_question and own_interface and query_or_correction
                and not re.match(r"^(?:/|remember|memorize|forget|save|learn|recuerda|memoriza|olvida|guarda|aprende|translate|traduce|write|escribe)\b",n)
                and not re.search(r"\b(?:ammunition|ammo|gun|weapon|bullets|municion|arma)\b",n)
                and not re.search(r"\b(?:draw|create|design|change|wear|remove|disable|enable|dibuj|crea|disena|cambia|quita|desactiva|activa)\w*\b",n)):
            self.awaiting_memory=False
            self._language(conversational_language(natural,self.language))
            self.awareness.observe_answer("verified_rule","verified",{"avatar_available":True})
            return self._record("desktop_avatar","verified_rule","Read configured desktop visual interface.",
                self.say("Yes. My desktop interface has an illustrated avatar, including a status sprite and a full-body character. It animates while I think, speak, and perform supported activities. That's me on screen!",
                         "Sí. Mi interfaz de escritorio tiene un avatar ilustrado, con un personaje de estado y otro de cuerpo completo. Se anima mientras pienso, hablo y realizo actividades compatibles. ¡Esa soy yo en pantalla!"))
        # Live clock queries always bypass Qwen and pending memory capture.
        clock = clock_question(natural)
        if local and local[0] in ("time","date","both"):
            clock = local[1], local[0]
        if clock:
            if compact:
                self.context_stats["local_read"]=True
            self.awaiting_memory = False
            language, kind = clock
            self._language(language)
            now = datetime.now().astimezone()
            weekdays = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday") if language == "en" else ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
            date = weekdays[now.weekday()] + ", " + now.date().isoformat()
            time = now.strftime("%I:%M %p").lstrip("0") + " " + (now.tzname() or "local")
            offset=now.strftime("%z")
            if offset:time+=" (UTC"+offset[:3]+":"+offset[3:]+")"
            answer = {"date": date, "time": time, "both": date + " — " + time}[kind]
            return self._record("local_clock", "verified_rule", "Read current operating system clock.",
                                self.say("My device clock: ", "El reloj de mi dispositivo: ") + answer)
        problem = grouped_subtraction(natural)
        if problem is not None:
            self.awaiting_memory = False
            language, groups, per_group, removed, remaining, only_number = problem
            self._language(language)
            self._skill("word_problem", remaining >= 0)
            if remaining < 0:
                return self._record("word_problem", "inconsistent", "Removed quantity exceeds starting quantity.",
                    self.say("The quantities are inconsistent.", "Las cantidades son inconsistentes."))
            return self._record("word_problem", "verified_rule", "Computed equal groups minus removed quantity.",
                str(remaining) if only_number else
                self.say("The result is ", "El resultado es ") + f"{remaining}. ({groups} × {per_group} − {removed})")
        # An explicit topic marker can precede an otherwise complete arithmetic
        # request. Never strip other prose or search for a partial expression.
        math_request = re.sub(
            r"^(?:new (?:topic|subject|question)|different (?:topic|question)|"
            r"otro tema|otra pregunta|cambio de tema)[.:!]\s+[¿¡]?", "", natural,
            count=1, flags=re.I)
        expression, only_number = NUMBER_ONLY.subn("", math_request)
        match = re.fullmatch(r"(?:what is|calculate|(?P<spanish>cu[aá]nto es|calcula))\s+"
                             r"(?P<expression>[0-9+\-*/(). ×÷−]+)\??", expression, re.I)
        if match:
            self.awaiting_memory = False
            self._language("es" if match["spanish"] else "en")
            return self._math(match["expression"], only_number=bool(only_number))
        if self.awaiting_memory:
            self.awaiting_memory = False
            if n in ("cancel", "never mind", "nevermind", "cancel that", "no", "no thanks", "no gracias", "cancela", "olvidalo"):
                return self.say("Okay, I didn't save anything.", "De acuerdo, no guardé nada.")
            if re.match(r"^(?:please )?(?:(?:do not|don't|dont|never)\s+(?:save|remember|memorize|store)|no\s+(?:guardes|recuerdes|memorices)|nunca\s+(?:guardes|recuerdes|memorices))\b", n):
                return self.say("Okay, I didn't save anything.", "De acuerdo, no guardé nada.")
            # A new save command selects its own destination. A prior bare
            # request must never promote the entire command into shared data.
            other_command = re.match(
                r"^(?:please |can you |could you |would you |por favor |puedes )?"
                r"(?:remember|memorize|save|commit|recuerda|memoriza|guarda|forget|olvida|"
                r"replace the memory|reemplaza el recuerdo)\b", n)
            incidental = re.search(r"\b(?:memorize this|remember this|memoriza esto|recuerda esto|hard memorize)\b", n)
            question_like = re.match(r"^(?:what|why|when|where|who|how|can you|could you|would you|do you|did you|is it|que|cual|cuando|donde|quien|como|puedes|podrias)\b", n)
            if not natural.startswith("/") and not natural.endswith("?") and not other_command and not incidental and not question_like and not requested_language(natural) and n not in ("new chat", "start a new chat", "nueva conversacion", "hello", "hi", "hola", "thanks", "gracias"):
                if pending_scope == "general":
                    return self._edit_shared(message, False)
                return self._save_explicit_memory(message)
        if not natural.startswith("/"):
            requested = requested_language(natural)
            if requested:
                self._language(requested)
                if getattr(self.model,"native_rc",False) is True and n.startswith(("can you ","could you ","puedes ")):
                    # A question about language ability still merits a real reply.
                    return super().respond(message)
                return self._record("language","ok","Explicit conversational language request.",
                    self.say("Of course. Let's speak English.","Claro. Hablemos en español."))
            detected=conversational_language(message,self.language)
            if detected!=self.language:
                self._language(detected)
        # Polite requests are consent to save an identified statement, not consent
        # to retain every conversation. A bare request asks for the content.
        polite = re.fullmatch(
            r"(?:can you|could you|would you|please|pls|puedes|podrias|podrías|por favor|porfa)\s+(?:please\s+)?"
            r"(hard memorize|hard-memorize|memorize|remember|save to memory|memorizar|recordar|guardar en tu memoria)"
            r"(?:\s+(?:this|esto))?(?:\s+(?:for next time|for future chats|para la proxima|para la próxima))?\s*[?!.]*",
            natural, re.I)
        implied = n in ("keep this in mind for next time", "keep this in mind for future chats",
                        "don't forget this", "dont forget this", "hard memorize this",
                        "hard-memorize this", "ten esto presente para la proxima",
                        "no olvides esto", "guardalo para la proxima")
        backward = n in ("remember what i just told you", "save what i just told you",
                         "hard memorize what i just told you", "keep that in mind for next time",
                         "remember that for next time", "save that for future chats",
                         "recuerda lo que te acabo de decir", "guarda lo que te acabo de decir",
                         "ten eso presente para la proxima")
        if backward:
            prior = self.session_turns[-1] if self.session_turns else None
            if prior and prior.get("status") == "operator_statement":
                return self._save_explicit_memory(prior["user"])
            # Ambiguous previous text must not accidentally persist a question,
            # assistant answer, or unrelated conversation.
            self.awaiting_memory = True
            return self.say("Please repeat the exact statement you want me to save.",
                            "Repite el texto exacto que quieres que guarde.")
        if polite or implied:
            self.awaiting_memory = True
            return self.say("Of course. What would you like me to remember in long-term memory?",
                            "Claro. ¿Qué quieres que guarde en mi memoria a largo plazo?")
        explicit = re.fullmatch(
            r"(?:can you |could you |would you |please |pls |i want you to |i'd like you to |"
            r"puedes |podrías |podrias |porfa |por favor |quiero que )?"
            r"(hard[- ]memorize this|hard[- ]memorize that|keep this in mind for next time|"
            r"remember this for next time|remember that|memorize this|don't forget that|dont forget that|"
            r"memorizar esto|recordar que|recuerdes que|memorices esto|guardar esto en tu memoria|ten presente que)"
            r"(?:\s*[:,]\s*|\s+)(.+)", natural, re.I)
        if explicit and not natural.endswith("?"):
            return self._save_explicit_memory(explicit[2])
        trailing = re.fullmatch(
            r"(.+?)(?:[,.;]\s*|\s+)(?:please remember (?:that|this)|remember (?:that|this) for next time|"
            r"save (?:that|this) for future chats|(?:please )?commit (?:this|that|it) to (?:your )?memory|"
            r"recu[eé]rdalo para la pr[oó]xima|gu[aá]rdalo en tu memoria|guarda (?:esto|eso) en (?:tu )?memoria)[.!]?",
            natural, re.I)
        if trailing and not trailing[1].lstrip().startswith(("/", '"', '“')) and "?" not in trailing[1]:
            statement=trailing[1].strip().rstrip(" ,.;")
            # Reject quoted, hypothetical or negated save requests, even if ASR omits punctuation.
            if not re.search(r"\b(?:don't|dont|do not|never|not to|if i say|if you say|no (?:guardes|quiero)|nunca)\s*$",statement,re.I):
                self._language(conversational_language(natural,self.language))
                return self._save_explicit_memory(statement)
        if n in ("what did i ask you to remember", "what was the last thing i asked you to remember",
                 "what did you last save", "que te pedi recordar", "que fue lo ultimo que guardaste"):
            self._language(recognized_recall_language(natural))
            row = self.db.execute("SELECT text,id FROM memories ORDER BY id DESC LIMIT 1").fetchone()
            if row:
                self._saved_focus = self.turn_number, row[1], row[0]
            return self._record("memory_recall", "ok" if row else "not_found", "Read latest saved private memory.",
                                (self.say("Your latest saved memory is: ", "Tu último recuerdo guardado es: ") + row[0])
                                if row else self.say("No saved memories in this profile yet.", "Todavía no hay recuerdos guardados en este perfil."))
        recalled_topic = re.fullmatch(
            r"(?:do you remember what i told you about|what did i tell you about|"
            r"what do you remember about|recuerdas lo que te dije sobre|que te dije sobre|"
            r"que recuerdas de)\s+(.+)", n)
        if recalled_topic:
            self._language(recognized_recall_language(natural))
            rows = self.retrieve(recalled_topic[1])
            if len(rows)==1:
                self._saved_focus = self.turn_number, rows[0]["id"], rows[0]["text"]
            if rows:
                return self._record("memory_recall", "ok", "Read matching saved private memory.",
                                    self.say("Here is what you asked me to remember: ", "Esto me pediste recordar: ")
                                    + " / ".join(row["text"] for row in rows))
            # Use user testimony from working memory, never a model's own reply.
            recent = rank_records(recalled_topic[1], self.session_turns, "user", limit=3)
            if recent:
                return self._record("working_memory", "ok", "Read matching current-session user statements.",
                                    self.say("Earlier in this chat you said: ", "Antes en esta conversación dijiste: ")
                                    + " / ".join(row["user"] for row in recent))
            return self._record("memory_recall", "not_found", "No matching private saved or session record.",
                                self.say("I don't have a matching memory in this profile.", "No tengo un recuerdo correspondiente en este perfil."))
        # Punctuation after "this" is optional; preserve the original text.
        match = re.fullmatch(
            r"(?:please\s+)?(memorize this|remember this|save this to memory|never forget this|memoriza esto|recuerda esto|guarda esto en tu memoria|no olvides esto)(?:[\s,:.!-]+([\s\S]*))?",
            natural, re.I)
        if match:
            self._language("es" if normalize(match[1]).startswith(("memoriza","recuerda","guarda","no olvides")) else "en")
            value = (match[2] or "").strip()
            if value:
                return self._save_explicit_memory(value)
            self.awaiting_memory = True
            return self.say("Of course. What would you like me to remember?",
                            "Claro. ¿Qué quieres que recuerde?")
        if n in ("show my memories", "show me your memories", "show saved memories", "muestra tus recuerdos"):
            return super().respond("/memory")
        if n in ("new chat", "start a new chat", "nueva conversacion"):
            return super().respond("/newchat")
        match = re.fullmatch(r"(remember for everyone that|recuerda para todos que|forget shared memory|olvida el recuerdo compartido)\s+(.+)", natural, re.I)
        if match and not natural.endswith("?"):
            action = memory_key(match[1])
            self._language("es" if action.startswith(("recuerda", "olvida")) else "en")
            value = match[2].strip().strip('"“”')
            return self._edit_shared(value, action.startswith(("forget", "olvida")))
        if n in ("show shared memories", "show general memory", "show general memories", "muestra los recuerdos compartidos", "muestra la memoria general"):
            rows = self.shared.records(None) if self.shared else []
            return "\n".join(row["original_statement"] for row in rows) or self.say(
                "There are no shared memories yet.", "Todavía no hay recuerdos compartidos.")
        match = re.fullmatch(r"(what do we know about|que sabemos de) (.+)", n)
        if match:
            rows = self.shared.search(match[2]) if self.shared else []
            return "\n".join(row["text"] for row in rows) or self.say(
                "I couldn't find shared information on that topic.", "No encontré información compartida sobre ese tema.")
        match = re.fullmatch(r'(replace the memory|reemplaza el recuerdo) ["“](.+?)["”] (with|por) ["“](.+?)["”][.!]?', natural, re.I)
        if match:
            self._language("es" if match[1].casefold().startswith("reemplaza") else "en")
            return self._edit_memory(match[2], match[4])
        match = re.fullmatch(r'(forget that|olvida que)\s+(.+?)[.!]?', natural, re.I)
        if match and not natural.endswith("?"):
            self._language("es" if match[1].casefold().startswith("olvida") else "en")
            return self._edit_memory(match[2])
        recalled = self._origin_recall(n)
        if recalled is not None:
            return recalled
        cmd, _, value = message.partition(" ")
        cmd, value = cmd.casefold(), value.strip()
        if n in ("what can you do", "what are your capabilities", "que puedes hacer", "cuales son tus capacidades"):
            self._language("es" if t.startswith(("que", "cuales")) else "en")
            reply=self.say("I can store explicit memories, learn taught facts and calculate in English and Spanish.",
                           "Puedo guardar recuerdos explícitos, aprender datos enseñados y calcular en inglés y español.")
            if self.model is not None:
                reply+=" "+self.say("My local model supports open conversation.","Mi modelo local permite conversar.")
            reply+=" "+self.say("Local model status: ","Estado del modelo local: ")+self.awareness.model_status+"."
            if self.awareness.host is not None:
                reply+=" "+self.say("I can read my device clock, hardware and battery when available, and selected local text files.",
                                    "Puedo leer el reloj, el equipo y la batería cuando estén disponibles, y archivos de texto seleccionados.")
            if self.awareness.visual_interface.get("avatar_available"):
                reply+=" "+self.say("I have an illustrated avatar and can inspect its animation metadata.",
                                    "Tengo un avatar ilustrado y puedo consultar sus datos de animación.")
            return self._record("capabilities","verified_rule","Read configured runtime capabilities.",reply)
        if t in ("are you conscious", "are you self aware", "eres consciente", "tienes conciencia"):
            self._language("es" if t.startswith(("eres", "tienes")) else "en")
            return self.say("I can inspect my programmed state, capabilities and recorded outcomes. That is functional self-monitoring, not evidence of subjective consciousness.",
                "Puedo inspeccionar mi estado, capacidades y resultados registrados. Es una supervisión funcional, no una prueba de conciencia subjetiva.")
        if t in ("/es", "/en"):
            self._language(t[1:])
            return self._record("language", "ok", "Explicit language selection.",
                                self.say("Let's speak English.", "Hablemos en español."))
        if re.match(r"^(hola|buenos dias|buenas tardes|quien eres|como estas|que quieres aprender|cuanto es|calcula|que sabes de|aprende que|recuerda que|ayudame a planificar)\b", t):
            self._language("es")
        elif re.match(r"^(hello|hi|hey|good morning|who are you|how are you|what do you want to learn|what is|calculate|what do you know about|learn that|remember that|help me plan)\b", t):
            self._language("en")
        if (t in ("hello", "hi", "hey", "good morning", "hola", "buenos dias", "buenas tardes")
                and not getattr(self.model, "ordinary_prompt", False)):
            return self._record("greeting", "ok", "Recognized bilingual greeting.",
                self.say("Hello! I'm Mia. What could we explore or learn together?",
                         "¡Hola! Soy Mia. ¿Qué podemos explorar o aprender juntos?"))
        if t in ("who are you", "quien eres", "what is mia", "que es mia"):
            return self._record("identity", "ok", "Read identity and capability boundaries.",
                self.say("I'm Mia, Metacognitive Intelligent Architecture. I'm designed to be curious, learn from feedback and recognize my limits. My memory and reasoning are part of my architecture.",
                         "Soy Mia, una arquitectura inteligente metacognitiva. Estoy diseñada para aprender, explorar y reconocer mis límites. Mi memoria y mi razonamiento forman parte de mi arquitectura."))
        # Wellbeing questions use the existing conversational model. A
        # request for learning objectives remains a local state inspection.
        if t in ("what do you want to learn", "que quieres aprender", "/curiosity"):
            gaps = self._count("gaps")
            return self._record("curiosity", "ok", "Read designed learning objective and gap categories.",
                self.say(f"My learning objective is to improve my knowledge and reasoning. I have {gaps} tracked gap categories. We can study a new topic or run /study.",
                         f"Mi objetivo es mejorar mi conocimiento y razonamiento. Tengo {gaps} categorías de dudas. Podemos aprender un tema o usar /study."))
        if cmd in ("/learn", "/correct"):
            return self._teach(value, cmd == "/correct")
        match = re.match(r"^(learn that|aprende que)\s+(.+)$", message, re.I)
        if match:
            return self._teach(match[2])
        match = re.match(r"^(remember that|recuerda que)\s+(.+)$", natural, re.I)
        if match and not natural.endswith("?"):
            self._language("es" if match[1].casefold() == "recuerda que" else "en")
            return self._save_explicit_memory(match[2])
        fact = preference(natural, is_query=True)
        if fact:
            self._language(recognized_recall_language(natural))
            return self._recall_preference(fact)
        fact = preference(natural)
        if fact and not natural.endswith("?"):
            if fact.subject.startswith("person:"):
                self.referent = fact.subject, self.turn_number
            reply = self.say("I’ll keep that in mind for this conversation.",
                             "Lo tendré presente en esta conversación.")
            self.remember_turn(natural, reply, status="operator_statement")
            return self._record("working_memory", "ok", "Temporary user statement.", reply)
        if cmd == "/ask":
            return self._ask(value)
        match = re.fullmatch(r"^[¿]?(what do you know about|qu[eé] sabes de)\s+(.+?)[?]?", natural, re.I)
        if match:
            topic = match[2].strip()
            self._language("es" if match[1].casefold().startswith("qu") else "en")
            if not self.db.execute("SELECT 1 FROM knowledge WHERE topic=?", (normalize(topic),)).fetchone():
                subject = possessive_subject(topic)
                saved = [row for row in self.retrieve(topic, limit=1000)
                         if subject is None or possessive_subject(row["text"]) in (None, subject)][:5]
                if saved:
                    reply = self.say("Here’s what you asked me to remember: ", "Esto es lo que me pediste recordar: ")
                    reply += " / ".join("“" + row["text"] + "”" for row in saved)
                    return self._record("memory_recall", "ok", "Quoted saved records in the active profile.", reply)
            return self._ask(topic)
        if cmd == "/knowledge":
            return self._record("knowledge_list", "ok", "List operator-taught information.",
                json.dumps(self._rows("SELECT label,fact,source,updated FROM knowledge ORDER BY topic"), ensure_ascii=False, indent=2))
        if cmd == "/forgetknowledge":
            changed = self.db.execute("DELETE FROM knowledge WHERE topic=?", (normalize(value),)).rowcount
            if changed:
                self.clear_context()
            return self._record("forgetknowledge", "ok" if changed else "not_found", "Explicit deletion.",
                self.say("Deleted." if changed else "No matching lesson.", "Eliminado." if changed else "No hay lección."))
        if cmd == "/autostudy":
            if value not in ("on", "off"):
                return self.say("Use /autostudy on or off.", "Usa /autostudy on u off.")
            self.db.execute("INSERT INTO cognition_meta VALUES(?,?) ON CONFLICT(key) "
                            "DO UPDATE SET value=excluded.value", ("autostudy", value))
            return self._record("autostudy", "ok", "Explicit automatic practice setting.", value)
        if cmd == "/study":
            return self._practice()
        if cmd in ("/order", "/ordenar"):
            if cmd == "/ordenar":
                self._language("es")
            try:
                steps = order_tasks(value)
            except ValueError:
                self._skill("dependency_reasoning", False)
                return self._record("dependency_reasoning", "unsupported", "Invalid, missing or circular prerequisites.",
                    self.say("I cannot resolve those prerequisites. Check for missing or circular tasks.", "No puedo resolver esos requisitos. Comprueba si faltan tareas o hay ciclos."))
            self._skill("dependency_reasoning", True)
            return self._record("dependency_reasoning", "verified_rule", "Computed a valid topological ordering.",
                self.say("A valid order is: ", "Un orden válido es: ") + " → ".join(steps))
        if cmd == "/calculate":
            return self._math(value)
        match = re.match(r"^(?:/plan\s+|help me plan\s+|ay[uú]dame a planificar\s+)(.+)$", message, re.I)
        if match:
            goal = match[1]
            return self._record("plan", "template", "Provided bounded planning scaffold; no external action.",
                self.say(f"Let's plan: {goal}\n1. Define success and constraints.\n2. Break the goal into small tasks.\n3. Start with the prerequisite.\n4. Check the result and revise. What resources or deadline do you have?",
                         f"Planifiquemos: {goal}\n1. Define el éxito y las limitaciones.\n2. Divide la meta en tareas.\n3. Empieza por el requisito previo.\n4. Revisa el resultado. ¿Qué recursos o plazo tienes?"))
        if cmd == "/chat":
            if not value or value.startswith("/"):
                return self.say("Use /chat followed by a natural-language question.", "Usa /chat seguido de una pregunta.")
            request=attribution_request(value) or plan_question(value) or plan_evidence(value, self.session_turns)
            language = request["language"] if request else conversational_language(value, self.language)
            if language != self.language:
                self._language(language)
            return super().respond(value)
        if cmd == "/help":
            return super().respond(message) + "\n/en /es /learn TOPIC = FACT /correct TOPIC = FACT /ask TOPIC /knowledge /forgetknowledge TOPIC /calculate EXPRESSION /order TASKS /ordenar TAREAS /plan GOAL /curiosity /study /autostudy on|off /chat QUESTION /device /environment /resources /calendar /location CITY /location clear"
        if not cmd.startswith("/"):
            language = conversational_language(message, self.language)
            physics = qualitative_physics(message, language)
            if physics is not None:
                self._language(language)
                return self._record("physics", "verified_rule", "Applied a bounded qualitative physics rule.", physics)
        if not cmd.startswith("/") and self.model is None:
            self._gap("open_conversation")
            return self._record("conversation", "limited", "No model; record generic gap only.",
                self.say("I'm not sure how to answer that yet. Could you teach me, or configure a local language model?",
                         "Todavía no sé cómo responder. ¿Puedes enseñarme o configurar un modelo de lenguaje local?"))
        return super().respond(message)

if __name__ == "__main__":
    main(CognitiveMind)
