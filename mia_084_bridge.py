"""Explicit verified bridge from the exact manually extracted MIA 0.8.4.
Run from a separately verified candidate distribution, not the old installation.
No network, no release discovery, no model downloads, no synthesized old manifest.
"""
import argparse
import os
from pathlib import Path
import re
import stat
import sqlite3
from contextlib import closing
import tempfile
import zipfile

import mia_update as update
from mia_maintenance import (backup_profiles, MAX_DOWNLOAD, safe_extract, stamp,
                             verify_git_tree)
from mia_memory import general_path

BASELINE_COMMIT = "08441afccd627faaa3e6209f36dbea621dd88674"
BASELINE_TREE = "1274367e4a16bca0838be810cd1c01f12f330ec0"


def safe_absolute(path):
    """Reject symlink/reparse components before resolving paths."""
    path = Path(os.path.abspath(path))
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024):
            raise ValueError("Symbolic link or reparse point in migration path.")
    return path


def disjoint(first, second):
    if first == second or first in second.parents or second in first.parents:
        raise ValueError("Migration source, trusted bridge and private storage must be separate.")


def extract_verified(archive, destination, sha, tree, *, candidate=False):
    archive = safe_absolute(archive)
    if not archive.is_file() or archive.stat().st_size > MAX_DOWNLOAD:
        raise ValueError("Missing or oversized source archive.")
    # Windows reparse attributes are not supported archive entries.
    with zipfile.ZipFile(archive) as package:
        if any(entry.external_attr & 0x400 for entry in package.infolist()):
            raise ValueError("Reparse point in source archive.")
    destination.mkdir()
    modes = safe_extract(archive, destination, sha)
    verify_git_tree(destination, modes, tree)
    inventory = update.source_manifest(destination, sha)
    if set(modes) != set(inventory["files"]):
        raise ValueError("Incomplete verified source inventory.")
    version=(destination / "MIA-VERSION.txt").read_text(encoding="ascii").strip()
    allowed=("0.8.4","0.9.0") if candidate else ("0.8.4",)
    if version not in allowed:
        raise ValueError("Bridge supports only exact 0.8.4 baseline and authorized 0.8.4 or 0.9.0 candidate.")
    if "mia_desktop.pyw" not in inventory["files"]:
        raise ValueError("Missing candidate desktop entry point.")
    return inventory


def private_inventory(data):
    """Inspect only application database paths; do not adopt private files."""
    owner = safe_absolute(data / "mind.sqlite3")
    profiles = safe_absolute(data / "profiles")
    shared = safe_absolute(general_path(owner))
    paths = []
    for path in (owner, shared):
        if path.exists():
            if not path.is_file():
                raise ValueError("Private database path is not a regular file.")
            paths.append(path)
    if profiles.exists():
        if not profiles.is_dir():
            raise ValueError("Invalid profile directory.")
        for entry in profiles.glob("*.sqlite3"):
            path = safe_absolute(entry)
            if not re.fullmatch(r"[a-f0-9]{32}\.sqlite3", path.name) or not path.is_file():
                raise ValueError("Unknown private profile database; migration refused.")
            paths.append(path)
    # SQLite may use WAL/SHM alongside each source. Do not follow private links.
    for path in paths:
        for suffix in ("-wal", "-shm", "-journal"):
            safe_absolute(str(path) + suffix)
    if owner in paths:
        with closing(sqlite3.connect(owner.as_uri()+"?mode=ro",uri=True)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='desktop_profiles'").fetchone():
                for key, in db.execute("SELECT id FROM desktop_profiles"):
                    if key=="owner":
                        continue
                    if not re.fullmatch(r"[a-f0-9]{32}",key) or profiles/(key+".sqlite3") not in paths:
                        raise ValueError("Registered private profile database missing; migration refused.")
    return owner, paths


def validate_recovery(root, control, old, new):
    """Recover only a transaction for this exact old/new archive pair.

    The ordinary updater still owns recovery and rollback; the bridge verifies
    the expected delta and source snapshots before asking it to restore.
    """
    expected = [{"name":n,"existed":n in old["files"],"install":n in new["files"]}
                for n in sorted(set(old["files"]) | set(new["files"]))
                if old["files"].get(n)!=new["files"].get(n)]
    for name in ("pending","rollback"):
        tx = update.checked(control,[name])
        if not tx.exists():
            continue
        if not tx.is_dir():
            raise ValueError("Invalid migration transaction path.")
        journal = update.checked(tx,["journal.json"])
        # A crash during snapshot creation cannot have touched live source.
        if not journal.exists() and name=="pending":
            if update.checked(tx,["committed"]).exists():
                raise ValueError("Committed migration journal missing.")
            update.verify_baseline_files(root,old)
            for item in tx.rglob("*"):
                safe_absolute(item)
            continue
        record = update.tx_metadata(tx)
        if (record.get("verified_baseline_commit")!=old["commit"]
                or record.get("target_commit")!=new["commit"]
                or record["changes"]!=expected):
            raise ValueError("Existing transaction does not match the pinned migration.")
        for change in expected:
            update.path_for(root,change["name"])
            if change["existed"]:
                snapshot=update.checked(tx,["files",*update.parts_for(change["name"])])
                if not snapshot.is_file() or update.digest(snapshot)!=old["files"][change["name"]]:
                    raise ValueError("Migration recovery snapshot failed source verification.")
        if update.checked(tx,["metadata",update.MANIFEST]).exists():
            raise ValueError("Unexpected original manifest in migration journal.")
        marker=update.checked(tx,["metadata",update.COMMIT_MARKER])
        if marker.exists() and (not marker.is_file() or marker.read_text(encoding="ascii").strip()!=old["commit"]):
            raise ValueError("Unexpected original commit marker in migration journal.")
        for flag in ("committed","restoring"):
            update.checked(tx,[flag])


def bridge(install_dir, baseline_archive, candidate_archive, candidate_commit, candidate_tree, *, authorized=False):
    if authorized is not True:
        raise ValueError("Explicit verified 0.8.4 migration authorization is required.")
    if not all(isinstance(x,str) and re.fullmatch(r"[a-f0-9]{40}",x) for x in (candidate_commit,candidate_tree)):
        raise ValueError("Candidate commit and independently approved tree must be pinned.")
    if candidate_commit == BASELINE_COMMIT:
        raise ValueError("Choose the separately approved candidate commit.")
    root = safe_absolute(install_dir)
    data = safe_absolute(Path.home() / ".mia")
    trusted = safe_absolute(Path(__file__).parent)
    disjoint(root, data)
    disjoint(root, trusted)
    for archive in (baseline_archive,candidate_archive):
        disjoint(root,safe_absolute(archive))
    if not root.is_dir() or update.checked(root,[".git"]).exists():
        raise ValueError("Use an extracted application folder, not a Git checkout.")
    # Both archives must pass independent tree verification before source writes.
    with tempfile.TemporaryDirectory(prefix="mia-084-proof-") as folder:
        scratch = Path(folder)
        old = extract_verified(baseline_archive,scratch/"baseline",BASELINE_COMMIT,BASELINE_TREE)
        staged = scratch/"candidate"
        new = extract_verified(candidate_archive,staged,candidate_commit,candidate_tree,candidate=True)
        # This is a consistency check, not self-authentication: the operator
        # must verify the separate distribution before executing any code.
        for name in ("mia_084_bridge.py","mia_update.py","mia_maintenance.py","mia_memory.py"):
            actual=update.path_for(trusted,name)
            if not actual.is_file() or update.digest(actual)!=new["files"].get(name):
                raise ValueError("Running bridge differs from approved candidate source: "+name)
        data.mkdir(parents=True,exist_ok=True)
        # Coordinate all desktop copies using this private home, then the normal
        # application and updater locks. Existing transaction recovery is retained.
        with update.update_lock(data,"application.lock"), update.update_lock(root,"application.lock"), update.update_lock(root) as control:
            validate_recovery(root,control,old,new)
            update.finish(root,control)
            manifest = update.load_manifest(root)
            marker = update.metadata(root,update.COMMIT_MARKER)
            if manifest is not None:
                if (manifest != new or not marker.is_file()
                        or marker.read_text(encoding="ascii").strip()!=candidate_commit
                        or any(not update.path_for(root,n).is_file() or update.digest(update.path_for(root,n))!=h
                               for n,h in new["files"].items())):
                    raise ValueError("Installation is not the exact unmanifested baseline or verified candidate.")
                print("Verified candidate already installed; rollback retained.")
                return False
            if marker.exists() and (not marker.is_file() or marker.read_text(encoding="ascii").strip()!=BASELINE_COMMIT):
                raise ValueError("Installed commit marker differs from pinned baseline.")
            update.plan(root,new,verified_baseline=old)
            owner, databases = private_inventory(data)
            backups = safe_absolute(data/"backups"/"verified-084-bridge"/stamp())
            if databases:
                backup_profiles(owner,backups)
                # A separate unique directory; no pruning of previous snapshots.
                for source in databases:
                    directory = (backups if source==owner else
                                 backups/"general" if source==general_path(owner) else
                                 backups/"profiles"/source.stem)
                    if len(list(directory.glob("mind-*.sqlite3"))) != 1:
                        raise ValueError("Private database snapshot missing; source migration refused.")
            changed, count = update.apply(root,control,staged,candidate_commit,verified_baseline=old)
            print(f"Verified 0.8.4 source migration: {count} changed files; rollback retained.")
            return changed


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-dir",type=Path,required=True)
    parser.add_argument("--baseline-archive",type=Path,required=True)
    parser.add_argument("--candidate-archive",type=Path,required=True)
    parser.add_argument("--candidate-commit",required=True)
    parser.add_argument("--candidate-tree",required=True)
    parser.add_argument("--authorize-exact-084",action="store_true",required=True)
    args=parser.parse_args()
    bridge(args.install_dir,args.baseline_archive,args.candidate_archive,args.candidate_commit,
           args.candidate_tree,authorized=args.authorize_exact_084)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
