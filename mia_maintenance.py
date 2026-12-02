"""Local maintenance for MIA. No third-party packages, no elevated privileges."""
import argparse
import json
import re
import shutil
import sqlite3
import stat
import sys
import tempfile
import time
import uuid
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.request import Request, build_opener, HTTPRedirectHandler

BASE = Path.home() / ".mia"
DATABASE = BASE / "mind.sqlite3"
BACKUPS = BASE / "backups"
COMMIT_URL = "https://api.github.com/repos/BitsTested/Mia/commits/mia%2Fcognitive-core-v1"
ARCHIVE_URL = "https://codeload.github.com/BitsTested/Mia/zip/"
MAX_DOWNLOAD = 40 * 1024 * 1024
MAX_EXTRACTED = 100 * 1024 * 1024
REQUIRED = {"mia_mind.py", "mia_cognition.py", "Start-MIA.cmd", "README.md"}
RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{prefix}{n}" for prefix in ("COM", "LPT") for n in range(1, 10)}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8]

def backup_database(source=DATABASE, directory=BACKUPS):
    source, directory = Path(source), Path(directory)
    if not source.is_file():
        return None
    directory.mkdir(parents=True, exist_ok=True)
    final = directory / ("mind-" + stamp() + ".sqlite3")
    temporary = final.with_suffix(".partial")
    deadline = time.monotonic() + 30
    def progress(status, remaining, total):
        if time.monotonic() > deadline:
            raise TimeoutError("Database backup timed out; close MIA and retry.")
    try:
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)) as src:
            with closing(sqlite3.connect(temporary)) as dst:
                src.backup(dst, pages=128, progress=progress, sleep=0.1)
                if dst.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                    raise ValueError("Backup did not pass SQLite integrity check.")
        temporary.rename(final)
        return final
    finally:
        temporary.unlink(missing_ok=True)

def request_bytes(url, limit):
    opener = build_opener(NoRedirect())
    request = Request(url, headers={"User-Agent": "MIA-maintenance/1.0", "Accept": "application/json" if url == COMMIT_URL else "application/zip"})
    with opener.open(request, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Download exceeded size limit.")
    return data

def get_commit():
    sha = json.loads(request_bytes(COMMIT_URL, 2 * 1024 * 1024))["sha"]
    if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("Invalid commit identifier.")
    return sha

def safe_extract(archive, target, sha):
    target = Path(target)
    seen = set()
    files = set()
    total = 0
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        if len(entries) > 1000:
            raise ValueError("Too many archive entries.")
        expected = "Mia-" + sha
        for entry in entries:
            name = entry.filename
            raw = name.rstrip("/").split("/")
            if not raw or raw[0].casefold() != expected.casefold():
                raise ValueError("Unexpected archive root.")
            if any(not re.fullmatch(r"[A-Za-z0-9._ -]+", p) or p in (".", "..") or p.endswith((".", " ")) or p.split(".")[0].upper() in RESERVED for p in raw):
                raise ValueError("Unsafe archive path.")
            if entry.flag_bits & 1:
                raise ValueError("Encrypted archive entry.")
            mode = stat.S_IFMT(entry.external_attr >> 16)
            if mode not in (0, stat.S_IFDIR, stat.S_IFREG):
                raise ValueError("Unsupported archive entry type.")
            parts = raw[1:]
            if not parts:
                if not entry.is_dir():
                    raise ValueError("Invalid archive root entry.")
                continue
            rel = PurePosixPath(*parts).as_posix()
            folded = rel.casefold()
            if folded in seen:
                raise ValueError("Duplicate archive path.")
            seen.add(folded)
            dest = target.joinpath(*parts)
            if entry.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            if any(p.casefold() in {".git", ".mia", ".env"} or p.casefold().endswith((".db", ".sqlite3", ".sqlite3-wal", ".sqlite3-shm")) for p in parts):
                raise ValueError("Unexpected private data in source archive.")
            total += entry.file_size
            if total > MAX_EXTRACTED:
                raise ValueError("Expanded archive exceeds size limit.")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(entry) as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=65536)
            files.add(rel)
        if not REQUIRED <= files:
            raise ValueError("Archive does not contain the required MIA files.")

def stage_update(install_dir, source=DATABASE, backups=BACKUPS):
    install_dir = Path(install_dir).resolve()
    sha = get_commit()
    # Existing install is never overwritten. A new sibling is a deliberate rollback point.
    destination = install_dir.parent / ("MIA-" + sha[:12])
    if destination == install_dir or destination.exists():
        return destination, None, False
    backup = backup_database(source, backups)
    with tempfile.TemporaryDirectory(prefix=".mia-stage-", dir=install_dir.parent) as folder:
        scratch = Path(folder)
        archive = scratch / "source.zip"
        archive.write_bytes(request_bytes(ARCHIVE_URL + sha, MAX_DOWNLOAD))
        unpacked = scratch / "app"
        unpacked.mkdir()
        safe_extract(archive, unpacked, sha)
        (unpacked / "MIA-SOURCE-COMMIT.txt").write_text(sha + "\n", encoding="ascii")
        unpacked.rename(destination)
    return destination, backup, True

def main():
    parser = argparse.ArgumentParser(description="MIA backup and side-by-side updater")
    parser.add_argument("action", choices=["backup", "update"])
    args = parser.parse_args()
    try:
        if args.action == "backup":
            result = backup_database()
            print(f"Verified local memory backup: {result}" if result else "No memory database yet. Start MIA first.")
        else:
            print("Close MIA before updating. This downloads the current development branch from GitHub.")
            print("A new folder is created beside this one. The existing version and memory database are not replaced.")
            if input("Type YES to continue: ").strip() != "YES":
                print("Cancelled.")
                return 0
            folder, backup, created = stage_update(Path(__file__).resolve().parent)
            if not created:
                print(f"That source revision is already present: {folder}")
                print("No files were changed.")
            else:
                print(f"Memory backup: {backup}" if backup else "No existing default memory database to back up.")
                print(f"New MIA folder: {folder}")
                print("Open the new folder and double-click Start-MIA.cmd when ready.")
                print("The previous folder remains available. No new code was automatically executed.")
        return 0
    except (OSError, ValueError, KeyError, sqlite3.Error, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"Maintenance did not complete: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
