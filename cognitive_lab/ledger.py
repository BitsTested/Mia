"""Private experimental memory. No dependencies on the desktop profile databases.

Only the trusted operator-facing control layer may authorize changes. Never pass
a model-produced dictionary as method arguments. Each handle belongs to one
profile, with no shared memory, account lookup, network, or background tasks.
"""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import tempfile
from threading import RLock
import time
import unicodedata
import uuid


_CATEGORIES = frozenset(("semantic", "episodic", "autobiographical", "procedural", "preference"))
_SOURCES = frozenset(("user", "operator", "director", "confirmed_transcript",
                      "approved_preference", "observed_tool", "approved_method"))
_APP = 0x4D4C4142   # MLAB. No migration of any production MIA database.
_VERSION = 2
_SKIP = set(("a an and am are at do did for from how i in is it me my of or on the "
             "that to was were what which you your remember recall told "
             "a al como cómo de del el en es la las lo los me mi mis o por para que qué "
             "recuerdas un una y yo te").split())


def _consent(value):
    if value is not True:
        raise PermissionError("Explicit local authorization is required.")


def _text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or "\0" in value:
        raise ValueError("Missing or invalid text.")
    return value.strip()


def _number(value):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("Expected a finite number.")
    return float(value)


def _weight(value):
    if not 0 <= _number(value) <= 1:
        raise ValueError("Expected a value between zero and one.")
    return float(value)


def _tokens(value):
    return set(re.findall(r"[^\W_]+", unicodedata.normalize("NFC", value.casefold()))) - _SKIP


def _list(values):
    if not isinstance(values, (tuple, list)) or len(values) > 24:
        raise ValueError("Expected up to 24 entries.")
    return list(dict.fromkeys(_text(item, 96) for item in values))


def _fingerprint(value):
    # Case, numbers, negations and diacritics may distinguish actual values.
    text = " ".join(unicodedata.normalize("NFC", value).split())
    return sha256(text.encode()).hexdigest()


def _directory(root, profile):
    name = _text(profile, 128)
    if name != profile:
        raise ValueError("Expected an opaque profile ID without padding.")
    fingerprint = sha256(b"MIA lab profile 1\0" + name.encode()).hexdigest()
    folder = Path(root) / ("lab-" + fingerprint)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or (hasattr(folder, "is_junction") and folder.is_junction()):
        raise PermissionError("Private profile folder required.")
    if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise PermissionError("Use a private directory owned by the current account.")
    return folder, fingerprint


def _private(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise PermissionError("Linked or non-regular ledger file.")
    if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise PermissionError("Use an owner-only file.")


@contextmanager
def _lease(folder):
    path = folder / ".lease"
    try:
        path.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        pass
    _private(path)
    with path.open("r+b") as lock:
        if os.name == "nt":
            import msvcrt
            if path.stat().st_size == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Closing the descriptor releases the lease on both platforms.
        yield


def _validate(db, profile):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if (db.execute("PRAGMA application_id").fetchone()[0] != _APP
            or version not in (1, _VERSION)
            or [r[0] for r in db.execute("SELECT fingerprint FROM owner LIMIT 2")] != [profile]
            or db.execute("PRAGMA quick_check").fetchone()[0] != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone()):
        raise sqlite3.DatabaseError("Unrecognized, damaged or incorrectly scoped ledger.")
    return version


def _digest(path):
    digest = sha256()
    with path.open("rb") as fp:
        while chunk := fp.read(131072):
            digest.update(chunk)
    return digest.hexdigest()


def _snapshot(db, folder, profile):
    fd, fname = tempfile.mkstemp(dir=folder, suffix=".sqlite3")
    os.close(fd)
    stage = Path(fname)
    try:
        with closing(sqlite3.connect(stage)) as dest:
            db.backup(dest)
            _validate(dest, profile)
        snapshot = folder / ("snapshot-" + _digest(stage) + ".sqlite3")
        if snapshot.exists():
            _private(snapshot)
            if _digest(snapshot) != _digest(stage):
                raise sqlite3.DatabaseError("Existing backup failed its checksum.")
        else:
            os.replace(stage, snapshot)
        return snapshot
    finally:
        stage.unlink(missing_ok=True)


def _create(db, profile):
    db.executescript(f"""
        BEGIN IMMEDIATE;
        PRAGMA application_id={_APP};
        PRAGMA user_version={_VERSION};
        CREATE TABLE owner(fingerprint TEXT PRIMARY KEY);
        CREATE TABLE items(
            id TEXT NOT NULL UNIQUE, category TEXT NOT NULL, key TEXT,
            text TEXT NOT NULL, digest TEXT NOT NULL, source TEXT NOT NULL,
            confidence REAL NOT NULL, importance REAL NOT NULL, entities TEXT NOT NULL,
            created_at REAL NOT NULL, modified_at REAL NOT NULL, expires_at REAL,
            last_retrieved REAL);
        CREATE INDEX slots ON items(category,key,digest);
        CREATE TABLE history(id TEXT REFERENCES items(id) ON DELETE CASCADE,
            replaced_at REAL NOT NULL, old_text TEXT NOT NULL, source TEXT NOT NULL);
        CREATE INDEX versions ON history(id);
        CREATE TABLE edges(
            origin TEXT REFERENCES items(id) ON DELETE CASCADE,
            target TEXT REFERENCES items(id) ON DELETE CASCADE,
            PRIMARY KEY(origin,target), CHECK(origin<>target));
    """)
    with db:
        db.execute("INSERT INTO owner VALUES (?)", (profile,))


class Ledger:
    """A bounded-query local store. Use a trusted, app-private root directory."""

    def __init__(self, root, profile, *, clock=time.time, use_fts=True):
        self.folder, self._fingerprint = _directory(root, profile)
        self.path = self.folder / "ledger.sqlite3"
        self._clock = clock
        self._lock = RLock()
        self._lease = _lease(self.folder)
        self._lease.__enter__()
        self._db = None
        try:
            new = not self.path.exists()
            if new:
                self.path.touch(mode=0o600, exist_ok=False)
            _private(self.path)
            db = self._db = sqlite3.connect(self.path, timeout=1, check_same_thread=False)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("PRAGMA temp_store=MEMORY")
            if new:
                _create(db, self._fingerprint)
            if _validate(db, self._fingerprint) == 1:
                _snapshot(db, self.folder, self._fingerprint)
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("ALTER TABLE items ADD COLUMN last_retrieved REAL")
                    db.execute(f"PRAGMA user_version={_VERSION}")
            self.fts = False
            if use_fts:
                try:
                    db.execute("CREATE VIRTUAL TABLE temp.words USING fts5(tokens, tokenize='unicode61 remove_diacritics 0')")
                except sqlite3.OperationalError as error:
                    if "no such module: fts5" not in str(error):
                        raise
                else:
                    self.fts = True
                    with db:
                        for row in db.execute("SELECT rowid,* FROM items"):
                            self._index(row)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        with self._lock:
            if self._lease is not None:
                try:
                    if self._db is not None:
                        self._db.close()
                finally:
                    self._lease.__exit__(None, None, None)
                    self._lease = None

    def backup(self, *, authorized=False):
        _consent(authorized)
        with self._lock:
            _validate(self._db, self._fingerprint)
            return _snapshot(self._db, self.folder, self._fingerprint)

    @staticmethod
    def restore(root, profile, snapshot, *, authorized=False):
        """Restore a closed profile. Preserve any previous bytes for recovery."""
        _consent(authorized)
        folder, fingerprint = _directory(root, profile)
        live, source = folder / "ledger.sqlite3", Path(snapshot)
        if source.parent.resolve() != folder.resolve():
            raise PermissionError("Backup must belong to this profile.")
        with _lease(folder):
            _private(source)
            if source.name != "snapshot-" + _digest(source) + ".sqlite3":
                raise ValueError("Bad snapshot digest.")
            # Do not pair an old recovery journal with the restored file.
            if any((folder / ("ledger.sqlite3-" + s)).exists() for s in ("journal", "shm", "wal")):
                raise sqlite3.DatabaseError("Pending journal. Recover the original ledger first.")
            fd, name = tempfile.mkstemp(dir=folder, suffix=".sqlite3")
            os.close(fd)
            stage = Path(name)
            try:
                shutil.copyfile(source, stage)
                if source.name != "snapshot-" + _digest(stage) + ".sqlite3":
                    raise ValueError("Snapshot changed during restore.")
                with closing(sqlite3.connect(stage)) as test:
                    test.execute("PRAGMA trusted_schema=OFF")
                    _validate(test, fingerprint)
                previous = None
                if live.exists() or live.is_symlink():
                    _private(live)
                    previous = folder / ("quarantine-" + uuid.uuid4().hex + ".sqlite3")
                    previous.touch(mode=0o600, exist_ok=False)
                    shutil.copyfile(live, previous)
                    if _digest(previous) != _digest(live):
                        raise OSError("Could not preserve the old file.")
                os.replace(stage, live)
                return previous
            finally:
                stage.unlink(missing_ok=True)

    @staticmethod
    def _terms(row):
        return _tokens(" ".join([row["text"], row["key"] or "", *json.loads(row["entities"])]))

    def _index(self, row):
        if self.fts:
            self._db.execute("INSERT INTO words(rowid,tokens) VALUES(?,?)",
                             (row["rowid"], " ".join(sorted(self._terms(row)))))

    def _remove(self, row, *, index_only=False):
        if self.fts:
            self._db.execute("DELETE FROM words WHERE rowid=?", (row["rowid"],))
        if not index_only:
            self._db.execute("DELETE FROM items WHERE id=?", (row["id"],))

    def _get(self, rid, now):
        return self._db.execute(
            "SELECT rowid,* FROM items WHERE id=? AND (expires_at IS NULL OR expires_at>?)",
            (rid, now)).fetchone()

    def _peers(self, row, now, *, first=False):
        if row["key"] is None:
            return []
        return self._db.execute("""
            SELECT rowid,* FROM items WHERE category=? AND key=? AND id<>?
               AND (expires_at IS NULL OR expires_at>?) LIMIT ?""",
            (row["category"], row["key"], row["id"], now, 1 if first else -1)).fetchall()

    def _project(self, row, now):
        value = dict(row)
        value.pop("digest")
        value.pop("rowid")
        value["entities"] = json.loads(value["entities"])
        value["status"] = "conflict" if self._peers(row, now, first=True) else "confirmed"
        value["verification"] = "operator_authorized"
        value["retention"] = "until_expiry" if row["expires_at"] is not None else "until_forgotten"
        value["related"] = [r[0] for r in self._db.execute("""
            SELECT target FROM edges JOIN items ON items.id=edges.target
              WHERE origin=? AND (expires_at IS NULL OR expires_at>?) ORDER BY target""", (row["id"], now))]
        return value

    def inspect(self, rid):
        with self._lock:
            now = _number(self._clock())
            row = self._get(rid, now)
            if row is None:
                return None
            value = self._project(row, now)
            value["history"] = [dict(r) for r in self._db.execute(
                "SELECT old_text,source,replaced_at FROM history WHERE id=? ORDER BY rowid", (rid,))]
            return value

    def records(self):
        with self._lock:
            now = _number(self._clock())
            return [self._project(row, now) for row in self._db.execute("""
                SELECT rowid,* FROM items WHERE expires_at IS NULL OR expires_at>?
                ORDER BY modified_at DESC,rowid DESC""", (now,))]

    def save(self, text, *, authorized=False, category="semantic", key=None, source="user",
             confidence=1.0, importance=0.5, entities=(), related=(), expires_at=None):
        _consent(authorized)
        if category not in _CATEGORIES or source not in _SOURCES:
            raise ValueError("Unsupported category or evidence source.")
        value = _text(text, 2000)
        slot = None if key is None else _text(key, 128)
        labels, links = _list(entities), _list(related)
        certainty, weight = _weight(confidence), _weight(importance)
        digest = _fingerprint(value)
        with self._lock, self._db as db:
            now = _number(self._clock())
            if expires_at is not None and _number(expires_at) <= now:
                raise ValueError("Expiration must be in the future.")
            db.execute("BEGIN IMMEDIATE")
            if any(self._get(i, now) is None for i in links):
                raise ValueError("Relationship target unavailable.")
            old = db.execute("""SELECT id,expires_at FROM items WHERE category=? AND key IS ?
                AND digest=? AND (expires_at IS NULL OR expires_at>?)""",
                (category, slot, digest, now)).fetchone()
            if old:
                # Deduplicate without extending an existing retention period.
                if expires_at is not None and (old[1] is None or expires_at < old[1]):
                    db.execute("UPDATE items SET expires_at=? WHERE id=?", (expires_at, old[0]))
                return old[0]
            rid = uuid.uuid4().hex
            db.execute("""INSERT INTO items
                (id,category,key,text,digest,source,confidence,importance,entities,created_at,modified_at,expires_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (rid, category, slot, value, digest, source, certainty, weight, json.dumps(labels), now, now, expires_at))
            db.executemany("INSERT INTO edges VALUES(?,?)", ((rid, target) for target in links))
            self._index(self._get(rid, now))
            return rid

    def correct(self, rid, text, *, authorized=False, entities=()):
        _consent(authorized)
        value = _text(text, 2000)
        labels = _list(entities)
        with self._lock, self._db as db:
            now = _number(self._clock())
            db.execute("BEGIN IMMEDIATE")
            old = self._get(rid, now)
            if old is None:
                raise KeyError("Unknown or expired record.")
            digest = _fingerprint(value)
            if db.execute("""SELECT 1 FROM items WHERE category=? AND key IS ?
                            AND digest=? AND id<>? AND (expires_at IS NULL OR expires_at>?) LIMIT 1""",
                          (old["category"], old["key"], digest, rid, now)).fetchone():
                raise ValueError("An active record already has this value.")
            if old["digest"] == digest:
                return rid
            db.execute("INSERT INTO history VALUES(?,?,?,?)", (rid, now, old["text"], old["source"]))
            self._remove(old, index_only=True)
            db.execute("""UPDATE items SET text=?,digest=?,source='user_correction',entities=?,
                        modified_at=?,last_retrieved=NULL WHERE id=?""",
                       (value, digest, json.dumps(labels), now, rid))
            self._index(self._get(rid, now))
            return rid

    def resolve(self, rid, *, authorized=False):
        """Explicitly keep only this member of a conflicting slot."""
        _consent(authorized)
        with self._lock, self._db as db:
            db.execute("BEGIN IMMEDIATE")
            now = _number(self._clock())
            chosen = self._get(rid, now)
            if chosen is None:
                raise KeyError("Unknown or expired record.")
            peers = self._peers(chosen, now)
            for peer in peers:
                self._remove(peer)
            return len(peers)

    def forget(self, rid, *, authorized=False):
        _consent(authorized)
        with self._lock, self._db as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT rowid,id FROM items WHERE id=?", (rid,)).fetchone()
            if old:
                self._remove(old)
            return old is not None

    def purge_expired(self, *, authorized=False):
        _consent(authorized)
        with self._lock, self._db as db:
            db.execute("BEGIN IMMEDIATE")
            expired = db.execute("SELECT rowid,id FROM items WHERE expires_at<=?", (_number(self._clock()),)).fetchall()
            for row in expired:
                self._remove(row)
            return len(expired)

    def search(self, query, *, limit=5, record_access=False):
        """Shortlist lexical candidates, rank metadata, never expose superseded text."""
        if type(limit) is not int or not 1 <= limit <= 32 or type(record_access) is not bool:
            raise ValueError("Invalid retrieval options.")
        terms = _tokens(_text(query, 4096))
        if not terms:
            return []
        with self._lock, self._db as db:
            now = _number(self._clock())
            if self.fts and len(terms) <= 48:
                match = " OR ".join('"' + t + '"' for t in sorted(terms))
                rows = db.execute("""SELECT items.rowid,items.* FROM items JOIN words
                    ON words.rowid=items.rowid WHERE words MATCH ?
                    AND (expires_at IS NULL OR expires_at>?)
                    ORDER BY rank,items.modified_at DESC,items.rowid DESC LIMIT 128""", (match, now))
            else:
                rows = db.execute("""SELECT rowid,* FROM items
                    WHERE expires_at IS NULL OR expires_at>?""", (now,))
            best = []
            for row in rows:
                common = terms & self._terms(row)
                if not common:
                    continue
                age_days = max(0, now - row["modified_at"]) / 86400
                score = (0.78 * len(common) / len(terms) + 0.12 * row["importance"]
                         + 0.06 * row["confidence"] + 0.04 / (1 + age_days))
                best.append((score, row))
                best.sort(key=lambda pair: (pair[0], pair[1]["modified_at"], pair[1]["rowid"]), reverse=True)
                del best[limit:]
            results = []
            for score, row in best:
                hit = self._project(row, now)
                hit["score"] = round(score, 6)
                if record_access:
                    db.execute("UPDATE items SET last_retrieved=? WHERE id=?", (now, row["id"]))
                    hit["last_retrieved"] = now
                results.append(hit)
            return results


def launch_inspector(ledger, master=None):
    """Open a local review window only on operator request. Caller owns mainloop."""
    import tkinter as tk
    from tkinter import messagebox, simpledialog, ttk

    window = tk.Toplevel(master) if master is not None else tk.Tk()
    window.title("MIA lab memory · " + ledger.folder.name[:14])
    ttk.Label(window, text="Active records in this lab profile. Backups are separate.").pack(pady=5)
    listing = ttk.Treeview(window, columns=("category", "status", "text"),
                           show="headings", height=8, selectmode="browse")
    for col, width in (("category", 140), ("status", 100), ("text", 430)):
        listing.column(col, width=width)
        listing.heading(col, text=col.capitalize())
    listing.pack(expand=True, fill="both")
    details = tk.Text(window, height=15, width=84, wrap="word", state="disabled")
    details.pack(expand=True, fill="both")
    controls = ttk.Frame(window)
    controls.pack(pady=5)
    shown = None

    def display(*_):
        nonlocal shown
        selection = listing.selection()
        shown = ledger.inspect(selection[0]) if selection else None
        details.configure(state="normal")
        details.delete("1.0", "end")
        if shown:
            details.insert("end", json.dumps(shown, indent=2, ensure_ascii=False))
        details.configure(state="disabled")

    def refresh():
        listing.delete(*listing.get_children())
        for row in ledger.records():
            listing.insert("", "end", iid=row["id"], values=(row["category"], row["status"], row["text"][:80]))
        display()

    def change(*, delete=False):
        row = shown
        if not row:
            return
        if delete:
            if not messagebox.askyesno("Forget", "Remove this record and its corrections from the live ledger?",
                                       parent=window, default="no"):
                return
        else:
            replacement = simpledialog.askstring("Correct", "Replace text and clear previous search aliases",
                                                  initialvalue=row["text"], parent=window)
            if replacement is None:
                return
        try:
            with ledger._lock:
                if ledger.inspect(row["id"]) != row:
                    raise ValueError("Record changed. Review it again before editing.")
                if delete:
                    ledger.forget(row["id"], authorized=True)
                else:
                    ledger.correct(row["id"], replacement, authorized=True)
        except (ValueError, KeyError, sqlite3.Error) as exc:
            messagebox.showerror("Cannot change memory", str(exc), parent=window)
        refresh()

    listing.bind("<<TreeviewSelect>>", display)
    for text, action in (("Refresh", refresh), ("Correct", change), ("Forget", lambda: change(delete=True))):
        ttk.Button(controls, text=text, command=action).pack(side="left", padx=5)
    refresh()
    return window
