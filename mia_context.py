"""Bounded, local context retrieval for MIA. No model or external dependencies."""
import json
import re
import unicodedata
from collections import Counter
from heapq import nlargest
from math import log
from mia_memory import interpret_fact, preference, memory_key

RECENT_TURNS = 3
SESSION_LIMIT = 24
CONTEXT_BYTES = 10000
STOP = set(("a an the and or is are was were be of in on to for from with about me my you your "
            "i it its this that these those what which who how why can could would should do does "
            "did tell explain please say know remember "
            "el la los las un una unos unas y o es son era de del en al para por con sobre "
            "yo mi mis tu tus usted su sus que cual quien como cuando donde porque puedes "
            "dime explica porfavor saber recuerdo").split())
# Small explicit bilingual vocabulary, not a translation model.
ALIASES = {}
for group in (
    "color colour colores", "red rojo roja", "blue azul", "green verde", "purple morado morada violeta",
    "name nombre", "goal goals meta metas objetivo objetivos", "project projects proyecto proyectos",
    "creator creators create created creation origin origins developer developers developed programmer programmers programmed creador creadores creadora creadoras creado creada creacion origen origenes desarrollador desarrolladores programador programadores programado programada",
    "language languages idioma idiomas lengua lenguas", "memory memories memoria memorias recuerdo recuerdos",
    "learn learning aprender aprendizaje", "study studying estudiar estudio",
    "book books libro libros", "music musica", "dog dogs perro perros", "cat cats gato gatos",
    "food comida", "favorite favourite favorito favorita preferido preferida",
    "coffee cafe", "tea te", "drink beverage drinks beverages bebida bebidas",
    "code codigo", "garden gardens jardin jardineria gardening", "flower flowers flor flores",
    "appointment cita", "meeting reunion", "schedule horario", "time tiempo", "day dia",
    "backpack mochila", "keys llaves", "wallet cartera", "charger cargador",
    "umbrella paraguas", "notebook cuaderno", "glasses lentes gafas", "number numero", "city ciudad", "work trabajo", "exercise ejercicio",
    "math mathematics matematica matematicas", "reasoning razonamiento",
    "plan planning planificar planificacion", "practice practica practicar",
):
    words = group.split()
    ALIASES.update({word: words[0] for word in words})

def terms(text):
    text = "".join(c for c in unicodedata.normalize("NFKD", str(text).casefold())
                   if not unicodedata.combining(c))
    return {ALIASES.get(w, w) for w in re.findall(r"\w+", text)
            if w not in STOP and len(w) > 1}

# A recent speaker report can establish what was said, never that the
# assistant saw an object or knows its present whereabouts.
_PLACEMENT = re.compile(
    r"(?:(?:i (?:left|put|placed|stored) (?:my|the))|(?:dej[eé]|puse|guard[eé]) (?:mi|mis|el|la|los|las)) "
    r"(?P<item>[\w '-]{1,55}?) (?:in|inside|at|on|under|by|near|behind|en|sobre|debajo de|junto a|detrás de) "
    r"[\w '’-]{1,95}[.!]?", re.I)
_FIND_REPORT = re.compile(
    r"(?P<en>where did i (?:put|leave|place|store) (?:my|the)) (?P<item>[\w '-]{1,55})|"
    r"donde (?:deje|puse|guarde) (?:mi|mis|el|la|los|las) (?P<obj>[\w '-]{1,55})")


def placement_item(text):
    match = _PLACEMENT.fullmatch(text.strip())
    if match and not re.search(r"\b(?:but|or|and|not|if|pero|o|y|no|si)\b", text, re.I):
        return match["item"]


def placement_report(question, turns):
    """A direct follow-up only. Intervening corrections invalidate the match."""
    query = _FIND_REPORT.fullmatch(question)
    if not query or not turns:
        return None
    source = turns[-1]["user"]
    item = placement_item(source)
    asked = terms(query["item"] or query["obj"])
    if item and asked and asked <= terms(item):
        return ("en" if query["en"] else "es"), source


def possessive_subject(text):
    """Recognize an explicit possessive at the start of a saved statement."""
    match = re.match(r"\s*(my|mi|mis|your|tu|tus|mia['’]s)\b", text.casefold())
    if match:
        return "operator" if match[1] in {"my", "mi", "mis"} else "mia"

_ADVICE_OPENING = re.compile(
    r"^\s*¿?(?:do you have (?:any |some )?(?:tips|advice|suggestions|ideas) (?:on|for|about)|"
    r"tienes (?:algun(?:a|os|as)? )?(?:consejos?|sugerencias?|ideas?) (?:para|sobre))\s+")


def question_subject(text):
    """Resolve who a preference or factual question is asking about."""
    # Do not apply the subject of the first clause to a multi-question turn.
    # A leading inverted Spanish question mark is not a clause boundary.
    question = text.split("?", 1)[0]
    rest = text.partition("?")[2].strip()
    if rest and not re.fullmatch(
            r"(?:if (?:it is|it's) unknown, say you don't know|(?:reply|respond|answer) in (?:english|spanish)|"
            r"(?:responde|contesta) en (?:ingl[eé]s|espa[nñ]ol)|"
            r"(?:reply|respond|answer) (?:only )?with (?:a |an )?JSON object[^?¿]*)[.!]?",rest,re.I):
        return None
    fact = preference(question, is_query=True)
    if fact:
        return fact.subject
    query = "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                    if not unicodedata.combining(c))
    # "Do you have any advice on ..." is an invitation to help. It
    # supplies no ownership evidence and must not hide user statements.
    query = _ADVICE_OPENING.sub("", query)
    operator = bool(re.search(r"\b(?:do i (?:like|prefer|drink|own|have)|my favou?rite|mi \w+ favorit[oa]|mis preferencias)\b", query))
    mia = bool(re.search(r"\b(?:do you (?:like|prefer|drink|own|have)|your favou?rite|tu \w+ favorit[oa]|tus preferencias)\b", query))
    # A broad multi-part question is not a single-subject filter. Retain
    # both sets of evidence for the normal model route.
    if operator and mia or re.search(r"\b(?:and (?:yours|mine|what|which)|y (?:el tuyo|el mio|que|cual))\b",query):
        return None
    if operator:
        return "operator"
    if mia:
        return "mia"


# A whole-question grounding route, not a general intent classifier.
# Keep mixed questions, format transformations, hypotheticals and open-ended
# dialogue on the ordinary neural path. Explicit /chat still invokes the model.
def grounding_request(message):
    clean = message.strip()
    # A conditional instruction for missing evidence is not a second subject.
    clean = re.sub(r"\?\s*If (?:it is|it's) unknown, say you don't know[.!]?$", "?", clean, flags=re.I)
    fact = preference(clean, is_query=True)
    if fact and fact.subject != "third_party":
        return fact.subject, fact.relation
    n = unicodedata.normalize("NFKD", clean.casefold())
    n = "".join(c for c in n if not unicodedata.combining(c)).strip(" ¿?¡!.")
    if re.fullmatch(
            r"(?:who (?:created|made|developed|programmed) you|who (?:is|are) your (?:creator|creators|developer|developers|programmer|programmers)|"
            r"tell me about your origins?(?: and (?:creators|developers|programmers))?|"
            r"what (?:do you know about|is) your (?:origin|origins|creation|creator)|"
            r"quien te (?:creo|programo|desarrollo)|quienes son tus creadores|que sabes de tus creadores|"
            r"cual es tu origen|quien colaboro en tu creacion)", n):
        return "mia", "created_by"
    return None


def localize_preference(relation, value, language):
    if relation != "favorite_color":
        return value
    colors = {"blue":"azul","green":"verde","red":"rojo","yellow":"amarillo","black":"negro",
              "white":"blanco","purple":"morado","orange":"naranja","pink":"rosado",
              "gray":"gris","brown":"marrón"}
    localized = colors if language == "es" else {memory_key(v):k for k,v in colors.items()}
    return localized.get(memory_key(value), value)


def scoped_grounding(request, records, language, *, origin=None, turns=()):
    """Resolve exact subject and relation; preserve conflicts, missing and provenance.

    Records are read from the active profile and explicitly shared store, not
    inferred from lexical matches or prior assistant output. Values are data.
    """
    subject, relation = request
    matches = [row for row in records if row["subject"] == subject and row["relationship"] == relation]
    result = {"subject":subject,"relation":relation,"status":"missing","facts":[]}
    if relation == "created_by":
        if origin:
            result["project_history"] = origin
        # Canonical history and testimony complement one another; never
        # replace names with generic project roles.
        for row in matches[:5]:
            result["facts"].append({"value":row["value"],"actor":row["actor"],
                                    "scope":row["scope"],"provenance":row["provenance"],
                                    "verification":"operator_testimony"})
        # Different reported accounts are not proof of a contradiction:
        # several people may have collaborated. Preserve all bounded testimony
        # and let the reply distinguish it from canonical software history.
        result["status"] = ("multiple_accounts" if len({(row["actor"],memory_key(row["value"])) for row in matches}) > 1
                            else "saved" if matches else "history_only")
        return result
    # A clear current-session user assertion may answer an ordinary recall
    # question if no saved evidence exists. Never use the model's old reply.
    session_only = not matches
    if session_only:
        for turn in reversed(turns):
            prior = preference(turn["user"])
            if prior and (prior.subject,prior.relation)==request:
                matches.append({"value":prior.value,"scope":"session","provenance":"current_session_user_statement"})
    # An explicitly saved negative or compound statement is not necessarily
    # an affirmative favorite. Preserve it as testimony, not a guessed value.
    values = {}
    for row in matches:
        value = row["value"]
        key = memory_key(value)
        values.setdefault(key, {"value":localize_preference(relation,value,language),
                                 "scope":row["scope"],"provenance":row["provenance"],
                                 "verification":"operator_testimony"})
    if len(values) > 1:
        result["status"] = "conflict"
        # Bounded evidence for conflict, not an arbitrary winner.
        result["facts"] = list(values.values())[:5]
    elif values:
        result["facts"] = list(values.values())
        value = next(iter(values))
        result["status"] = ("ambiguous" if re.search(r"\b(?:not|never|no|nunca|except|unless|pero|but)\b",value)
                            or re.search(r"[?;\r\n]",value) else "session" if session_only else "saved")
    return result


def memory_subject(text):
    fact = interpret_fact(text)
    if fact.subject != "unspecified":
        return fact.subject
    subject = possessive_subject(text)
    if subject:
        return subject
    statement = text.casefold().strip()
    if re.match(r"i (?:prefer|like|enjoy|own|live|work|have)\b", statement):
        return "operator"
    if re.match(r"(?:you were|fuiste)\b", statement):
        return "mia"

def model_memories(records):
    """Remove viewpoint-dependent possessives on the actual model boundary."""
    result = []
    for record in records:
        text = record["text"]
        subject = memory_subject(text)
        fact = interpret_fact(text)
        if fact.actor == "speaker":
            text = "The active profile’s speaker identified themself as a creator of MIA."
        elif fact.relation=="created_by" and fact.actor=="named":
            text = "Operator-reported creator of MIA: "+fact.value
        elif fact.relation=="birthday":
            text = ("Operator's reported birthday: " if fact.subject=="operator" else "MIA's reported fictional birthday: ")+fact.value
        elif fact.relation=="personal_name" and fact.subject=="operator":
            text = "Operator's reported name: "+fact.value
        elif fact.relation.startswith("favorite_") and fact.subject != "third_party":
            # Make the actor explicit even inside the prose, not just metadata.
            # The model must not interpret an unlabeled favorite as its own.
            label = ("The operator" if fact.subject == "operator" else
                     "MIA (the assistant)" if fact.subject == "mia" else
                     fact.subject.removeprefix("person:"))
            text = f"{label}'s saved {fact.relation.replace('_', ' ')}: {fact.value}"
        elif possessive_subject(text):
            text = re.sub(r"^\s*(?:my|mi|mis|your|tu|tus|mia['’]s)\s+", "", text, flags=re.I)
        result.append({**record, "text":text, "subject":subject or "unspecified", "source_speaker":"operator"})
    return result

def rank_records(query, rows, primary, secondary=None, limit=5):
    """Rank lexical/alias overlap; rare terms count more than common terms."""
    query_terms = terms(query)
    if not query_terms:
        return []
    corpus = [(row, terms(row.get(primary, "")),
               terms(row.get(secondary, "")) if secondary else set()) for row in rows]
    frequencies = Counter(t for _, p, s in corpus for t in p | s)
    weights = {term:1 + log((len(corpus) + 1) / (frequencies[term] + 1)) for term in query_terms}
    def weight(term):
        return weights[term]
    scored = []
    for index, (row, p, s) in enumerate(corpus):
        score = 3 * sum(weight(t) for t in p & query_terms)
        score += sum(weight(t) for t in (s - p) & query_terms)
        if score:
            scored.append((score, -index, row))
    if limit<=0:
        return []
    return [row for _, _, row in nlargest(limit, scored, key=lambda item:(item[0],item[1]))]

def fit_context(context, budget=CONTEXT_BYTES):
    """Keep trusted configuration and fit complete records, not cut JSON strings."""
    lists = ("recent_session_turns", "relevant_memories", "shared_memories", "knowledge",
             "recalled_session_turns", "active_goals", "recent_feedback", "skills")
    out = {key: value for key, value in context.items() if key not in lists}
    for key in lists:
        if key in context:
            out[key] = []
    # Reserve a place for different kinds of evidence, then fill in round-robin order.
    buckets = {key: list(context.get(key, [])) for key in lists if key in context}
    # JSON uses a two-byte separator between list elements. Account for each
    # item exactly once instead of serializing the entire prompt on every attempt.
    used = len(json.dumps(out, ensure_ascii=False).encode("utf-8"))
    while any(buckets.values()):
        for key, remaining in buckets.items():
            if not remaining:
                continue
            item = remaining.pop(0)
            added = len(json.dumps(item, ensure_ascii=False).encode("utf-8")) + (2 if out[key] else 0)
            if used + added <= budget:
                out[key].append(item)
                used += added
    return out

def session_context(message, turns):
    recent = turns[-RECENT_TURNS:]
    earlier = list(reversed(turns[:-RECENT_TURNS]))
    recalled = rank_records(message, earlier, "user", limit=4)
    # Earlier assistant answers are not evidence; retain only the user's original text.
    return {"recent_session_turns": [dict(t) for t in recent],
            "recalled_session_turns": [{"user": t["user"]} for t in recalled]}

# Experimental projection for an explicit, fresh, self-contained explanatory
# request. Do not infer that arbitrary dialogue is independent of saved facts.
# The default path below retains every nonempty evidence record and unknown key.
_SCOPED_LISTS = ("recent_session_turns", "recalled_session_turns", "relevant_memories",
                 "shared_memories", "knowledge", "active_goals", "recent_feedback", "skills")
_SCOPED_DEPENDENCY = re.compile(
    r"\b(?:i|me|my|mine|we|us|our|ours|you|your|yours|he|his|she|her|they|their|"
    r"it|its|this|that|these|those|here|there|previous|earlier|again|remember|saved|"
    r"today|tonight|tomorrow|yesterday|current|now|recent|local|nearby|mia|"
    r"memory|memories|profile|identity|device|birthday|name|creator|location|"
    r"yo|me|mi|mis|mio|mia|nos|nuestro|nuestra|tu|tus|tuyo|tuya|usted|ustedes|"
    r"el|ella|ellos|ellas|su|sus|suyo|suya|esto|eso|este|esta|ese|esa|aqui|alli|"
    r"anterior|antes|otra vez|recuerda|guardado|hoy|ayer|manana|actual|ahora|"
    r"memoria|recuerdo|perfil|identidad|dispositivo|cumpleanos|nombre|creador|ubicacion)\b",
    re.I)
# Only an explicit request to exclude personal/device context authorizes
# dropping observed state. Absence of dependency words is not evidence of
# independence: elliptical questions ("Explain why battery is low") may
# refer to the active device or speaker even in a fresh chat.
_PUBLIC_ONLY_PREFIX = re.compile(
    r"(?:for general knowledge only|without personal or device context|"
    r"solo como conocimiento general|sin contexto personal ni del dispositivo),\s*", re.I)
_EXPLANATION = re.compile(
    r"(?:in english,\s*|in spanish,\s*|en ingles,\s*|en espanol,\s*)?"
    r"(?:explain (?:why|how|what)\s+|explica (?:por que|como|que)\s+)"
    r"[^?!.;:\r\n]{8,240}[.!]?", re.I)

_STANDALONE_QUESTION = re.compile(
    r"(?:why (?:do|does|would) |how (?:do|does|can) |what is (?:a|an|the) |"
    r"por que |como funciona |que (?:puedo|se puede) )"
    r"[^?!.;:\r\n]{12,200}[?]?", re.I)
_TURN_DEPENDENCY = re.compile(
    r"\b(?:i|me|my|mine|you|your|it|they|our|that|this|these|those|here|there|today|tomorrow|now|"
    r"before|again|afterward|mia|profile|saved|remember|clock|date|birthday|device|battery|local|"
    r"yo|mi|mis|tu|tus|usted|esto|eso|ese|esa|aqui|alli|hoy|ayer|manana|ahora|"
    r"anterior|perfil|guardado|reloj|fecha|cumpleanos|dispositivo|bateria)\b", re.I)

_GREETING = (r"(?:(?:hi|hey|hello)(?: there)?|(?:good )?(?:morning|afternoon|evening)|"
             r"hola|epa|(?:muy )?buenos dias|(?:muy )?buenas(?: tardes| noches)?)(?: mia)?")
# Restrict day words to complete social questions. A date lookup or
# second task must keep its normal local evidence and routing.
_SOCIAL_CHECK_IN = re.compile(
    rf"(?:{_GREETING} ){{0,2}}(?:"
    r"how (?:are you(?: doing| feeling| holding up)?|are things(?: going)?|do you feel|"
    r"(?:is|s) (?:it going|everything(?: going)?|your day(?: going)?))"
    r"(?: over there| today| this (?:morning|afternoon|evening))?|what (?:is|s) up|"
    r"(?:como (?:estas|te va|te sientes|va todo|andas)|que tal(?: (?:va )?todo)?)"
    r"(?: hoy| por (?:ahi|alla))?|que mas|que tal tu dia|como te fue hoy)", re.I)
_MESSAGE_CHECK_IN = re.compile(
    rf"(?:{_GREETING} )?(?:mia )?(?:can you hear me|are you there|did you get my message|"
    r"me (?:escuchas|oyes)|estas ahi|te llego mi mensaje)", re.I)
_SITUATION_ADVICE = re.compile(
    r"(?:i (?:have|want|need|am)|tengo|quiero|necesito) [^.!?;]{8,120}[.!]\s+"
    r"(?:give me|suggest|what (?:should|can) i|dame|sugiere|que (?:puedo|debo)) [^.!?;]{8,140}[.!?]?", re.I)
_GIVEN_SCENARIO = re.compile(
    r"(?:a|an|one|two|three|four|un|una|uno|dos|tres|cuatro) [^.!?;]{14,210}[.!]\s+"
    r"(?:[^.!?;]{8,150}[.!]\s+){0,2}"
    r"(?:how (?:much|many|does|would)|what (?:would|is|can)|if|si|cuanto|cuanta|cuantas|cuantos|que) "
    r"[^.!?;]{8,210}[?]", re.I)
_CONTEXT_REFERENCE = re.compile(
    r"\b(?:saved|last|previous|earlier|remember|again|memory|profile|battery|device|file|calendar|"
    r"stored|birthday|recogniz\w*|name|mia|you told|you know|we discussed|"
    r"guard\w*|anterior|de antes|recuer\w*|memoria|perfil|bateria|equipo|dispositivo|archivo|"
    r"calendario|cumpleanos|reconoc\w*|nombre|me dijiste|hablamos)\b", re.I)


def everyday_check_in(message):
    """Recognize complete social and delivery check-ins without a second task."""
    if len(message) > 100:
        return None
    text = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                   if not unicodedata.combining(c))
    if not re.fullmatch(r"[a-z\s¿?¡!.,'’]+", text):
        return None
    text = " ".join(re.findall(r"[a-z]+", text)).removeprefix("mia ").removesuffix(" mia")
    # Interpret the entire short utterance, never edit the transcript.
    # Only collapse adjacent function words of the closed greeting grammar.
    text = re.sub(r"\b(hi|hey|hola|how|como|are|you|estas|que|tal)(?: \1)+\b", r"\1", text)
    text = re.sub(r"^(?:(?:um+|uh+|eh+|ah+|erm+) ){1,3}", "", text)
    if text.startswith(("i how ", "aye how ", "helo how ", "hii how ")):
        text = text.split(" ", 1)[1]
    if re.fullmatch(r"(?:(?:hola|epa) )?muy buen(?:os dias|as tardes|as noches)",text):
        return "social_check_in"
    if _MESSAGE_CHECK_IN.fullmatch(text):
        return "message_check_in"
    if re.fullmatch(rf"(?:{_GREETING} )?(?:are you ready to (?:talk|chat)|"
                    r"estas lista para (?:hablar|charlar))", text):
        return "social_check_in"
    if re.fullmatch(rf"{_GREETING} are you ready", text):
        return "social_check_in"
    if re.fullmatch(_GREETING, text) or _SOCIAL_CHECK_IN.fullmatch(text):
        return "social_check_in"
    return None


def situation_advice(message):
    text = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                   if not unicodedata.combining(c)).strip()
    return _SITUATION_ADVICE.fullmatch(text) is not None


def standalone_question(message, context, *, allow_local_conditions=False):
    """Admit only fresh, explicit general questions with no supplied evidence."""
    known_background = {"identity", "language", "personality", "self_model", "active_operator_profile", "saved_operator_identity"}
    if any(value for key, value in context.items() if key not in known_background):
        return False
    if any(ch in message for ch in '\"\'“”«»{}[]'):
        return False
    text = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                   if not unicodedata.combining(c)).strip().lstrip("¿")
    public = _PUBLIC_ONLY_PREFIX.match(text)
    if public:
        prompt = text[public.end():]
        return bool(_EXPLANATION.fullmatch(prompt) and not _SCOPED_DEPENDENCY.search(prompt))
    if _STANDALONE_QUESTION.fullmatch(text) and not _TURN_DEPENDENCY.search(text):
        return True
    if not allow_local_conditions:
        return False
    if not _CONTEXT_REFERENCE.search(text) and (
            _SITUATION_ADVICE.fullmatch(text) or _GIVEN_SCENARIO.fullmatch(text.replace("¿", ""))):
        return True
    # After an independently named topic, a condition may use first person
    # and refer back to that topic within the same sentence.
    clauses = re.fullmatch(r"(.+?) (?:when|if|cuando|si) ([^?!.;:\r\n]{8,105})[?]?", text)
    return bool(clauses and _STANDALONE_QUESTION.fullmatch(clauses[1])
                and not _TURN_DEPENDENCY.search(clauses[1])
                and not _FOLLOWUP_PRIVATE.search(clauses[2])
                and all(word[0] in ("i", "it", "yo", "eso") for word in _TURN_DEPENDENCY.finditer(clauses[2])))


_FOLLOWUP = re.compile(
    r"(?:what if |how (?:would|could) |would |what about |which (?:one|part) |"
    r"y (?:si |por que |como |que )|si [^?!.;:]+, (?:cual|que|como) )"
    r"[^?!.;:\r\n]{8,220}[?]?", re.I)
_PUBLIC_CORRECTION = re.compile(
    r"(?:actually,?\s+(?:assume|suppose)|correction:\s*(?:assume|suppose)|"
    r"(?:en realidad,?\s+|correccion:\s*)(?:supongamos|supon|asume))(?: que)? "
    r"([^?!.;:\r\n]{8,200})[.!?]?", re.I)
_FOLLOWUP_PRIVATE = re.compile(
    r"\b(?:remember|memory|memories|saved|profile|birthday|identity|mia|calendar|holiday|"
    r"yesterday|tomorrow|today|location|appointment|device|battery|earlier|previous|first question|"
    r"recuerd\w*|memoria|perfil|cumpleanos|identidad|calendario|feriado|"
    r"ayer|manana|hoy|ubicacion|cita|dispositivo|bateria|anterior|primera pregunta)\b", re.I)
_SCENARIO_CORRECTION = re.compile(
    r"(?:i meant|en realidad|quise decir|me referia a) [^?!.;:\r\n]{6,125}[.!]\s+"
    r"(?:what changes|how (?:much|many) now|que cambia|cuanto cambia)[?]", re.I)

_TOPIC_CONNECTIVES = frozenset(("if", "then", "still", "se", "si", "al", "es", "ya"))


def _topic_terms(text):
    return terms(text) - _TOPIC_CONNECTIVES


def _public_followup(message, *, allow_local_conditions=False):
    text = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                   if not unicodedata.combining(c)).strip().replace("¿", "")
    if any(ch in message for ch in '"“”«»{}[]') or _FOLLOWUP_PRIVATE.search(text):
        return False
    correction = _PUBLIC_CORRECTION.fullmatch(text)
    return (_FOLLOWUP.fullmatch(text) is not None
            or (allow_local_conditions and _SCENARIO_CORRECTION.fullmatch(text) is not None
                and not _CONTEXT_REFERENCE.search(text))
            or (correction is not None and _TURN_DEPENDENCY.search(correction[1]) is None))


def _public_topics(turns, *, open_topic=False):
    """Find explicit topic starts in complete, unverified public exchanges."""
    topics = []
    for index, turn in enumerate(turns):
        question, reply = turn.get("user", ""), turn.get("mia", "")
        if turn.get("status") != "unverified" or not 0 < len(question) < 1000 or not 0 < len(reply) < 1500:
            return None
        if standalone_question(question, {}, allow_local_conditions=True):
            topics.append(index)
            open_topic = True
        elif not everyday_check_in(question) and not (open_topic and _public_followup(question, allow_local_conditions=True)):
            return None
    return topics


def complete_public_tail(turns):
    # The oldest turns may have been discarded at the session limit. A
    # shortened projection requires positive evidence of the entire session.
    return RECENT_TURNS < len(turns) < SESSION_LIMIT and _public_topics(turns) is not None


def standalone_followup(message, context, *, full_window=False, public_tail=False, allow_local_conditions=False):
    """Carry complete public exchanges without dropping earlier context."""
    recent = context.get("recent_session_turns")
    limit = RECENT_TURNS if full_window or (allow_local_conditions and public_tail) else RECENT_TURNS-1
    if not isinstance(recent, list) or not 1 <= len(recent) <= limit:
        return None
    if any(turn.get("status") != "unverified" or not 0 < len(turn.get("mia", "")) < 1500
           for turn in recent):
        return None
    other = {key: value for key, value in context.items() if key != "recent_session_turns"}
    if allow_local_conditions:
        topics = _public_topics(recent, open_topic=public_tail)
        if topics is None:
            return None
        current_terms = _topic_terms(message)
        recalled = other.get("recalled_session_turns")
        if public_tail and isinstance(recalled, list) and recalled and current_terms:
            # The original recall stays in the complete context. A whole
            # independent public question can ignore older matches caused
            # solely by common connective or reflexive words.
            without_recall = {key: value for key, value in other.items() if key != "recalled_session_turns"}
            if (standalone_question(message, without_recall, allow_local_conditions=True)
                    and all(isinstance(turn, dict) and isinstance(turn.get("user"), str)
                            and not current_terms & _topic_terms(turn["user"]) for turn in recalled)):
                other = without_recall
        if standalone_question(message, other, allow_local_conditions=True):
            # An independently named topic with no matching earlier user
            # terms can start a new prompt. Keep the complete session in
            # memory and keep related public exchanges in this request.
            return recent if not topics or any(current_terms & _topic_terms(turn["user"]) for turn in recent) else []
        # A follow-up must still have its explicit topic in the delivered
        # history. An earlier match, private evidence or a partial topic uses
        # the comprehensive route.
        if (topics and _public_followup(message, allow_local_conditions=True)
                and standalone_question(recent[topics[-1]]["user"], other, allow_local_conditions=True)):
            if len(topics) > 1 or (public_tail and topics[-1] > 0):
                prefix, thread = recent[:topics[-1]], recent[topics[-1]:]
                thread_terms = _topic_terms(" ".join([turn["user"] for turn in thread] + [message]))
                earlier_topics = [recent[i] for i in topics[:-1]]
                # A repeated setting in a subordinate question does not by
                # itself make two explicitly named topics part of one thread.
                # With no earlier topic anchor in this window, keep any overlap.
                if not any(thread_terms & _topic_terms(turn["user"]) for turn in earlier_topics or prefix):
                    return thread
            return recent
        return None
    if not _public_followup(message):
        return None
    if not standalone_question(recent[0].get("user", ""), other):
        return None
    if any(not _public_followup(turn.get("user", "")) for turn in recent[1:]):
        return None
    return recent


def scoped_model_context(message, context):
    """Return a fresh model-bound projection and nonprivate scope label.

    No persistent state is changed or cached. Only the narrow independent
    explanation route omits personal/environmental data; otherwise preserve
    nonempty evidence, current observations, identity and unknown fields.
    """
    out = dict(context)
    self_model = out.get("self_model")
    if isinstance(self_model, dict):
        self_model = dict(self_model)
        # The scoped system instructions contain these exact runtime rules.
        # Do not drop an unknown future source or clock description.
        if self_model.get("clock_source") == "Operating system local clock":
            self_model.pop("clock_source")
        rules = self_model.get("source_rules")
        if rules == [
            "Saved memories are operator-provided testimony. They can describe the operator, MIA, or another subject; resolve pronouns from the original speaker's perspective.",
            "Operator lessons are testimony, not independent verification.",
            "Prior assistant output is unverified unless explicitly labeled verified_rule.",
            "Never infer live microphone, internet, or model status beyond observed runtime facts."
        ]:
            self_model.pop("source_rules")
        out["self_model"] = self_model
    for key in _SCOPED_LISTS:
        if out.get(key) == []:
            out.pop(key)
    folded = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                     if not unicodedata.combining(c)).strip()
    # A fresh chat with no retrieved record is necessary, not sufficient.
    # Require explicit general-only scope; otherwise retain the evidence.
    # Even explicit scope does not override relevant records or dependencies.
    blockers = ("relevant_memories", "shared_memories", "knowledge", "recent_session_turns",
                "recalled_session_turns", "active_goals", "recent_feedback",
                "grounded_recall", "reasoning_evidence", "selected_file")
    public_only = _PUBLIC_ONLY_PREFIX.match(folded)
    request = folded[public_only.end():] if public_only else folded
    independent = (public_only is not None
                   and not any(out.get(k) for k in blockers)
                   and bool(_EXPLANATION.fullmatch(request))
                   and not _SCOPED_DEPENDENCY.search(request)
                   and not any(c in request for c in ('"', "'", "“", "”", "«", "»")))
    if not independent:
        return out, "evidence_retained"
    # Preserve the actual persona and unknown/future data. Exclude known
    # unrelated personal identifiers and dynamic host/clock/animation state.
    out.pop("saved_operator_identity", None)
    out.pop("active_operator_profile", None)
    if isinstance(self_model, dict):
        for key in ("local_time", "calendar", "model_status", "input_mode",
                    "voice_setup_checked", "visual_interface", "project_origin",
                    "animation_snapshot", "last_completed_activity", "host_device",
                    "last_reported_location"):
            self_model.pop(key, None)
    return out, "fresh_explanation"


# These questions can depend on MIA's observed state, calendar, persona or
# private testimony even if keyword retrieval found no matching records.
_LOCAL_SUBJECT = re.compile(
    r"\b(?:mia|you are|you were|you look|are you|do you have|your (?!choice|advice|answer|suggestion|recommendation)|yourself|feelings?|conscious|"
    r"where am i|who am i|how old|birthday|born|name|family|creator|created you|identity|"
    r"remember|saved|told|earlier|yesterday|last time|profile|preferences?|favou?rite|memory|"
    r"my location|our location|your location|here|nearby|weather|time|clock|today|tomorrow|tonight|date|holiday|calendar|"
    r"battery|device|screen|laptop|computer|camera|file|hear|microphone|voice|see me|wearing|"
    r"(?:can|could|will) you read.{0,28}(?:aloud|out loud)|"
    r"training|workout|exercise|animation|goals?|skills?|feedback|recall|offline|online|"
    r"eres|tus?|tienes|sientes|quien soy|donde estoy|cumpleanos|naci\w*|nombres?|familia|"
    r"llamo|llamas|creador\w*|recuerd\w*|guard\w*|dije|dijiste|antes|anterior|perfil|favorit\w*|"
    r"memoria|ubicacion|aqui|cerca|clima|tiempo|hora|reloj|hoy|ayer|manana|fecha|feriado|calendario|"
    r"bateria|pantalla|equipo|dispositivo|archivo|microfono|voz|oyes|escuchas|ejercicio|metas?|habilidades)\b")


_PUBLIC_EXPLANATION = re.compile(
    r"(?:what (?:makes|causes|happens (?:when|if)) |que (?:hace que|provoca|causa|pasa (?:cuando|si)) )"
    r"[^?!.;:\r\n]{12,200}[?]?", re.I)


# Explanations phrased as commands can start a new subject too. Require
# a concrete indefinite noun phrase and exclude referential comparisons.
_PUBLIC_REQUEST = re.compile(
    r"(?:explain why|explica(?:me)? por que) [^?!.;:\r\n]{0,75}\b(?:an?|una?) [a-z]+[^?!.;:\r\n]{4,125}[?.]?")
_RELATIVE_REQUEST = re.compile(
    r"\b(?:first|second|other|one|same|different|former|latter|them|both|"
    r"primer[oa]?|segund[oa]|otr[oa]s?|mism[oa]s?|amb[oa]s|ell[oa]s?|es[ao]s|est[ao]s?)\b")


def _independent_subject(message):
    # The current message and historical topic boundaries need the same
    # address normalization. Leave the saved turn and inference text intact.
    if len(message) <= 420:
        message = _question_body(message)
    folded = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                     if not unicodedata.combining(c)).strip().lstrip("¿")
    if _CAPABILITY.fullmatch(folded):
        return not re.search(r"\b(?:my|our|his|her|their|this|that|those|mi|su|ese|esa|este|esta)\b", folded)
    return (not _TURN_DEPENDENCY.search(folded) and not _LOCAL_SUBJECT.search(folded)
            and (standalone_question(message, {}, allow_local_conditions=True)
                 or bool(_PUBLIC_EXPLANATION.fullmatch(folded))
                 or (bool(_PUBLIC_REQUEST.fullmatch(folded))
                     and not _CONTEXT_REFERENCE.search(folded) and not _RELATIVE_REQUEST.search(folded))))


_NEW_REQUEST = re.compile(
    r"(?:i (?:need|want) (?:a|an)|(?:quiero|necesito) (?:un|una)) "
    r"[^!?.;:]{10,150}\.\s+(?:i have|i've got|tengo|cuento con) [^?!.;:]{3,120}[.]?")


def _new_request(message):
    text = message.casefold().strip()
    return (bool(_NEW_REQUEST.fullmatch(text)) and not _CONTEXT_REFERENCE.search(text)
            and not re.search(r"\b(?:there|these|instead|other|that|those|this|same|it|them|too|also|"
                              r"eso|esa|esta|mism[ao]|otra|otro|también|tambien|esos|estas)\b", text))


def _question_only(message):
    """Narrow stand-alone questions with no volunteered constraints.

    Used only when the new request has a disjoint subject and supplies
    its own materials. Never infer independence from punctuation alone.
    """
    text = memory_key(message).lstrip("¿")
    if not text.endswith("?"):
        return False
    # A general question can use a generic "you" as its object. It
    # contributes no restriction to a later unrelated activity.
    if (re.match(r"why does (?:a|an|the) ", text) and _STANDALONE_QUESTION.fullmatch(text)
            and not _LOCAL_SUBJECT.search(text)
            and {m[0] for m in _TURN_DEPENDENCY.finditer(text)} == {"you"}):
        return True
    if _PERSONAL_OBJECT.fullmatch(text) and not _LOCAL_SUBJECT.search(text):
        return not re.search(r"\b(?:if|when|with|without|who|which|that|si|cuando|con|sin|que tiene)\b", text)
    return bool(_CAPABILITY.fullmatch(text) and _independent_subject(message))


def _preceding_explanation(turns, *, open_topic=False):
    # The caller checks for topical overlap before discarding anything.
    if turns:
        turns = [t for t in turns if not _question_only(t["user"])]
        if not turns:
            return True
    # A public follow-up can still include a personal limit. Never drop it
    # just because the next request supplies new materials.
    if any(re.search(r"\b(?:i|my|mine|me|our|we|yo|mi|mis|nos|nuestro|tengo|somos)\b",
                     turn["user"], re.I) for turn in turns):
        return False
    topics = _public_topics(turns, open_topic=open_topic)
    if topics is not None:
        return bool(topics) or open_topic
    # In "why is it hard to ..." the first "it" need not refer to a
    # previous turn. Only apply this exception before a new resource list.
    if turns:
        opener = re.fullmatch(r"why is it [a-z]+ to ([^?!.;:]{10,120})[?]?", turns[0]["user"], re.I)
        if opener and not _TURN_DEPENDENCY.search(opener[1]) and not _LOCAL_SUBJECT.search(opener[1]):
            return _public_topics(turns[1:], open_topic=True) is not None
    return False


_CAPABILITY = re.compile(
    r"(?:(?:can|could) (?:you|anyone|we|someone)|is it possible to|se puede|puedes|podrias) "
    r"(?:tell|determine|identify|know|infer|see|decir|saber|determinar|identificar) "
    r"[^?!.;:]{3,100}\b(?:a|an|un|una) [a-z]+(?: [a-z]+)? (?P<condition>(?:without|sin) [^?!.;:]{3,95}[?]?)")
# The object's owner may be a relative, or the noun may precede the
# possessive in Spanish. Match a single descriptive question only.
_OWNER_NOUN = r"[a-z]+(?:['’]s)?(?: [a-z]+){0,2}"
_PERSONAL_OBJECT = re.compile(
    rf"(?:(?:and|y) )?(?:(?:(?:what|who) (?:is|was)|what (?:colou?r (?:is|are)|is the colou?r of)|"
    rf"where (?:does|do)|(?:what|which) language (?:does|do)) my {_OWNER_NOUN}|"
    rf"(?:como se llama|quien es|en que ciudad vive|donde vive|que idioma habla|"
    rf"de que color (?:es|son)(?: (?:el|la|los|las) [a-z]+(?: [a-z]+)? de)?) mis? {_OWNER_NOUN})[?]?")
_TIME_CONSTRAINT = re.compile(
    r"\b(?:(?:little|limited|no|less|more|enough) (?:free|spare) time|"
    r"(?:poco|menos|mas|sin) tiempo libre)\b")
_REVISION = re.compile(
    r"^(?:actually|correction|instead|in fact|i meant|change of plans|"
    r"en realidad|correccion|quise decir|me equivoque|rectifico|mejor dicho)\b")


def revised_conditions(message):
    text = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                   if not unicodedata.combining(c)).strip().lstrip("¿")
    return bool(_REVISION.match(text) or re.match(r"(?:and |y )?(?:what if |si )(?:i (?:only|also|can't)|tampoco|solo|no tengo)\b", text))


def further_exclusion(message):
    """A missing resource is a further limit, not the new list of available items."""
    text = memory_key(message).replace("’", "'").lstrip("¿")
    return bool(re.fullmatch(
        r"(?:(?:and )?what if (?:i|we) (?:don't have|have no|cannot use|can't use)|"
        r"(?:y )?si (?:tampoco|no) (?:tengo|tenemos|puedo usar|podemos usar)) "
        r"[^.!?;:]{1,80}[?]?", text))


def user_constraints_only(message):
    """A closed set of resources supersedes suggestions, but a reference
    to a prior choice or answer still needs the antecedent."""
    text = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                   if not unicodedata.combining(c))
    restricted = (revised_conditions(text)
                  and re.search(r"\b(?:only|nothing else|solo|solamente|unicamente|tampoco)\b", text))
    return ((restricted or further_exclusion(text)) and not _RELATIVE_REQUEST.search(text)
            and not re.search(r"\b(?:you|choice|plan|suggestion|that|it|those|this|them|previous|your|instead|"
                              r"alternative|options?|eso|esa|lo|la otra|en vez|alternativa|anterior|tu|dijiste|"
                              r"sugerencia|opcion(?:es)?)\b", text))


# An unambiguous revision of an explicit list. Only compare stated items,
# never infer substitutes, translate names, or treat a time limit as a list.
_INVENTORY = re.compile(
    r"(?:^|[.!]\s+)(?:i have|i've got|we have|tengo|tenemos|cuento con) ([^.!?;:]{3,120})[.]?$", re.I)
_REPLACEMENT = re.compile(
    r"(?:^|[,:]\s*|^(?:actually|in fact|en realidad)\s+)"
    r"(?:(?:i|we) (?:only have|have only)|(?:solo|solamente|unicamente) (?:tengo|tenemos)) "
    r"([^!?.;:]{1,100})(?:[.!]|$)", re.I)


def revised_inventory(previous, message):
    """Report a strict subset when the old and new item labels agree exactly."""
    prior = _INVENTORY.search(previous)
    current = _REPLACEMENT.search(memory_key(message).replace("’", "'"))
    if not (prior and current and user_constraints_only(message)):
        return None

    def items(source):
        labels = re.split(r"\s*,\s*(?:(?:and|y) )?| (?:and|y) ", source, flags=re.I)
        if len(labels) > 6:
            return {}
        result = {}
        for value in labels:
            label = re.sub(r"^(?:the|a|an|some|un|una|unos|unas|el|la|los|las)\s+", "", value.strip(), flags=re.I)
            key = memory_key(label)
            if not re.fullmatch(r"[a-z]+(?: [a-z]+){0,2}", key) or key in result:
                return {}
            result[key] = label
        return result

    old, new = items(prior[1]), items(current[1])
    if not new or not new.keys() < old.keys():
        return None
    return ([old[k] for k in new], [old[k] for k in old if k not in new])


def additional_limit(message):
    """A new inability, excluding references that could reopen earlier advice."""
    text = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                   if not unicodedata.combining(c)).replace("’", "'")
    restriction = re.match(r"^\s*(?:and )?(?:what if (?:neither|none|nobody|no one|(?:i|we|they) (?:cannot|can't|don't))"
                           r"|¿?(?:y )?si (?:nadie|ningun[oa]|no (?:podemos|puedo|tienen|tenemos)))\b", text)
    return (bool(restriction)
            and not re.search(r"\b(?:you|your|first|earlier|before|original\w*|previous\w*|other|old|prior|option\w*|"
                              r"that|this|it|those|them|either|both|primer[oa]?s?|antes|anterior\w*|otr[oa]s?|"
                              r"opcion\w*|es[oa]s?|est[oa]s?|amb[oa]s|lo|tu|dijiste)\b", text))


def _related_question(text, topic, turns):
    # Two questions can share an identical limitation ("without ...")
    # even though their subjects differ. Keep overlap anywhere else,
    # and never apply this exception to a previous statement.
    match = _CAPABILITY.fullmatch(text)
    if match:
        condition = match["condition"]
        subject_terms = _topic_terms(text[:match.start("condition")])
    for turn in turns:
        prior = turn["user"]
        overlap = topic & _topic_terms(prior)
        if not overlap:
            continue
        if (match and subject_terms and not (overlap & subject_terms)
                and prior.casefold().strip().endswith(" " + condition) and condition.endswith("?")):
            continue
        return True
    return False


_INCIDENTAL_MATCHES = frozenset(
    "have has had am will just want need would could get make give help some any only more "
    "tengo tiene quiero necesito puedo puede hacer ayuda ayudas algo mas para con hay esta "
    "me gusta".split())
_PERSONAL_EVIDENCE = re.compile(
    r"\b(?:my|mine|our|ours|your|yours|her|his|their|prefer\w*|favou?rit\w*|"
    r"remember\w*|recall|saved|told|earlier|previous\w*|based on|about me|i like|"
    r"mi|mis|mio|nuestr\w*|tus?|su|sus|gust\w*|recuerd\w*|guard\w*|dije|antes|sobre mi|"
    r"do i|did i|am i|have i|soy|tenia|tengo)\b")


def _dialogue_records(text, records):
    # Preference categories are common nouns. A match solely on the
    # category is not evidence about some unrelated item. Never mutate the
    # profile or remove evidence from personal/ambiguous follow-ups.
    personal_item = _PERSONAL_OBJECT.fullmatch(text)
    explicit_recall = re.search(
        r"\b(?:remember\w*|recall|saved|told|earlier|previous\w*|based on|about me|"
        r"recuerd\w*|guard\w*|dije|antes|sobre mi|who am i|quien soy)\b", text)
    # A local capacity question can start with "do I have". That is
    # not evidence for every record beginning with "I have".
    if (explicit_recall or (question_subject(text) and not _CAPACITY_QUERY.search(text))) and not personal_item:
        return records
    topic = _topic_terms(text) - _INCIDENTAL_MATCHES
    if not topic:
        return records
    personal = _PERSONAL_EVIDENCE.search(text)
    preference = re.search(r"\b(?:prefer\w*|favou?rit\w*|gust\w*|i like)\b", text)
    identity = re.search(r"\b(?:my (?:full )?name|mi nombre|me llamo|my birthday|mi cumpleanos|was i born|naci)\b", text)
    result = []
    for row in records:
        fact = interpret_fact(row["text"])
        overlap = topic & terms(row["text"])
        if not overlap and not personal_item:
            continue
        # Mere possession does not identify a borrowed or leased item.
        # Preserve explicit recall, a matching loan, or a second anchor.
        if (len(overlap) == 1 and not personal_item
                and re.match(r"^(?:i (?:have|own)|my|(?:yo )?tengo|mi|mis)\b", memory_key(row["text"]))
                and re.search(r"\b(?:borrowed|rented|leased|prestad[ao]s?|alquilad[ao]s?)\b", text)
                and not re.search(r"\b(?:borrow\w*|rent\w*|leas\w*|lent|loan\w*|prest\w*|alquil\w*)\b",
                                  memory_key(row["text"]))):
            continue
        # A verb in "how does ... work" and generic tasks say nothing
        # about an employer. Keep testimony when work itself is personal.
        if (overlap == {"work"} and not personal_item and not re.search(
                r"\b(?:my|our|i|we|where (?:do|did) you) work\b", text)):
            continue
        # "a cat" does not identify the user's cat. Keep named matches,
        # explicit possessives and additional distinguishing attributes.
        if not personal and len(overlap) == 1 and memory_subject(row["text"]) == "operator":
            generic = re.findall(r"\b(?:a|an|un|una)\s+(\w+)", text)
            # A generic plural in a public explanation has the same
            # ambiguity as an indefinite singular. Keep specific modifiers,
            # named subjects, possessives and explicit recall.
            if re.match(r"^(?:why do|how do|can|do|por que|como|pueden) ", text):
                generic += re.findall(r"\b([a-z]{3,}s)\b", text)
            if overlap & terms(" ".join(generic)):
                continue
        # A colour, title or name in an ordinary question is not a request
        # for the operator's identity or preferences. Keep named testimony
        # when the question actually identifies the person or relationship.
        if (not identity and fact.subject == "operator" and fact.relation in ("personal_name", "birthday")
                and not (topic & terms(fact.value))):
            continue
        if not preference and not personal_item and (
                (fact.subject == "operator" and fact.relation.startswith("favorite_"))
                or re.match(r"^(?:my favou?rite|mi \w+ favorit[oa])\b", memory_key(row["text"]))):
            continue
        if (fact.relation.startswith("favorite_") and
                not (terms(text) & terms(fact.value)) and
                (terms(text) & terms(row["text"])) <= terms(fact.relation[9:])):
            continue
        result.append(row)
    return result


_CAPACITY_QUERY = re.compile(
    r"\b(?:(?:enough|sufficient|available|free) (?:ram|memory|storage|disk space|battery)|"
    r"suficiente (?:ram|memoria|almacenamiento|espacio en disco|bateria)|"
    r"(?:ram|memoria|almacenamiento|espacio en disco|bateria) (?:suficiente|libre|disponible))\b")
_DEVICE_TOPIC = (
    r"battery|device|screen|computer|laptop|hardware|ram|cpu|gpu|"
    r"bateria|equipo|pantalla|dispositivo|computadora|model|modelo|"
    r"preferences|preferencias|microphone|voice|microfono|voz|internet")
_DEVICE_QUERY = re.compile(
    rf"^(?:{_DEVICE_TOPIC}|memory|memoria)[?]?$|"
    rf"\b(?:my|this|the|your|our|mi|mis|tu|tus|este|esta|la|el|nuestr[oa]) (?:{_DEVICE_TOPIC})\b|"
    rf"\b(?:{_DEVICE_TOPIC}|memory|memoria)\b.{{0,24}}\b(?:left|remaining|available|free|"
    r"in use|installed|running|using|do (?:we|i|you) have|disponible|libre|queda|tengo|usando)\b|"
    rf"\b(?:which|what|how much|cuant[oa]|que) (?:free |available )?(?:{_DEVICE_TOPIC}|memory|memoria)\b|"
    r"\b(?:you (?:can |cannot |can.t )?hear me|me oyes|me escuchas|can you speak|puedes hablar|"
    r"(?:can|could|will) you read.{0,28}(?:aloud|out loud)|(?:puedes|podrias) leer.{0,28}en voz alta|"
    r"online|offline|on battery|charging|cargando|"
    r"battery (?:level|percentage|status)|nivel de bateria|free (?:memory|ram)|memoria libre)\b")
_CLOCK_QUERY = re.compile(
    r"^(?:time|hora|date|fecha|clock|reloj)[?]?$|"
    r"\b(?:what time is it|que hora es|(?:tell me|what is|check) the time|current time|local time|hora (?:actual|local)|"
    r"(?:my|the|your|our|mi|tu|el) (?:clock|reloj)|calendar|calendario|holiday|feriado|"
    r"what (?:day|date)|which day|que (?:dia|fecha)|today[' ]s date|fecha de hoy|"
    r"(?:today|tomorrow|yesterday|hoy|manana|ayer) (?:is|was|es|fue)|"
    r"(?:is|was|es|fue) (?:today|tomorrow|yesterday|hoy|manana|ayer))\b")


def focused_reference(message, context, hints, *, relationship=None):
    """Project only the fallback evidence needed by a short desktop turn.

    Leave files, unknown schemas, complex and dedicated grounding routes
    alone. All projection is transient, after deterministic recall.
    """
    state = context.get("self_model")
    if (not isinstance(state, dict) or "source_rules" not in state or len(message) > 420
            or any(k not in {"self_model", "language", "identity", "personality",
                             "active_operator_profile", "saved_operator_identity", *_SCOPED_LISTS}
                   and v for k, v in context.items())):
        return None
    text = memory_key(_question_body(message)).lstrip("¿")
    if re.search(r"\b(?:creator\w*|creador\w*|created you|te creo|origin\w*|origen|"
                 r"history|historial|feedback|your skills?|tus habilidades|profile|perfil|"
                 r"animation|animacion|wearing|"
                 r"avatar|outfit|clothing|ropa|character|personaje|look like|appearance)\b", text):
        return None
    # General activity questions do not ask what the avatar is doing.
    # Preserve the full grounding path for physical actions and receipts.
    activity = re.search(r"\b(?:exercise|ejercicio|workout|entrenamiento)\b", text)
    if activity and not re.search(
            r"\b(?:benefits?|beneficios?|why|por que|para que sirve|how does|what does|"
            r"suggest|recommend|recomiend\w*|sugier\w*)\b", text):
        return None
    if activity and re.search(r"\b(?:you|your|mia|tu|tus|last|current|ultimo|ahora|just|finished|did)\b", text):
        return None
    goals = re.search(r"\b(?:goals?|metas?)\b", text)
    # Observed state is relevant to explicit questions about the app.
    # Never attach the unrelated location, display, or calendar wholesale.
    local = re.sub(r"\b(?:free time|spare time|tell time|tiempo libre|horas? libres?)\b", "", text)
    fields = set()
    device = _DEVICE_QUERY.search(local) or _CAPACITY_QUERY.search(local)
    clock = _CLOCK_QUERY.search(local)
    # Generic ownership ("in a laptop") and storage analogies do not
    # request a reading from the current machine.
    generic_device = re.search(
        rf"\b(?:a|an|un|una) (?:{_DEVICE_TOPIC})\b", text)
    if (generic_device and not _CAPACITY_QUERY.search(text)
            and not re.search(r"\b(?:my|this|your|our|mi|tu|este|esta|here|aqui|left|remaining|available|tengo|queda)\b", text)):
        device = False
    if device or clock:
        fields.add("host_device")
    if device and re.search(r"\b(?:input|microphone|voice|hear|microfono|voz|oyes|escuchas|"
                            r"speak|hablar|aloud|out loud|online|offline|internet|model|modelo)\b", text):
        fields.update(("input_mode", "voice_setup_checked", "model_status"))
    if clock:
        fields.update(("calendar", "local_time", "clock_source"))
    if re.search(r"\b(?:where am i|donde estoy|nearby|near me|cerca de mi|"
                 r"(?:my|our|current) location|(?:mi|nuestra) ubicacion|"
                 r"(?:weather|clima) (?:here|outside|aqui|local|today|hoy))\b", text):
        fields.add("last_reported_location")
    if not generic_device and re.search(r"\b(?:remember|recall|earlier|recuerd\w*|antes)\b", text) and re.search(
            r"\b(?:mia|device|computer|dispositivo|computadora)\b", text):
        fields.add("host_device")
    if re.search(r"\b(?:personality|feelings?|are you(?! (?:able|available|willing) to)|yourself|who is mia|"
                 r"your goals?|tus? metas?|personalidad|sientes|eres)\b", text):
        fields.update(("character_identity", "boundaries"))
    personal = _PERSONAL_EVIDENCE.search(text) or question_subject(message)
    # A topic without a request for observations must not fall through to
    # the comprehensive prompt and accidentally attach the whole machine.
    topic_only = re.search(
        rf"\b(?:{_DEVICE_TOPIC}|memory|memoria|input|speak|hablar|hear|oyes|escuchas|time|hora|"
        r"clock|reloj|today|tomorrow|yesterday|date|fecha|hoy|manana|ayer|location|ubicacion|"
        r"weather|clima|here|aqui|tiempo libre)\b", text)
    if not (topic_only or fields or personal or hints or activity or goals or relationship
            or re.match(r"are you (?:able|available|willing) to ", text)
            or context.get("recent_session_turns")) and not any(context.get(k) for k in
            ("relevant_memories", "shared_memories", "knowledge")) and not re.match(r"mia[,!: ]", text):
        return None
    out = {}
    if fields:
        out["self_model"] = {k:v for k,v in state.items() if k in fields and v is not None}
    if hints:
        out["language_hints"] = hints
    if "character_identity" in fields and context.get("personality"):
        out["personality"] = context["personality"]
    if personal and not relationship:
        requested = set()
        if re.search(r"\b(?:my (?:full )?name|who am i|mi nombre|quien soy|me llamo)\b", text):
            requested.add("personal_name")
        if re.search(r"\b(?:my (?:birthday|birth date|date of birth)|was i born|mi (?:cumpleanos|fecha de nacimiento)|naci)\b", text):
            requested.add("birthday")
        identity = {k: v for k, v in (context.get("saved_operator_identity") or {}).items() if k in requested}
        if identity:
            out["saved_operator_identity"] = identity
    for k in ("recent_session_turns", "recalled_session_turns"):
        if context.get(k):
            out[k] = context[k]
    topic = _topic_terms(text) - _INCIDENTAL_MATCHES
    for k in ("knowledge", "active_goals", "recent_feedback"):
        rows = [row for row in context.get(k, []) if topic & terms(
            " ".join(row.get(field, "") for field in ("text", "label", "fact")))]
        if k == "active_goals" and goals and re.search(r"\b(?:my|our|mis?|nuestras?|saved|guardad\w*)\b", text):
            rows = context.get(k) or []
        if rows:
            out[k] = rows
    for key in ("relevant_memories", "shared_memories"):
        rows = context.get(key) or []
        if relationship:
            # Deterministic recall found no unique answer. Preserve indirect
            # testimony, but the operator's own name is not evidence for a pet.
            rows = [r for r in rows if interpret_fact(r["text"]).relation != "personal_name"
                    or memory_subject(r["text"]) != "operator"]
        else:
            rows = _dialogue_records(text, rows)
        if re.search(r"\b(?:your (?:full )?name|tu nombre|te llamas|your birthday|tu cumpleanos)\b", text) and not re.search(
                r"\b(?:i|my|mine|mi|mio|yo)\b", text):
            rows = [row for row in rows if memory_subject(row["text"]) != "operator"]
        if rows:
            out[key] = model_memories(rows)
    return out


def advice_topic(message):
    """A direct general-advice request, excluding references to earlier options."""
    text = memory_key(message)
    opening = _ADVICE_OPENING.match(text)
    if not opening:
        return None
    subject = text[opening.end():]
    if (_CONTEXT_REFERENCE.search(subject) or _RELATIVE_REQUEST.search(subject)
            or _TURN_DEPENDENCY.search(subject) or _LOCAL_SUBJECT.search(subject)
            or re.search(r"\b(?:it|them|instead|also|more|another|their|next|his|her|otro|otra|mas|tambien|luego)\b", subject)):
        return None
    return _topic_terms(subject)


# A new task with its own deadline or a question about absent evidence
# needs prior user constraints, not unrelated model suggestions.
_TIME_TASK = re.compile(
    r"(?:(?:i|we) (?:only )?have|(?:solo )?(?:tengo|tenemos)) [a-z0-9 ]{1,25} (?:minutes?|hours?|minutos?|horas?)"
    r"[^.!?;:]{0,65}\. ¿?(?:what|which|que|cual) [^.!?;:]{7,110}[?]")
_UNSEEN_EVIDENCE = re.compile(
    r"(?:my|mi) [^.!?;:]{4,85}\. ¿?(?:(?:can|could) you (?:tell|identify|infer|determine|know)"
    r" [^.!?;:]{2,80} without (?:seeing|reading|hearing|knowing)|"
    r"(?:puedes|podrias) (?:decir|saber|identificar|determinar) [^.!?;:]{2,80} sin (?:ver|leer|oir|saber))"
    r"[^.!?;:]{0,55}[?]")


def independent_task(message):
    text = memory_key(message).lstrip("¿")
    deadline = _TIME_TASK.fullmatch(text) and not re.search(
        r"\b(?:it|them|this|those|its|their|hacerlo|hacerla|usarlo|usarla|esto|esos|esas)\b", text)
    return (bool(deadline or _UNSEEN_EVIDENCE.fullmatch(text))
            and not _CONTEXT_REFERENCE.search(text) and not _RELATIVE_REQUEST.search(text)
            and not re.search(r"\b(?:your|suggested|said|previous|again|same|another|that|those|instead|"
                              r"dijiste|recomendaste|antes|otra|otro|tu|eso|esa|ese)\b", text))


_ADDRESSED_QUESTION = re.compile(
    r"(?:(?:(?:hi|hello|hey|hola|epa)[ ,]+)?mia(?:\s*[,!:]\s*|\s+)(?P<leading>[^?!;\r\n]+[?]?)|"
    r"(?P<trailing>[^?!.;\r\n]+),\s*mia[?]?)", re.I)


def _question_body(message):
    """Ignore an address for routing only. Check accents before folding mía."""
    match = _ADDRESSED_QUESTION.fullmatch(message.strip())
    if not match:
        return message
    body = (match["leading"] or match["trailing"]).strip()
    # Treat apostrophes inside words as contractions, never strip quotes.
    if re.search(r'["“”«»‘{}\[\]]|(?<!\w)[’\x27]|[’\x27](?!\w)', body):
        return message
    if independent_task(body):
        return body
    # Preserve questions about MIA herself and multi-part requests.
    if ("." not in body and re.match(r"¿?(?:why|how|what|which|can|could|would|por qu[eé]|c[oó]mo|qu[eé]|"
                 r"puedes|podr[ií]as|cu[aá]l)\b", body, re.I)
            and not re.search(r"\b(?:you do|you know|you remember|"
                              r"yourself|your|who|qui[eé]n|sabes|haces|eres|te llamas|mia|mía)\b", body, re.I)
            and not re.search(r"\byou\b", re.sub(r"^(?:can|could|would) you\b", "", body, flags=re.I), re.I)):
        return body
    return message


def dialogue_context(message, context, *, relationship=None):
    """Select ordinary desktop evidence without changing any stored records.

    Unfamiliar evidence shapes, private questions, and requests relying on
    runtime observations stay on the comprehensive path. No language-model
    summary or second turn is needed.
    """
    if not isinstance(context.get("self_model"), dict) or "source_rules" not in context["self_model"]:
        return None
    allowed = {"self_model", "language", "identity", "personality", "active_operator_profile",
               "saved_operator_identity", *_SCOPED_LISTS}
    if any(k not in allowed and v for k, v in context.items()):
        return None
    if len(message) <= 420:
        message = _question_body(message)
    text = "".join(c for c in unicodedata.normalize("NFKD", message.casefold())
                   if not unicodedata.combining(c))
    # In a participant limitation, "en voz alta/baja" describes how
    # people speak. It is not evidence of a request for MIA's voice
    # state. Ignore the adverb only for this check, preserving every
    # other local subject, the actual user input and all stored records.
    local_text = text
    if len(text) <= 420 and "voz" in text and additional_limit(text):
        local_text = re.sub(r"\ben\s+voz\s+(?:alta|baja)\b", "", text)
    # A request for tips is not asking about MIA's possessions. A time
    # constraint is not a clock lookup. Still check the rest of the turn
    # for device, date, profile and other local evidence requirements.
    if len(text) <= 420:
        local_text = _ADVICE_OPENING.sub("", local_text)
        if re.match(r"^\s*¿?(?:how (?:can|could|do) (?:i|we)|como (?:puedo|podemos))\b", text):
            local_text = _TIME_CONSTRAINT.sub("", local_text)
    # The bounded relationship grammar matched a complete name lookup.
    # The deterministic path already tried exact records and conflicts.
    # Keep all possible indirect evidence, including links to the owner's
    # name, on the full path. A lone profile name cannot identify a pet.
    if relationship:
        if any(context.get(key) for key in ("recent_session_turns", "recalled_session_turns",
                                            "active_goals", "recent_feedback")):
            return None
        local_text = ""
    if (len(text) > 420 or _LOCAL_SUBJECT.search(local_text) or question_subject(message)
            or any(context.get(k) for k in ("shared_memories", "knowledge"))):
        return None
    normalized = text.strip().lstrip("¿")
    records = _dialogue_records(normalized, context.get("relevant_memories") or [])
    if relationship and records:
        facts = [interpret_fact(row["text"]) for row in records]
        if not all(f.subject == "operator" and f.relation == "personal_name" for f in facts):
            return None
        records = []
    if any(memory_subject(row["text"]) == "mia" or interpret_fact(row["text"]).relation != "statement"
           for row in records):
        return None
    # Preserve complete prior statements, including older keyword matches.
    # An independent public subject can omit unrelated turns, never a
    # reference to an earlier subject or a previously qualified scenario.
    recent = context.get("recent_session_turns") or []
    recalled = context.get("recalled_session_turns") or []
    if any(t.get("status") != "unverified" for t in recent):
        return None
    ordinary = {"language": context["language"]}
    topic = _topic_terms(message)
    # Pure social turns carry no constraints on a later question.
    recent = [t for t in recent if not everyday_check_in(t["user"])]
    # A discourse marker can hide an otherwise self-contained public
    # question from the topic boundary detector. Keep personal evidence
    # and all dependent requests on their normal paths.
    new_subject = re.match(
        r"^(?:different topic|new topic|changing (?:the )?subject|cambiando de tema|otro tema)"
        r"[,.:!\s]+(.+)$", normalized)
    if new_subject and not records and _independent_subject(new_subject[1]):
        recent, recalled = [], []
    if records:
        ordinary["relevant_memories"] = model_memories(records)
    # Retrieval can match the opening "what if" / "y si" even across
    # unrelated subjects. Only suppress pure connective matches when the
    # immediate public question supplies a clear anchor. An older mention
    # of either the anchor or the condition still belongs in the request.
    revised_goal = (len(recent) >= 2 and additional_limit(message)
                    and revised_conditions(recent[-1]["user"]) and _new_request(recent[-2]["user"]))
    if (recalled and recent and topic and _public_followup(message, allow_local_conditions=True)
            and (revised_goal or _independent_subject(recent[-1]["user"]))):
        anchor = _topic_terms(recent[-1]["user"]) | topic
        if revised_goal:
            anchor |= _topic_terms(recent[-2]["user"])
        shared = terms(message) & _TOPIC_CONNECTIVES
        if shared:
            recalled = [turn for turn in recalled if
                        not (shared & terms(turn["user"])) or (anchor & _topic_terms(turn["user"]))]
    # A complete new request that supplies its own resources can follow a
    # public explanation. Keep private constraints, overlapping topics and
    # recalled evidence even if the new sentence looks self-contained.
    fresh = (_new_request(message) and not recalled
             and _preceding_explanation(recent, open_topic=len(recent) == RECENT_TURNS))
    # A new public topic in the middle of the window cannot erase an
    # earlier user statement about the current subject in another language.
    testimony_only = _PERSONAL_OBJECT.fullmatch(normalized) or independent_task(message)
    if not testimony_only and ((_independent_subject(message) or fresh) and topic
            and not _related_question(normalized, topic, recent + recalled)):
        recent, recalled = [], []
    elif not recalled and not testimony_only:
        # Keep the newest independent topic and all of its follow-ups. If
        # the current question reopens an older subject, keep that evidence.
        for index in range(len(recent) - 1, 0, -1):
            if (_independent_subject(recent[index]["user"]) or
                    (_new_request(recent[index]["user"]) and _preceding_explanation(recent[:index], open_topic=True))):
                old_terms = set().union(*(_topic_terms(t["user"]) for t in recent[:index]))
                if not (topic | _topic_terms(recent[index]["user"])) & old_terms:
                    recent = recent[index:]
                break
    if recent:
        # For a named personal item, only the operator can be a source.
        # Retain even cross-language statements. Don't feed an unrelated
        # assistant guess back into a later question as a fact.
        advice = advice_topic(message)
        if (testimony_only
                or (advice and not any(advice & _topic_terms(t["user"]) for t in recent))):
            testimony = [{"user": t["user"]} for t in recent
                         if not (_question_only(t["user"]) and not topic & _topic_terms(t["user"]))]
            if testimony:
                ordinary["recent_session_turns"] = testimony
        else:
            ordinary["recent_session_turns"] = recent
    if recalled:
        ordinary["recalled_session_turns"] = recalled
    for key in ("active_goals", "recent_feedback"):
        matched = [r for r in context.get(key, []) if topic & _topic_terms(r["text"])]
        if matched:
            ordinary[key] = matched
    return ordinary
