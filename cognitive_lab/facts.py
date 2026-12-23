"""Bounded operator evidence for the offline laboratory.

Nothing here writes a profile, decides which user has permission or parses
generated statements into state. A proposal is previewed then committed only
by the caller's active-request boundary. Keep raw history for safety checks.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import re

from mia_turn_facts import new_topic
from qa.architecture.wet_power import fold


@dataclass(frozen=True)
class Claim:
    speaker: str
    subject: str
    owner: str
    action: str
    object: str
    when: float | None
    source: str
    status: str
    raw: str
    text: str


# Only transform known forms. Accent distinctions matter (e.g. deje and dejé).
_ES = dict(pair.split("/") for pair in (
    "tengo/tienes soy/eres estoy/estás voy/vas hago/haces vivo/vives "
    "estudio/estudias trabajo/trabajas viajo/viajas camino/caminas corro/corres "
    "practico/practicas toco/tocas juego/juegas leo/lees uso/usas llevo/llevas "
    "guardo/guardas quiero/quieres prefiero/prefieres necesito/necesitas "
    "fui/fuiste estuve/estuviste tuve/tuviste hice/hiciste guardé/guardaste "
    "compré/compraste dejé/dejaste puse/pusiste llevé/llevaste elegí/elegiste "
    "coloqué/colocaste escondí/escondiste perdí/perdiste encontré/encontraste "
    "nací/naciste aprendí/aprendiste escribí/escribiste visité/visitaste"
).split())
_ROLES = {"i am":"you are", "i was":"you were", "i'm":"you're", "i":"you",
          "my":"your", "mine":"yours", "myself":"yourself", "yo":"tú", "mi":"tu", "mis":"tus", **_ES}
_PERSON = re.compile(r"\b(?:" + "|".join(_ROLES) + r")\b", re.I)
_QUOTE = re.compile(r'"[^"]*"|“[^”]*”|«[^»]*»|(?<!\w)\x27[^\x27]*\x27(?!\w)')
_CONDITIONAL = re.compile(r"\b(?:if|might|suppose|imagine|could|would|unless|maybe|perhaps|"
                          r"si|podria\w*|sup[oó]n\w*|imagina\w*|quizas?|tal vez)\b")
_QUOTED = re.compile(r"\b(?:said|told|wrote|says|quote|reads?|dijo|escribio|dice|cita)\s*[:,]")
_REPORTERS = {"user", "operator", "director", "user_correction", "approved_preference", "confirmed_transcript"}
_EN_ACTION = re.compile(r"\bi\s+(?:(?:usually|often|always|sometimes|just|also|have|recently)\s+){0,2}([a-z]+)\b", re.I)
_POSSESSIVE = re.compile(r"\b(?:my|mine|mi|mis)\b",re.I)
_CONTENT = re.compile(r"[a-z]{3,}")
_NOISE = set(("your yours mine the for inside that which was are have donde los las con del una sus "
              "para mis you user first esta you and como who what why how where when earlier now "
              "where did how desde uso tengo ayer was user presente").split())


def _words(value):
    return set(_CONTENT.findall(fold(value))) - _NOISE


def report(text, *, source="user", when=None):
    """Create an addressable view. 'Reported' does not verify a physical event."""
    value = text.replace("’", "'")
    user = source in _REPORTERS
    speaker = "user" if user else "software" if source=="observed_tool" else "other"
    status = "observed" if source=="observed_tool" else "unverified"
    actor = owner = "unknown"
    action = obj = ""
    rendered = value
    if user:
        if _CONDITIONAL.search(fold(value.replace("sí","yes"))):
            status = "hypothetical"
        elif not (_QUOTE.search(value) or _QUOTED.search(fold(value)) or
                  re.search(r'[?¿"«“]|\b(?:you|your|usted|tú|tu|tus)\b', value, re.I)):
            status = "reported"
            if _POSSESSIVE.search(value):
                owner = "user"
            en = _EN_ACTION.search(value)
            # Several Spanish verbs are also nouns (e.g. "mi estudio").
            es = next((m for m in _PERSON.finditer(value) if m[0].lower() in _ES
                       and not re.search(r"\b(?:mi|mis|el|un|del|este|ese|su|al) $",value[:m.start()],re.I)), None)
            if en or es:
                actor = "user"
                action = en[1].lower() if en else es[0].lower()
                obj = value[(en or es).end():].strip(" .")
            elif owner=="user":
                # A possessive alone cannot identify the person who performed an action.
                obj = re.split(r"\s+(?:is|was|are|está|es|son|se llama)\b", value, 1, flags=re.I)[0]
            def address(m):
                if m[0].lower() in _ES and (not es or es.start()!=m.start()):
                    return m[0]
                word = _ROLES[m[0].lower()]
                return word.capitalize() if m.start()==0 else word
            if actor=="user" or owner=="user":
                rendered = _PERSON.sub(address, value)
    return Claim(speaker,actor,owner,action,obj,when,source,status,text,rendered)


def ownership_issue(answer, claims):
    """Flag a narrow set of speaker reversals, exempting quoted material."""
    if not claims:
        return ""
    clean = _QUOTE.sub(" ",answer.replace("’","'")).replace("*","")
    for clause in re.split(r"[.!?;\n]", clean):
        if _CONDITIONAL.search(fold(clause.replace("sí","yes"))):
            continue
        words = _words(clause)
        for c in claims:
            if c.speaker!="user" or c.status!="reported" or not words & _words(c.object):
                continue
            if c.owner=="user" and any(_words(clause[m.end():].split(",")[0]) & _words(c.object)
                                       for m in _POSSESSIVE.finditer(clause)):
                return "ownership_mismatch"
            if c.subject=="user" and (
                    any(m[1].lower()==c.action for m in _EN_ACTION.finditer(clause))
                    or (c.action in _ES and re.search(r"\b"+re.escape(c.action)+r"\b",clause,re.I))):
                return "ownership_mismatch"
    return ""


# Counts are joined by explicit label, never by the position of a numeral.
# English and Spanish share a small number of unit and color aliases. Labels
# outside this set still match in the original language.
_ALIASES = {}
for group in ("red rojo roja rojos rojas", "blue azul azules", "yellow amarillo amarilla amarillas amarillos",
              "green verde verdes", "black negro negra negras negros", "white blanco blanca blancos blancas",
              "minutes minute minuto minutos", "hours hour hora horas", "boxes box caja cajas",
              "tickets ticket boletos boleto", "books book libro libros"):
    for item in group.split():
        _ALIASES[item] = group.split()[0]

_NUMBERS = {word:i for words in ("zero one two three four five six seven eight nine ten eleven twelve",
                                  "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce")
            for i,word in enumerate(words.split())}
_COUNT = re.compile(r"(?<![\w.,:+/%-])(?:[0-9]{1,4}|"+"|".join(_NUMBERS)+r")\b(?![/:+%-]|[.,]\d)")
_REVISION = re.compile(r"\b(?:actually|instead|i meant|correction|recount\w*|was wrong|make that|changed?|"
                       r"en realidad|correccion|corrijo|quise decir|me equivoque|rectifico|en vez|son ahora)\b")
_STOP = set(("a an the of de del los las un una el la es are were was with and y e but pero con tengo "
             "have now actually ahora total altogether what how many cuanto cuantas cuantos quedan left "
             "not no instead or o i my mis mi is al each en in for para at on to quiero need "
             "correct correction really son there hay por per and also llevo tenemos quedan "
             "together as same it").split())
_EXCLUDE = re.compile(r"\b(?:not|no|never|cannot|don't|didn't|without|sin|nunca|or|o|roughly|about|approx\w*|"
                      r"minus|plus|more|less|extra|each|per|cada|mas|menos|gast\w*|used|spent|lost|sold|added|gave|"
                      r"vendi|regale|hundred|thousand|dozen|docena\w*|mil|cien|to|hasta)\b")
_TOTAL = re.compile(r"\b(?:altogether|total|combined|sum|together|en todo|sum[ao]\w*|how many|cuant\w*|"
                    r"both|ambos|quedan|remaining|left)\b")
_REMOVE = re.compile(r"\b(?:eat|consume|remove|take|use|sell|give away|spend|"
                     r"comemos|consumo|uso|usamos|quito|quitamos|vendo|vendemos|regalamos|gasto)\s+(\d{1,4})"
                     r"(?=\s*(?:[,.?¿!]|entre todos|en total|altogether|in total|$))")
_HOMOGENEOUS = frozenset(("red","blue","yellow","green","white","black"))
_RECALL = re.compile(r"\b(?:did i|my|remember|recall|earlier|previous|where did|recuerd\w*|antes|ayer|mi|mis|dije|anterior|donde)\b")


def _keys(value):
    return frozenset(_ALIASES.get(w,w) for w in re.findall("[a-z]+",fold(value))
                     if len(w)>1 and w not in _STOP and w not in _NUMBERS)


@dataclass(frozen=True)
class Count:
    label: str
    value: int
    revision: int
    previous: int | None = None


@dataclass(frozen=True)
class Snapshot:
    revision: int
    entries: tuple[Count,...]
    source: str
    group: int


@dataclass(frozen=True)
class Evidence:
    text: str = ""
    superseded: tuple[str,...] = ()
    claims: tuple[Claim,...] = ()
    expected: int | None = None


def _counts(q):
    # Parse declarative clauses only. No numbers from a conditional suffix.
    statement = re.split(r"[.?!¿](?!\d)|\b(?:if|si|how many|cuant\w*|what|when)\b",q)[0]
    if (_CONDITIONAL.search(statement) or _EXCLUDE.search(statement) or _QUOTE.search(q)
            or "?" in q and statement==q.rstrip("?") or re.search(r"\d[.,:/-]\d",statement)):
        return ()
    matches = list(_COUNT.finditer(statement))
    if not 1 <= len(matches) <= 5:
        return ()
    if len(matches)<2 and not _REVISION.search(statement):
        return ()
    entries = []
    unit = ""
    for index, match in enumerate(matches):
        value = int(match[0]) if match[0].isdigit() else _NUMBERS[match[0]]
        end = matches[index+1].start() if index+1 < len(matches) else len(statement)
        label = []
        words = re.findall("[a-z]+",statement[match.end():end])
        if not index and len(words)>=3 and words[1] in ("of","de"):
            unit = words[0]
        for word in words:
            if word in ("of","de"):
                if not label:
                    if not unit:
                        continue
                    label.append(unit)
                label.append(word)
                continue
            if word in _STOP:
                break
            label.append(word)
        if not label:
            # Corrections such as "actually the blue packets are 7".
            prior = re.search(r"(?:the |los |las |el |la )([a-z ]{2,35}?) (?:is|are|son|es) (?:actually )?$",
                              statement[:match.start()])
            if not prior:
                return ()
            label = prior[1].split()
        key = " ".join(label)
        if len(label)>4 or not _keys(key) or any(_keys(e[0])==_keys(key) for e in entries):
            return ()
        entries.append((key,value))
    return tuple(entries)


def _match(keys,entries):
    candidates = [i for i,e in enumerate(entries) if keys <= _keys(e.label) or _keys(e.label) <= keys]
    if len(candidates)==1:
        return candidates[0]
    return None


_PLAIN = re.compile(r"(?:(?:para (?:el|la) |for (?:the )?)[a-z]+[ ,]+)?"
                    r"(?:i have|i carry|i brought|there are|we have|i packed|tengo|tenemos|hay|llevo|traigo) $")
_BARE_TOTAL = re.compile(r"(?:how many(?: are there)?|cuant[oa]s?(?: llevo| hay| tenemos| son)?|total)"
                         r"(?: in total| altogether| en total)?")
_BARE_REMAINING = re.compile(r"(?:how many(?: are)? (?:left|remaining)|cuant[oa]s? quedan)")


def _only_counts(source):
    # Preserve every unrepresented condition by default. Only omit the original
    # simple inventory when the new card covers every count in the old one.
    value = fold(source)
    prefix = _COUNT.split(value,1)[0]
    if not _PLAIN.fullmatch(prefix) or re.search(r"\b(?:but|except|must|need|pero|salvo|sin|debo)\b",value):
        return False
    parts = re.split(r"[.?!¿]+",value)
    if any(s.strip() and not _BARE_TOTAL.fullmatch(s.strip()) for s in parts[1:]):
        return False
    chunks = _COUNT.split(parts[0])[1:]
    return all(re.fullmatch(r" [a-z]+(?: (?:of |de )?[a-z]+)?(?:,? (?:and |y )?|,)?",part)
               for part in chunks)


class SessionFacts:
    """Volatile, single-owner snapshots. All old versions age out."""
    def __init__(self):
        self.revisions = deque(maxlen=24)
        self._reports = deque(maxlen=12)
        self._turn = 0
        self._current = None
        self._unresolved = set()

    def _preview(self, question):
        q = fold(question)
        fresh = new_topic(q) or re.match(r"(?:switching gears|nuevo plan|new plan)\b",q)
        active = None if fresh else self._current
        corrections = _REVISION.search(q)
        counts = _counts(q)
        if len(counts)>=2 and not corrections:
            entries = tuple(Count(k,v,self._turn+1) for k,v in counts)
            return Snapshot(self._turn+1,entries,question,self._turn+1), True
        if fresh or not (corrections or _TOTAL.search(q) or counts):
            return active, False
        if not active or not any(_keys(e.label) & _keys(q) for e in active.entries):
            # A distinct label or topic may re-open a prior set after a topic change.
            seen = set()
            matches = []
            keys = _keys(q)
            for item in reversed(self.revisions):
                if item.group in seen or item.group in self._unresolved:
                    continue
                seen.add(item.group)
                if any(keys & _keys(e.label) for e in item.entries):
                    matches.append(item)
            if len(matches)==1:
                active=matches[0]
        if corrections and len(counts)==1 and active:
            key,value = counts[0]
            index = _match(_keys(key),active.entries)
            if index is None:
                return None,False
            entries = list(active.entries)
            prior = entries[index]
            entries[index] = Count(prior.label,value,self._turn+1,prior.revision)
            return Snapshot(self._turn+1,tuple(entries),question,active.group),True
        if counts or corrections:
            return None,False
        return active,False

    def _reported(self, question):
        if not _RECALL.search(fold(question)) or new_topic(question):
            return Evidence()
        terms = _words(question)
        for when,c in reversed(self._reports):
            if self._turn-when >= 12:
                break
            if terms & _words(c.object):
                return Evidence(c.text, claims=(c,))
        return Evidence()

    def select(self, question):
        state,changed = self._preview(question)
        q = fold(question)
        if not state or changed and not any(e.previous for e in state.entries):
            return self._reported(question)
        if not changed and not (_TOTAL.search(q) and (
                any(_keys(q) & _keys(e.label) for e in state.entries) or
                re.fullmatch(r"[¿ ]*(?:and |y )?(?:how many|cuant[oa]s?|total)(?: are there| in total| altogether| quedan| hay| en total)?[? ]*",q))):
            return self._reported(question)
        expected = None
        superseded = tuple(r.source for r in self.revisions
                           if r.group==state.group and r.revision<state.revision and _only_counts(r.source))
        line = ", ".join(f"{e.label}={e.value}" for e in state.entries)
        # A check on the operands, not an answer. Restrict totals to shared
        # units or a homogeneous category with an explicit aggregate request.
        keys = [_keys(e.label) for e in state.entries]
        total = sum(e.value for e in state.entries)
        shared = frozenset.intersection(*keys) - _HOMOGENEOUS
        if _TOTAL.search(q) and (shared or all(k <= _HOMOGENEOUS for k in keys)):
            line += f". Sum={total}"
            tail = next((p.strip() for p in reversed(re.split(r"[.!?¿,]+",q)) if p.strip()), "")
            losses = _REMOVE.findall(q)
            if _BARE_TOTAL.fullmatch(tail) and not losses and len(_COUNT.findall(q))==int(changed):
                expected=total
            if (len(losses)==1 and int(losses[0])<=total and not _EXCLUDE.search(q)
                    and len(_COUNT.findall(q))==1+int(changed)):
                decrement = int(losses[0])
                line += f". If removed once: {total}-{decrement}={total-decrement}"
                if _BARE_REMAINING.fullmatch(tail):
                    expected=total-decrement
        return Evidence(line, superseded=superseded, expected=expected)

    def commit(self, question):
        if "<|" in question or len(question.encode())>1536:
            return
        state,changed = self._preview(question)
        if changed:
            self.revisions.append(state)
            self._unresolved.intersection_update(s.group for s in self.revisions)
        elif self._current and not state and _REVISION.search(fold(question)) and not new_topic(question):
            # A failed parse of a possible correction cannot revive stale values.
            self._unresolved.add(self._current.group)
        self._current=state
        self._turn+=1
        sentence = re.split(r"(?<=[.?!])\s+|¿",question,1)[0].strip()
        if sentence and len(sentence.encode())<=160 and not _COUNT.search(fold(sentence)):
            c = report(sentence,source="user")
            if c.status=="reported" and c.object:
                self._reports.append((self._turn,c))
