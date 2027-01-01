"""Local memory schema and conservative bilingual fact interpretation."""
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import re
import sqlite3
import unicodedata


def memory_key(text):
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())


def general_path(owner_path):
    return Path(owner_path).parent / "memory" / "general" / "memory.sqlite3"


def prepare_profile_storage(owner_path):
    """Back up the existing local collection before enabling additive metadata."""
    from mia_maintenance import backup_profiles, stamp
    from mia_update import update_lock, write_atomic

    owner_path = Path(owner_path)
    control = owner_path.parent / "memory"
    control.mkdir(parents=True, exist_ok=True)
    marker = control / "profile-schema-v1"
    if marker.is_symlink():
        raise ValueError("Memory migration marker must be a regular file.")
    if marker.is_file():
        return
    with update_lock(control) as scratch:
        if marker.is_file():
            return
        snapshots = owner_path.parent / "backups" / "memory-migration" / stamp()
        backup_profiles(owner_path, snapshots)
        write_atomic(marker, b"profile-schema-v1\n", scratch)


@dataclass(frozen=True)
class Fact:
    subject: str
    relation: str
    value: str
    actor: str | None = None


OWNERS = {"my":"operator", "mi":"operator", "your":"mia", "tu":"mia",
          "his":"third_party", "her":"third_party", "their":"third_party", "su":"third_party"}
TOPICS = {"color":"color", "colour":"color", "drink":"drink", "beverage":"drink",
          "bebida":"drink", "food":"food", "comida":"food", "book":"book", "libro":"book",
          "exercise":"exercise", "ejercicio":"exercise"}
TOPIC = "|".join(TOPICS)
PERSON = r"[^\W\d_]+(?:[ -][^\W\d_]+){0,3}"
OWNERSHIP = "|".join(OWNERS)


def person_subject(value):
    normalized = memory_key(value)
    return "mia" if normalized == "mia" else "person:" + normalized


def preference(text, is_query=False):
    """Parse only supported personal preference clauses."""
    text = text.strip(" ¿?¡!.")
    if is_query:
        # Strip only an explicit, final language instruction, not arbitrary
        # additional questions or requests for JSON, explanation, etc.
        text = re.sub(r"[?!.;,]\s*(?:(?:reply|respond|answer) in (?:english|spanish)|(?:responde|contesta) en (?:ingl[eé]s|espa[nñ]ol))$", "", text, flags=re.I).strip(" ¿?¡!.")
        patterns = (
            rf"(?:what(?:'s| is)|do you (?:know|remember)|remind me(?: of)?) (?P<owner>{OWNERSHIP}) favou?rite (?P<topic>{TOPIC})(?: now)?",
            rf"(?:which|what) (?P<topic>{TOPIC}) do (?P<speaker>I|you) (?:like (?:the )?most|prefer)",
            rf"(?:which|what) (?P<topic>{TOPIC}) is (?P<owner>{OWNERSHIP}) favou?rite(?: now)?",
            rf"(?:qu[eé]|cu[aá]l) (?P<topic>{TOPIC}) (?P<owner>me|te) gusta m[aá]s",
            rf"(?:cu[aá]l es|qu[eé] sabes de|recu[eé]rdame|recuerdas|te acuerdas de) (?P<owner>{OWNERSHIP}) (?P<topic>{TOPIC}) favorit[oa](?: ahora)?",
            rf"(?:what(?:'s| is)) (?P<person>{PERSON})['’]s favou?rite (?P<topic>{TOPIC})",
            rf"(?:cu[aá]l es (?:el|la)|qu[eé] sabes (?:del|de el|de la)) (?P<topic>{TOPIC}) favorit[oa] de (?P<person>{PERSON})",
        )
    else:
        patterns = (
            rf"(?P<owner>{OWNERSHIP}) favou?rite (?P<topic>{TOPIC}) is (?P<value>.+)",
            rf"(?P<owner>{OWNERSHIP}) (?P<topic>{TOPIC}) favorit[oa] es (?P<value>.+)",
            rf"(?P<person>{PERSON})['’]s favou?rite (?P<topic>{TOPIC}) is (?P<value>.+)",
            rf"(?:el|la) (?P<topic>{TOPIC}) favorit[oa] de (?P<person>{PERSON}) es (?P<value>.+)",
        )
    for pattern in patterns:
        match = re.fullmatch(pattern, text, re.I)
        if not match:
            continue
        parts = match.groupdict()
        if "person" in parts:
            subject = person_subject(parts["person"])
        elif "speaker" in parts:
            subject = "operator" if parts["speaker"].casefold() == "i" else "mia"
        else:
            owner = parts["owner"].casefold()
            subject = {"me": "operator", "te": "mia"}.get(owner) or OWNERS[owner]
        return Fact(subject, "favorite_" + TOPICS[parts["topic"].casefold()], parts.get("value", "").strip())
    return None


def personal_identity_fact(text):
    """Recognize a narrow identity assertion from the original operator's viewpoint.

    Preserve the supplied value as testimony, never derive a birthday from age.
    This parser also works on legacy saved text without rewriting the database.
    """
    statement=text.strip(" .!¡")
    match=re.fullmatch(r"(my|your) (?:birthday|birth date|date of birth) is (.+)",statement,re.I)
    if not match:
        match=re.fullmatch(r"(mi|tu) (?:cumplea[ñn]os|fecha de nacimiento) es (.+)",statement,re.I)
    if match:
        value=match[2].strip()
        if 1<=len(value)<=80 and not re.search(r"[?;!\r\n]",value):
            return Fact(OWNERS[match[1].casefold()],"birthday",value)
    match=re.fullmatch(r"(i|you) (?:was|were) born (?:on )?(.+)",statement,re.I)
    if match and 1<=len(match[2])<=80 and not re.search(r"[?;!\r\n]",match[2]):
        return Fact("operator" if match[1].casefold()=="i" else "mia","birthday",match[2].strip())
    match=re.fullmatch(r"(?:yo )?nac[ií] el (.+)",statement,re.I)
    if match and 1<=len(match[1])<=80 and not re.search(r"[?;!\r\n]",match[1]):
        return Fact("operator","birthday",match[1].strip())
    # Identity names can contain initials, hyphens and apostrophes. Keep
    # the broader grammar local to explicit name assertions, not preferences.
    name_part = r"[^\W\d_]+(?:[-'’][^\W\d_]+)*\.?"
    identity_name = rf"{name_part}(?: +{name_part}){{0,7}}"
    match=re.fullmatch(rf"(?:my (?:full )?name is|mi nombre (?:completo )?es|me llamo) ({identity_name})",statement,re.I)
    if match and re.match(r"^(?:not|never|no|nunca)\b",match[1],re.I):
        return None
    if match:
        return Fact("operator","personal_name",match[1])
    match=re.fullmatch(rf"(?:that['’]s not what i named you[.!,: ]+)?i am ({PERSON})\s*,?\s+your creator(?:\s*,?\s*(?:and )?your full name is metacognitive intelligent architecture)?",statement,re.I)
    if match:
        return Fact("operator","personal_name",match[1])
    return None


def interpret_fact(text):
    normalized = memory_key(text).strip(" .!¡")
    if re.fullmatch(r"(?:i am your (?:creator|developer|programmer)|i (?:created|made|developed|programmed) you|(?:yo )?soy tu (?:creador[a]?|programador[a]?|desarrollador[a]?)|(?:yo )?te (?:cree|programe|desarrolle))", normalized):
        return Fact("mia", "created_by", "", "speaker")
    if re.fullmatch(r"(?:the project owner and chatgpt collaborated in your creation|el propietario del proyecto y chatgpt colaboraron en tu creacion)", normalized):
        return Fact("mia", "created_by", "", "owner_and_chatgpt")
    match = re.fullmatch(r"(?:you were (?:created|developed|programmed) by|mia was (?:created|developed|programmed) by|fuiste (?:cread[oa]|desarrollad[oa]|programad[oa]) por|mia fue cread[oa] por)\s+(.+)", text.strip(" .!¡"), re.I)
    if match:
        # Preserve the spelling of explicitly supplied names.
        return Fact("mia", "created_by", match[1], "named")
    # An explicit named creator statement may accompany the canonical name.
    # Preserve the operator's words and provenance; never treat testimony as verified.
    match = re.fullmatch(
        rf"(?:that['’]s not what i named you[.!,: ]+)?i am ({PERSON})\s*,?\s+your creator\s*,?\s*(?:and )?your full name is metacognitive intelligent architecture",
        text.strip(" .!¡"), re.I)
    if match:
        return Fact("mia","created_by",match[1],"named")
    return personal_identity_fact(text) or preference(text) or Fact("unspecified", "statement", text)


SCHEMA = """
CREATE TABLE IF NOT EXISTS memory_metadata (
    memory_id INTEGER PRIMARY KEY,
    scope TEXT NOT NULL CHECK(scope IN ('profile','general')),
    source_profile TEXT NOT NULL,
    subject TEXT NOT NULL,
    relationship TEXT NOT NULL,
    value TEXT NOT NULL,
    actor TEXT,
    original_statement TEXT NOT NULL,
    created_at TEXT,
    modified_at TEXT,
    provenance TEXT NOT NULL,
    verification TEXT NOT NULL
)
"""


_DAY_NAMES = {
    name: index
    for days in (("monday","tuesday","wednesday","thursday","friday","saturday","sunday"),
                 ("lunes","martes","miercoles","jueves","viernes","sabado","domingo"))
    for index, name in enumerate(days)
}
_DATE_SPAN = r"(?:today|earlier today|yesterday|hoy|hoy temprano|ayer|\d{4}-\d{2}-\d{2}|\d{1,3} days? ago|hace \d{1,3} dias?|last (?:%s)|(?:%s) pasad[oa])" % (
    "|".join(_DAY_NAMES), "|".join(_DAY_NAMES))
_DATE_RECALL_EN = re.compile(
    r"(?:(?:can|could) you |please )?(?:remind me )?(?:what (?:did i (?:tell you|say|share|mention|ask you to save)|"
    r"i (?:told you|said|shared|mentioned|asked you to save))|what do you remember (?:me saying|that i said))"
    r" (?:on )?(?P<when>"+_DATE_SPAN+r")")
_DATE_RECALL_ES = re.compile(
    r"(?:(?:me puedes |puedes )?recordar(?:me)? |recuerdame )?(?:que (?:te (?:dije|conte|comente|mencione|comparti)|"
    r"dije|te pedi guardar)|de que te hable) (?:el )?(?P<when>"+_DATE_SPAN+r")")


def dated_recall_request(message, today):
    """Return the user's requested local day and language for explicit date recall."""
    text = memory_key(message).strip("¿?¡!., ")
    for pattern, language in ((_DATE_RECALL_EN,"en"),(_DATE_RECALL_ES,"es")):
        match = pattern.fullmatch(text)
        if match is None:
            continue
        value = match["when"]
        if value in ("today","earlier today","hoy","hoy temprano"):
            return today, language
        if value in ("yesterday","ayer"):
            return today-timedelta(days=1), language
        day_name = next((part for part in value.split() if part in _DAY_NAMES), None)
        if day_name is not None:
            return today-timedelta(days=(today.weekday()-_DAY_NAMES[day_name]) % 7 or 7), language
        try:
            if "-" in value:
                return date.fromisoformat(value), language
            count = int(re.search(r"\d+",value)[0])
            return today-timedelta(days=count), language
        except (OverflowError, ValueError):
            return None, language
    return None


class MemoryMetadata:
    def __init__(self, db, profile_id, scope="profile"):
        self.db = db
        self.profile_id = profile_id
        self.scope = scope
        with db:
            db.execute(SCHEMA)
            rows = db.execute("""
                SELECT m.id,m.text FROM memories m LEFT JOIN memory_metadata d ON d.memory_id=m.id
                WHERE d.memory_id IS NULL OR d.original_statement<>m.text
            """).fetchall()
            for key, statement in rows:
                self.save(key, statement, "legacy_profile_record", historic=True)
            db.execute("DELETE FROM memory_metadata WHERE memory_id NOT IN (SELECT id FROM memories)")

    def save(self, key, statement, provenance="explicit_user_statement", *, historic=False):
        fact = interpret_fact(statement)
        self.db.execute("""
            INSERT INTO memory_metadata VALUES(?,?,?,?,?,?,?,?,
                CASE WHEN ? THEN NULL ELSE CURRENT_TIMESTAMP END,
                CASE WHEN ? THEN NULL ELSE CURRENT_TIMESTAMP END,?, 'unverified')
            ON CONFLICT(memory_id) DO UPDATE SET subject=excluded.subject,
                relationship=excluded.relationship,value=excluded.value,actor=excluded.actor,
                original_statement=excluded.original_statement,modified_at=excluded.modified_at,
                provenance=excluded.provenance,verification=excluded.verification
            """, (key, self.scope, self.profile_id, fact.subject, fact.relation, fact.value,
                  fact.actor, statement, historic, historic, provenance))

    def remove(self, key):
        self.db.execute("DELETE FROM memory_metadata WHERE memory_id=?", (key,))

    def correct_private_fact(self, fact, statement):
        """Replace conflicting values for one explicitly identified private fact."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows = self.db.execute("""
                SELECT m.id, m.text FROM memories m
                JOIN memory_metadata d ON d.memory_id=m.id AND d.original_statement=m.text
                WHERE d.scope='profile' AND d.source_profile=? AND d.subject=? AND d.relationship=?
                ORDER BY m.id
            """, (self.profile_id, fact.subject, fact.relation)).fetchall()
            if not rows:
                return 0
            # Preserve an exact existing row if possible to honor the text uniqueness constraint.
            retained = next((row for row in rows if row["text"] == statement), rows[0])
            entry = retained["id"]
            if retained["text"] != statement:
                self.db.execute("UPDATE memories SET text=? WHERE id=?", (statement, entry))
            if len(rows) > 1 or retained["text"] != statement:
                self.save(entry, statement, "explicit_user_correction")
            for row in rows:
                if row["id"] != entry:
                    self.db.execute("DELETE FROM memories WHERE id=?", (row["id"],))
                    self.remove(row["id"])
            return len(rows)

    def saved_on(self, day, limit=10):
        """Read current, explicitly saved profile records within the local day."""
        def utc_boundary(local_day):
            return datetime.combine(local_day,time.min).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        low, high = utc_boundary(day), utc_boundary(day+timedelta(days=1))
        return self.db.execute("""
            SELECT d.original_statement FROM memory_metadata d JOIN memories m ON m.id=d.memory_id
            WHERE d.scope='profile' AND d.source_profile=? AND m.text=d.original_statement
              AND COALESCE(d.modified_at,d.created_at)>=? AND COALESCE(d.modified_at,d.created_at)<?
            ORDER BY COALESCE(d.modified_at,d.created_at),m.id LIMIT ?
        """,(self.profile_id,low,high,limit)).fetchall()

    def records(self, relationship):
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM memory_metadata WHERE relationship=? ORDER BY memory_id DESC", (relationship,))]


class GeneralMemory:
    def __init__(self, path):
        self.path = Path(path)

    def records(self, relationship):
        if not self.path.is_file():
            return []
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            if relationship is None:
                return [dict(row) for row in db.execute("SELECT * FROM memory_metadata ORDER BY memory_id DESC")]
            return [dict(row) for row in db.execute(
                "SELECT * FROM memory_metadata WHERE relationship=? ORDER BY memory_id DESC", (relationship,))]

    def search(self, query, limit=4):
        from mia_context import rank_records

        rows = [{"text": row["original_statement"], "subject":row["subject"],
                 "provenance":"owner_authorized_shared"}
                for row in self.records(None)]
        return rank_records(query, rows, "text", limit=limit)

    def edit(self, statement, source_profile, *, remove=False):
        if source_profile != "owner":
            raise PermissionError("Only the Owner profile can edit shared memory.")
        if remove and not self.path.is_file():
            return False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS memories(id INTEGER PRIMARY KEY AUTOINCREMENT,text TEXT UNIQUE NOT NULL)")
            metadata = MemoryMetadata(db, source_profile, "general")
            with db:
                if remove:
                    key = db.execute("SELECT id FROM memories WHERE text=?", (statement,)).fetchone()
                    if key is None:
                        return False
                    db.execute("DELETE FROM memories WHERE id=?", key)
                    metadata.remove(key[0])
                else:
                    if db.execute("SELECT COUNT(*) FROM memories").fetchone()[0] >= 1000:
                        raise ValueError("Shared memory is full.")
                    cursor = db.execute("INSERT OR IGNORE INTO memories(text) VALUES(?)", (statement,))
                    if cursor.rowcount:
                        metadata.save(cursor.lastrowid, statement, "owner_authorized_shared")
        return True
