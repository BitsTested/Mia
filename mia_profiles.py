"""Local profile registry. Profile names are supplied on-device, never in source code."""
import re
import sqlite3
import uuid
from pathlib import Path
from contextlib import closing

class ProfileRegistry:
    def __init__(self, owner_path):
        self.owner_path=Path(owner_path)
        self.directory=self.owner_path.parent/"profiles"
        self.owner_path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db:
            db.execute("CREATE TABLE IF NOT EXISTS desktop_profiles(id TEXT PRIMARY KEY,name TEXT NOT NULL COLLATE NOCASE UNIQUE)")
            db.execute("INSERT OR IGNORE INTO desktop_profiles VALUES('owner','Owner')")
            db.commit()

    def connect(self):
        return sqlite3.connect(self.owner_path,timeout=5)

    def list(self):
        with closing(self.connect()) as db:
            return [{"id":key,"name":name} for key,name in db.execute("SELECT id,name FROM desktop_profiles ORDER BY CASE WHEN id='owner' THEN 0 ELSE 1 END,name")]

    def name(self,key):
        for item in self.list():
            if item["id"]==key:
                return item["name"]
        raise ValueError("Unknown profile.")

    def path(self,key):
        self.name(key)
        if key=="owner":
            return self.owner_path
        if not re.fullmatch(r"[a-f0-9]{32}",key):
            raise ValueError("Invalid profile identifier.")
        return self.directory/(key+".sqlite3")

    @staticmethod
    def clean(name):
        name=" ".join(name.split())
        if not 1<=len(name)<=40 or not all(c.isalpha() or c.isdigit() or c in " -'." for c in name):
            raise ValueError("Use a name of 1–40 letters, numbers, spaces or ordinary name punctuation.")
        return name

    def create(self,name):
        name=self.clean(name)
        key=uuid.uuid4().hex
        with closing(self.connect()) as db:
            if db.execute("SELECT COUNT(*) FROM desktop_profiles").fetchone()[0]>=20:
                raise ValueError("Profile limit reached.")
            try:
                db.execute("INSERT INTO desktop_profiles VALUES(?,?)",(key,name))
                db.commit()
            except sqlite3.IntegrityError:
                raise ValueError("A profile with that name already exists.") from None
        return key

    def rename(self,key,name):
        self.name(key)
        name=self.clean(name)
        with closing(self.connect()) as db:
            try:
                db.execute("UPDATE desktop_profiles SET name=? WHERE id=?",(name,key))
                db.commit()
            except sqlite3.IntegrityError:
                raise ValueError("A profile with that name already exists.") from None
