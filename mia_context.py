"""Bounded, local context retrieval for MIA. No model or external dependencies."""
import json
import re
import unicodedata
from collections import Counter
from heapq import nlargest
from math import log
from mia_memory import interpret_fact, preference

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
    "number numero", "city ciudad", "work trabajo", "exercise ejercicio",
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

def possessive_subject(text):
    """Recognize an explicit possessive at the start of a saved statement."""
    match = re.match(r"\s*(my|mi|mis|your|tu|tus|mia['’]s)\b", text.casefold())
    if match:
        return "operator" if match[1] in {"my", "mi", "mis"} else "mia"

def question_subject(text):
    """Resolve who a preference or factual question is asking about."""
    question = text.split("?", 1)[0]
    fact = preference(question, is_query=True)
    if fact:
        return fact.subject
    query = "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                    if not unicodedata.combining(c))
    if re.search(r"\b(?:do i (?:like|prefer|drink|own|have)|my favou?rite|mi \w+ favorit[oa]|mis preferencias)\b", query):
        return "operator"
    if re.search(r"\b(?:do you (?:like|prefer|drink|own|have)|your favou?rite|tu \w+ favorit[oa]|tus preferencias)\b", query):
        return "mia"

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
