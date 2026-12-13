"""Local maintenance for MIA. No third-party packages, no elevated privileges."""
import argparse
import hashlib
import mia_update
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
from urllib.error import HTTPError, URLError

BASE = Path.home() / ".mia"
DATABASE = BASE / "mind.sqlite3"
BACKUPS = BASE / "backups"
COMMIT_URL = "https://api.github.com/repos/BitsTested/Mia/commits/mia%2Fcognitive-core-v1"
ARCHIVE_URL = "https://codeload.github.com/BitsTested/Mia/zip/"
MAX_DOWNLOAD = 128 * 1024 * 1024
MAX_EXTRACTED = 256 * 1024 * 1024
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

def backup_profiles(source=DATABASE, directory=BACKUPS):
    """Snapshot owner registry and each local profile; no profile data goes online."""
    source, directory = Path(source), Path(directory)
    owner = backup_database(source,directory)
    profile_dir = source.parent / "profiles"
    if profile_dir.is_dir():
        for path in sorted(profile_dir.glob("*.sqlite3")):
            if re.fullmatch(r"[a-f0-9]{32}\.sqlite3",path.name) and path.is_file():
                copy = backup_database(path,directory/"profiles"/path.stem)
                if directory.name == "automatic" and copy:
                    prune_automatic(copy)
    from mia_memory import general_path
    shared = backup_database(general_path(source), directory / "general")
    if directory.name == "automatic" and shared:
        prune_automatic(shared)
    return owner

def prune_automatic(backup):
    for previous in backup.parent.glob("mind-*.sqlite3"):
        if previous != backup and re.fullmatch(r"mind-\d{8}-\d{6}-[a-f0-9]{8}\.sqlite3",previous.name):
            try:
                previous.unlink()
            except OSError:
                print("An older automatic memory snapshot could not be removed.")

def request_bytes(url, limit):
    opener = build_opener(NoRedirect())
    request = Request(url, headers={"User-Agent": "MIA-maintenance/1.0", "Accept": "application/json" if url.startswith("https://api.github.com/repos/BitsTested/Mia/") else "application/zip"})
    for attempt in range(3):
        try:
            with opener.open(request, timeout=60) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Download exceeded size limit.")
            return data
        except HTTPError as exc:
            if attempt == 2 or exc.code not in (408, 429, 500, 502, 503, 504):
                raise
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
        time.sleep(1 + attempt)
    raise RuntimeError("Download retries exhausted.")

def get_commit():
    sha = json.loads(request_bytes(COMMIT_URL, 2 * 1024 * 1024))["sha"]
    if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("Invalid commit identifier.")
    return sha

def safe_extract(archive, target, sha):
    target = Path(target)
    seen = set()
    modes = {}
    total = 0
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        if len(entries) > 4096:
            raise ValueError("Too many archive entries.")
        expected = "Mia-" + sha
        for entry in entries:
            name = entry.orig_filename
            if name != entry.filename or "\\" in name or "\x00" in name:
                raise ValueError("Unsafe or normalized archive path.")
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
            modes[rel] = "100755" if (entry.external_attr >> 16) & 0o111 else "100644"
        if not REQUIRED <= modes.keys():
            raise ValueError("Archive does not contain the required MIA files.")
    return modes

def verify_git_tree(staged, modes, expected):
    """Compare raw ZIP payload bytes and mode bits to the approved Git tree."""
    roots = {}

    def object_digest(kind, value):
        header = f"{kind} {len(value)}\0".encode("ascii")
        return hashlib.sha1(header + value).digest()

    def tree_digest(entries):
        ordered = sorted(entries, key=lambda name: (name + ("/" if isinstance(entries[name], dict) else "")).encode("ascii"))
        result = bytearray()
        for name in ordered:
            member = entries[name]
            if isinstance(member, dict):
                mode, digest = "40000", tree_digest(member)
            else:
                mode, digest = member
            result.extend(f"{mode} {name}\0".encode("ascii"))
            result.extend(digest)
        return object_digest("tree", result)

    for name, mode in modes.items():
        branch = roots
        parts = name.split("/")
        for segment in parts[:-1]:
            branch = branch.setdefault(segment, {})
        branch[parts[-1]] = mode, object_digest("blob", (staged / name).read_bytes())
    if tree_digest(roots).hex() != expected:
        raise ValueError("Downloaded application files do not match the approved Git tree.")

def prior_release_blobs(version, fetch=None):
    """Only accept exact blob IDs from the installed version's published Git tree.

    Never trust a local manifest claiming arbitrary ownership. This is an online
    migration aid for a manually extracted or patched official release.
    """
    from mia_release import API, version_key
    version_key(version)
    if version.endswith("-dev") or version == "0.0.0-dev":
        return {}
    fetch = fetch or request_bytes
    tag = "v" + version
    release = json.loads(fetch(API + "/releases/tags/" + tag, 2*1024*1024))
    if release.get("tag_name") != tag or release.get("draft") is not False or release.get("prerelease") is not False:
        raise ValueError("Installed version has no matching published stable release.")
    commit = json.loads(fetch(API + "/commits/" + tag, 2*1024*1024))
    tree = commit["commit"]["tree"]["sha"]
    if not isinstance(tree, str) or not re.fullmatch(r"[a-f0-9]{40}", tree):
        raise ValueError("Invalid prior release tree.")
    payload = json.loads(fetch(API + "/git/trees/" + tree + "?recursive=1", 4*1024*1024))
    if payload.get("sha") != tree or payload.get("truncated") is not False:
        raise ValueError("Prior release file inventory is incomplete.")
    blobs = {}
    for item in payload["tree"]:
        if item.get("type") != "blob" or item.get("mode") not in ("100644", "100755"):
            continue
        name, sha = item["path"], item["sha"]
        mia_update.parts_for(name)
        if name in blobs or not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise ValueError("Invalid prior release blob inventory.")
        blobs[name] = sha
    mia_update.validate_names(blobs)
    return blobs


def stage_update(install_dir, source=DATABASE, backups=BACKUPS, target_sha=None, expected_version=None, expected_tree=None,
                 *, prepare=None, progress=None, before_commit=None):
    root=Path(install_dir).resolve()
    with mia_update.update_lock(root,"application.lock"):
        if expected_version is not None:
            from mia_release import installed_version, version_key
            if version_key(expected_version)<=version_key(installed_version(root)):
                return root,None,False
        return _stage_update(root,source,backups,target_sha,expected_version,expected_tree,
                             prepare,progress,before_commit)

def _stage_update(install_dir, source, backups, target_sha, expected_version, expected_tree,
                  prepare=None, progress=None, before_commit=None):
    install_dir = Path(install_dir).resolve()
    if not (install_dir / "mia_cognition.py").is_file() or (install_dir / ".git").exists():
        raise ValueError("Use the extracted MIA application folder, not a Git checkout.")
    with mia_update.update_lock(install_dir) as control:
        mia_update.finish(install_dir, control)
        sha = target_sha if target_sha is not None else get_commit()
        if not isinstance(sha,str) or not re.fullmatch(r"[a-f0-9]{40}",sha):
            raise ValueError("Invalid update revision.")
        with tempfile.TemporaryDirectory(prefix="stage-", dir=control) as folder:
            scratch = Path(folder)
            archive = scratch / "source.zip"
            if progress:
                progress("Downloading application")
            archive.write_bytes(request_bytes(ARCHIVE_URL + sha, MAX_DOWNLOAD))
            if progress:
                progress("Verifying the application Git tree")
            unpacked = scratch / "app"
            unpacked.mkdir()
            archive_modes = safe_extract(archive, unpacked, sha)
            if expected_tree is not None:
                verify_git_tree(unpacked, archive_modes, expected_tree)
            if expected_version is not None:
                if (unpacked/"MIA-VERSION.txt").read_text(encoding="ascii").strip()!=expected_version:
                    raise ValueError("Release version does not match the downloaded package.")
                if not (unpacked/"mia_desktop.pyw").is_file():
                    raise ValueError("Release has no desktop entry point.")
            new = mia_update.source_manifest(unpacked, sha)
            known_sources = None
            try:
                changes = mia_update.plan(install_dir, new)
            except mia_update.UnmanagedCollision:
                if expected_version is None:
                    raise
                from mia_release import installed_version
                known_sources = prior_release_blobs(installed_version(install_dir))
                changes = mia_update.plan(install_dir, new, known_sources=known_sources)
            if not changes and mia_update.load_manifest(install_dir) == new:
                return install_dir, None, False
            if prepare:
                if expected_tree is None:
                    raise ValueError("Dependency setup requires a verified release Git tree.")
                prepare(unpacked, sha)
            if progress:
                progress("Backing up memories and profiles")
            backup = backup_profiles(source, Path(backups) / "automatic")
            created, count = mia_update.apply(install_dir, control, unpacked, sha,
                                             before_write=before_commit, known_sources=known_sources)
            print(f"Changed source files: {count}. Unchanged files were not rewritten.")
            if created and backup:
                prune_automatic(backup)
            return install_dir, backup, created

def rollback_update(install_dir):
    root = Path(install_dir).resolve()
    with mia_update.update_lock(root,"application.lock"), mia_update.update_lock(root) as control:
        return mia_update.rollback(root, control)


def create_shortcuts(*, desktop_only=False, refresh_mia=False, install_dir=None, interpreter=None):
    """Create Windows shortcuts; refresh only recognized MIA links with consent."""
    import os
    import base64
    import subprocess
    if sys.platform != "win32":
        raise ValueError("Desktop shortcut setup is for Windows only.")
    root = Path(install_dir) if install_dir is not None else Path(__file__).resolve().parent
    voice = BASE / "voice-venv" / "Scripts" / "python.exe"
    python = Path(interpreter) if interpreter is not None else voice if voice.is_file() else Path(sys.executable)
    # Desktop UI uses pythonw; maintenance remains a separate console operation.
    gui_python = python.with_name("pythonw.exe")
    if not gui_python.is_file():
        raise ValueError("Python windowed executable not found.")
    if not (root / "mia_desktop.pyw").is_file():
        raise ValueError("Desktop app source not found. Update MIA first.")
    from mia_app_icon import ensure_icon
    icon=ensure_icon(BASE / "icons")
    payload = {"root":str(root), "python":str(python), "gui_python":str(gui_python),
               "icon":str(icon)+",0",
               "desktop_only":desktop_only,"refresh_mia":refresh_mia,
               "open_args":'"' + str(root / "mia_desktop.pyw") + '"',
               "update_args":'"' + str(root / "mia_maintenance.py") + '" update'}
    script = r"""
$ErrorActionPreference = 'Stop'
$p = [Console]::In.ReadToEnd() | ConvertFrom-Json
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
if (-not $desktop -or -not (Test-Path -LiteralPath $desktop -PathType Container)) { throw 'Desktop folder unavailable' }
$shell = New-Object -ComObject WScript.Shell
$items = @(@{name='Project Mia.lnk';args=$p.open_args;target=$p.gui_python;entry='mia_desktop.pyw'})
if (-not $p.desktop_only) {
    $items += @{name='Update MIA.lnk';args=$p.update_args;target=$p.python;entry='mia_maintenance.py'}
}
foreach ($item in $items) {
    $file = Join-Path $desktop $item.name
    if (Test-Path -LiteralPath $file) {
        if (-not $p.refresh_mia) { Write-Output "Already exists: $file"; continue }
        $old = $shell.CreateShortcut($file)
        $oldArgs = [string]$old.Arguments
        $suffix = $item.entry + [char]34
        if ($item.entry -eq 'mia_maintenance.py') { $suffix += ' update' }
        if ($old.Description -ne 'Project MIA' -or -not $oldArgs.EndsWith($suffix,[StringComparison]::OrdinalIgnoreCase)) {
            throw "Existing shortcut is not a recognized MIA shortcut; rename it before retrying: $file"
        }
    }
    $link = $shell.CreateShortcut($file)
    $link.TargetPath = [string]$item.target
    $link.Arguments = [string]$item.args
    $link.WorkingDirectory = [string]$p.root
    $link.Description = 'Project MIA'
    $link.IconLocation = [string]$p.icon
    $link.Save()
    $verified = $shell.CreateShortcut($file)
    if ($verified.TargetPath -ne [string]$item.target -or $verified.Arguments -ne [string]$item.args -or $verified.IconLocation -ne [string]$p.icon) { throw "Shortcut verification failed: $file" }
    # Only remove the old name after the new link is verified, and only
    # when the old link is recognizably ours and refresh was approved.
    if ($item.entry -eq 'mia_desktop.pyw' -and $p.refresh_mia) {
        $legacy = Join-Path $desktop 'MIA Desktop.lnk'
        if (Test-Path -LiteralPath $legacy -PathType Leaf) {
            $oldLink = $shell.CreateShortcut($legacy)
            if ($oldLink.Description -eq 'Project MIA' -and ([string]$oldLink.Arguments).EndsWith('mia_desktop.pyw' + [char]34,[StringComparison]::OrdinalIgnoreCase)) {
                Remove-Item -LiteralPath $legacy
            }
        }
    }
    Write-Output "Ready: $file"
}
"""
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    exe = Path(os.environ.get("SystemRoot",r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([str(exe),"-NoProfile","-NonInteractive","-EncodedCommand",encoded],
        input=json.dumps(payload,ensure_ascii=True),text=True,timeout=30,check=False,
        capture_output=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if result.returncode:
        raise RuntimeError("Windows shortcut creation did not complete. "+(result.stderr or "").strip()[:350])
    return (result.stdout or "").strip()


def main():
    parser = argparse.ArgumentParser(description="MIA backup and in-place source updater")
    parser.add_argument("action", choices=["backup", "update", "rollback", "recover", "shortcuts"])
    args = parser.parse_args()
    try:
        if args.action == "backup":
            result = backup_profiles()
            print(f"Verified local memory backup: {result}" if result else "No memory database yet. Start MIA first.")
        elif args.action == "shortcuts":
            print(create_shortcuts())
        elif args.action == "recover":
            root = Path(__file__).resolve().parent
            with mia_update.update_lock(root,"application.lock"), mia_update.update_lock(root) as control:
                mia_update.finish(root, control)
            print("Recovery check finished.")
        elif args.action == "rollback":
            print("Close MIA first. Rollback restores source files only, not the memory database.")
            if input("Type YES to continue: ").strip() != "YES":
                return 0
            print("Previous source restored." if rollback_update(Path(__file__).resolve().parent) else "No rollback available.")
        else:
            print("Close MIA before updating. This downloads the current development branch from GitHub.")
            print("Updates replace managed source files in this folder. Unchanged files and private data are preserved.")
            if input("Type YES to continue: ").strip() != "YES":
                print("Cancelled.")
                return 0
            folder, backup, created = stage_update(Path(__file__).resolve().parent)
            if not created:
                print(f"That source revision is already present: {folder}")
                print("No files were changed.")
            else:
                print(f"Memory backup: {backup}" if backup else "No existing default memory database to back up.")
                print(f"Updated existing MIA folder: {folder}")
                print("One previous source revision is retained for rollback. No new code was automatically executed.")
        return 0
    except (OSError, ValueError, KeyError, sqlite3.Error, zipfile.BadZipFile, RuntimeError, TypeError) as exc:
        print(f"Maintenance did not complete: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
