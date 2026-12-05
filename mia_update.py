"""Recoverable in-place source updates. No model or live database replacement."""
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

MANIFEST = "MIA-SOURCE-MANIFEST.json"
COMMIT_MARKER = "MIA-SOURCE-COMMIT.txt"
CONTROL = ".mia-update"
# Known paths shipped in source archives through v0.8.0-dev. Extracted archives
# can exist without an installed manifest. Other local files are not managed.
LEGACY = frozenset("""
.github/workflows/cognition.yml
.github/workflows/live-model.yml
.github/workflows/live-voice.yml
.github/workflows/memory-stress.yml
.github/workflows/neural-voice.yml
.gitignore
AGENTS.md
Backup-MIA.cmd
README.md
Setup-Voice.cmd
Start-MIA.cmd
Update-MIA.cmd
assets/reference/mia.jpg
assets/sprites/character/bathroom.png
assets/sprites/character/business-navy.png
assets/sprites/character/business-skirt.png
assets/sprites/character/business.png
assets/sprites/character/casual-dress.png
assets/sprites/character/casual-hoodie.png
assets/sprites/character/casual.png
assets/sprites/character/gym-jacket.png
assets/sprites/character/gym-teal.png
assets/sprites/character/gym.png
assets/sprites/character/gym-gba.png
assets/sprites/character/layer-bike.png
assets/sprites/character/layer-cotton.png
assets/sprites/character/layer-thermal.png
assets/sprites/character/sleep-robe.png
assets/sprites/character/sleep-set.png
assets/sprites/character/sleep.png
build_voice_pack.py
docs/hardware-validation-2026-12-02.md
docs/wardrobe-acceptance.md
docs/gba-art-upgrade.md
docs/hardware-feedback-0.7.3.md
docs/memory-architecture.md
docs/release-notes-0.8.0-dev.md
evaluate_animation_cells.py
evaluate_installed_update.py
evaluate_context.py
evaluate_legacy_update.py
evaluate_model.py
evaluate_neural_voice.py
evaluate_voice.py
index.html
mia-core.js
mia_awareness.py
mia_app_icon.py
mia_atlas_cleanup.py
mia_character.py
mia_cognition.py
mia_context.py
mia_maintenance.py
mia_memory.py
mia_update.py
mia_desktop.pyw
mia_desktop_session.py
mia_profiles.py
mia_sprite.py
mia_lipsync.py
mia_neural_voice.py
mia_release.py
mia_runtime.py
mia_update_window.py
mia_touch_keyboard.py
mia_wardrobe.py
MIA-VERSION.txt
assets/sprites/mia-walk.png.b64
assets/sprites/mia-portrait.png.b64
evaluate_desktop.py
.github/workflows/desktop.yml
tests/test_desktop_session.py
tests/test_sprite.py
tests/test_lipsync.py
tests/test_neural_voice.py
tests/test_release.py
tests/test_runtime.py
mia_mind.py
mia_start.py
mia_voice.py
requirements-voice.txt
tests/core.test.js
tests/test_app_icon.py
tests/test_awareness.py
tests/test_cognition.py
tests/test_hardware_feedback.py
tests/test_language_model.py
tests/test_maintenance.py
tests/test_memory_stress.py
tests/test_mind.py
tests/test_neurocontext.py
tests/test_origin_recall.py
tests/test_recording_cue.py
tests/test_startup.py
tests/test_structured_memory.py
tests/test_voice.py
tests/test_wardrobe.py
tools/build_character_art.py
""".split())
# Extracted ZIPs from the checkpoint and development candidates lack an
# ownership manifest. Recognize exact shipped files at their distinct paths.
LEGACY_SOURCE_HASHES = {
    ".github/workflows/handheld.yml": (
        "9dc2383a665550768d15859b05914d5f7bc089ac6797795a3c1536eb9ef3dd3a",
        "bebd7c0be36db53cdd0555ad1f1147c2e716d230c0e06941f5dffe99e35430b9",
    ),
    ".github/workflows/managed-runtime.yml": (
        "63e43faa8da8d5ca51b5f0f6301cbf1dbde1239318ea816460422b53f29850ec",
        "5b12091c81bb2cbe687fd599870d88cdfafbadbcc2535b6425119b939d695a78",
    ),
    "assets/sprites/character/gym-cycling.png": ("d76514d739ff942b161f7af93223a24139e83292ff2103d12d1ef63856012fdc",),
    "assets/sprites/character/gym-exercises.png": ("05c727218e73a33ac6f245dd13093ec05b9be9fc34eb912973b42a0c5973494b",),
    "assets/sprites/character/gym-runtime.png": ("2b2a315224191ee0c37edba699abed95f6a1232b7a6003347466bdadf8aa8342",),
    "evaluate_cognitive_refresh.py": ("fb25c2d7c6224eb9c94016ce9c482d3590bfff9c4ddffb96aba446d8c64cb824",),
    "docs/release-notes-0.8.1-dev.md": ("9051897a67cfbca3e59d60883e3be36a45f463127aba90a93698da20cb7cf0fa",),
    "docs/handheld-cognitive-optimization.md": (
        "baafedd424b0870039d435e3aa405d2d6184f09fdb77b54523836d0749f65b98",
        "1b2933da41f5ed59bdb2e8e524d53212e60a34cd8674cfc470bb53af643cbe70",
        "f10b1733c51cf847e11c3a669513a4834c3f3ab715f77bcc8575c875fb966d34",
    ),
    "docs/managed-runtime-packaging.md": (
        "9cd513a8a5bacd66806f10a363cfe5c0d283a3503d7d2c9b53524f3fe913c0de",
        "851e97183fdcb8bd4f358f4d934d209d235b21dea9fdde10a7c94b5d71e7b571",
    ),
    "docs/voice-identity-evaluation.md": (
        "aede2ffd39cb2103fde784506b4ce510da5635bc6db9750cb4c8139d6f6ff304",
        "2a9873d4f9c6f67937de0919076a0e7063f231fe852d51cda96595de752a76af",
        "974deb4c0462f850129cf2ad28997ddd1ba0d6c3865b717898db5c32094a7e3a",
    ),
    "evaluate_handheld.py": (
        "20f440f141a1a7d062986e0d4ec0aad9be0bcfece233a39fc15c050b9c10bcc3",
        "d54f3ce062a447038ac961a3adc081908b72d415630f9eb01e2ce446926fa2d1",
    ),
    "evaluate_voice_identity.py": (
        "381969fab3c0c45d2896ff6612765db57d8fd7d0a7d108cef1ef3f337f2549fd",
        "ea2ba1a7208c1e3fccbbe212ffa5f683e2049d633b029509016cc130cea1c9f8",
        "3381050336bce9bfbd53c8c28c3444406d42b38fd7c018dd14a84da7f6091df0",
    ),
    "tests/test_managed_ollama_package.py": ("09cff823b058a4ee59493ab4d8e89d2df2c2806ef9cea71344b0a52af83eb6f5",),
    "tests/test_model_benchmark.py": (
        "4c320b3fc9167b6ef01d576e8b23791c6998606c62e5cc09b28654e9228e137c",
        "15fe8f3d3ab98e13e364bd36660b76395bff0f5bf8e36455ff846c0b63899e2f",
        "6c6655cd476eb69ab1d2dd826e944908040995ec19b65cc1e475f1b4d9c9f436",
    ),
    "tests/test_voice_identity.py": ("795923f7b3c287e6edef251d2e9f6cc9f7f1a26b42d7086228018456011c1555",),
    "tools/install_managed_ollama.py": ("93bba7095d4a99c9bba3fbea83cf431846d2f9cbaa257ce61f8a598cba325e8d",),
}
PRIVATE = {".git", ".mia", ".env", CONTROL, MANIFEST.casefold(), COMMIT_MARKER.casefold(),
           "__pycache__", ".venv", "venv", "voice-venv", "speech-models", "neural-voice", "backups"}
RESERVED = {"CON","PRN","AUX","NUL"} | {f"{p}{n}" for p in ("COM","LPT") for n in range(1,10)}

def parts_for(name):
    if not isinstance(name, str) or len(name) > 500:
        raise ValueError("Invalid managed path.")
    parts = name.split("/")
    if any(not re.fullmatch(r"[A-Za-z0-9._ -]+", p) or p in (".","..") or
           p.endswith((".", " ")) or p.split(".")[0].upper() in RESERVED or
           p.casefold() in PRIVATE or p.casefold().endswith((".db",".sqlite",".sqlite3","-wal","-shm",".pyc",".gguf",".safetensors"))
           for p in parts):
        raise ValueError("Unsafe managed path: " + name)
    return parts

def checked(root, parts):
    p = Path(root)
    for part in parts:
        p = p / part
        if p.is_symlink():
            raise ValueError("Symbolic link in update path.")
        if p.exists() and getattr(p.lstat(), "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024):
            raise ValueError("Windows reparse point in update path.")
    return p

def path_for(root, name):
    return checked(root, parts_for(name))

def digest(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda:f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def validate_names(names):
    names = list(names)
    if len(names) > 4096 or len({n.casefold() for n in names}) != len(names):
        raise ValueError("Too many or colliding managed paths.")
    for name in names:
        parts_for(name)
    return set(names)

def metadata(root, name):
    return checked(root, [name])

def write_atomic(path, data, scratch):
    # Stage on the same volume, then atomically replace the individual file.
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="write-", dir=scratch)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)

def write_json(path, obj, scratch):
    write_atomic(path, json.dumps(obj,sort_keys=True,indent=2).encode(), scratch)

def load_manifest(root):
    path = metadata(root, MANIFEST)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,dict) or not re.fullmatch(r"[a-f0-9]{40}", data.get("commit","")) or not isinstance(data.get("files"),dict):
        raise ValueError("Invalid installed source manifest.")
    validate_names(data["files"])
    if any(not isinstance(h,str) or not re.fullmatch(r"[a-f0-9]{64}",h) for h in data["files"].values()):
        raise ValueError("Invalid installed source hash.")
    return data

def source_manifest(staged, sha):
    files = [p.relative_to(staged).as_posix() for p in staged.rglob("*") if p.is_file()]
    validate_names(files)
    return {"commit":sha, "files":{name:digest(path_for(staged,name)) for name in sorted(files)}}

@contextmanager
def update_lock(root, name="lock"):
    control = metadata(root, CONTROL)
    control.mkdir(exist_ok=True)
    if name not in ("lock","application.lock"):
        raise ValueError("Invalid lock name.")
    lock = checked(control, [name])
    with lock.open("a+b") as f:
        f.seek(0)
        if not f.read(1):
            f.write(b"0")
            f.flush()
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield control
        finally:
            f.seek(0)
            if os.name == "nt":
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK,1)
            else:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)

@contextmanager
def desktop_lock():
    """Coordinate desktop copies that share the same private profile store."""
    data = Path.home() / ".mia"
    data.mkdir(parents=True, exist_ok=True)
    with update_lock(data, "application.lock"):
        yield

class UnmanagedCollision(ValueError):
    """A local path is neither owned nor verified as shipped source."""

def git_blob_matches(path, expected):
    if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{40}", expected):
        return False
    data = path.read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest() == expected

def verify_baseline_files(root, baseline):
    """Exact-byte inventory supplied only by a verified archive migration."""
    if load_manifest(root) is not None:
        raise ValueError("Verified baseline migration requires an unmanifested installation.")
    validate_names(baseline["files"])
    for name, expected in baseline["files"].items():
        local = path_for(root, name)
        if not local.is_file() or digest(local) != expected:
            raise UnmanagedCollision("Installed source differs from verified baseline: " + name)


def plan(root, new, known_sources=None, *, verified_baseline=None):
    old = load_manifest(root)
    if verified_baseline is not None:
        if known_sources is not None:
            raise ValueError("Do not combine migration ownership proofs.")
        verify_baseline_files(root, verified_baseline)
        owned = set(verified_baseline["files"])
    else:
        owned = set(old["files"]) if old else {n for n in LEGACY if path_for(root,n).is_file()}
    if not old and verified_baseline is None:
        for name, shipped_hashes in LEGACY_SOURCE_HASHES.items():
            existing = path_for(root, name)
            if existing.is_file() and digest(existing) in shipped_hashes:
                owned.add(name)
    # Do not accept case-only renames or overwrite unrelated user files.
    validate_names(owned | set(new["files"]))
    changes = []
    for name in sorted(owned | set(new["files"])):
        dest = path_for(root,name)
        if dest.exists() and not dest.is_file():
            raise ValueError("Managed path conflicts with directory: " + name)
        if dest.exists() and name not in owned:
            if verified_baseline is not None:
                raise UnmanagedCollision("Incoming source conflicts with unrelated local file: " + name)
            # An identical incoming file needs no overwrite. A differing file
            # may be adopted only with exact prior-release Git blob evidence.
            if name in new["files"] and digest(dest) == new["files"][name]:
                continue
            if not git_blob_matches(dest, (known_sources or {}).get(name)):
                raise UnmanagedCollision("New source conflicts with an unmanaged local file: " + name)
        if name in new["files"]:
            if dest.is_file() and digest(dest) == new["files"][name]:
                continue
        elif not dest.exists():
            continue
        changes.append({"name":name, "existed":dest.is_file(), "install":name in new["files"]})
    return changes

def tx_metadata(tx):
    record = json.loads(checked(tx,["journal.json"]).read_text(encoding="utf-8"))
    changes = record["changes"]
    validate_names(c["name"] for c in changes)
    if any(type(c["existed"]) is not bool or type(c["install"]) is not bool for c in changes):
        raise ValueError("Invalid recovery journal.")
    return record

def restore(root, tx):
    record = tx_metadata(tx)
    # All previous content is snapshotted before a journal becomes visible.
    for change in record["changes"]:
        name = change["name"]
        target = path_for(root,name)
        if change["existed"]:
            previous = path_for(tx / "files",name)
            write_atomic(target,previous.read_bytes(),tx)
        else:
            target.unlink(missing_ok=True)
    for name in (MANIFEST, COMMIT_MARKER):
        target = metadata(root,name)
        original = checked(tx,["metadata",name])
        if original.is_file():
            write_atomic(target,original.read_bytes(),tx)
        else:
            target.unlink(missing_ok=True)

def finish(root, control):
    pending = checked(control,["pending"])
    previous = checked(control,["rollback"])
    if pending.exists():
        if checked(pending,["committed"]).is_file():
            # A completed install can safely retire the previous rollback.
            if previous.exists():
                shutil.rmtree(previous)
            pending.rename(previous)
        elif checked(pending,["journal.json"]).is_file():
            restore(root,pending)
            shutil.rmtree(pending)
        else:
            # Snapshot preparation had not completed; no live files were touched.
            shutil.rmtree(pending)
    if previous.exists() and checked(previous,["restoring"]).is_file():
        restore(root,previous)
        shutil.rmtree(previous)

def apply(root, control, staged, sha, before_write=None, known_sources=None, *, verified_baseline=None):
    new = source_manifest(staged,sha)
    changes = plan(root,new,known_sources=known_sources,verified_baseline=verified_baseline)
    old = load_manifest(root)
    if not changes and old == new:
        return False,0
    pending = checked(control,["pending"])
    pending.mkdir()
    try:
        for c in changes:
            if c["existed"]:
                previous = path_for(pending/"files",c["name"])
                previous.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(path_for(root,c["name"]),previous)
        for name in (MANIFEST,COMMIT_MARKER):
            src = metadata(root,name)
            if src.is_file():
                dst = checked(pending,["metadata",name])
                dst.parent.mkdir(exist_ok=True)
                shutil.copyfile(src,dst)
        journal={"changes":changes}
        if verified_baseline is not None:
            journal.update(verified_baseline_commit=verified_baseline["commit"],target_commit=sha)
        write_json(pending/"journal.json",journal,pending)
        if before_write:
            before_write()
        if verified_baseline is not None:
            # Revalidate before touching live source. Never install on stale proof.
            if plan(root,new,verified_baseline=verified_baseline) != changes:
                raise ValueError("Verified migration plan changed before writing.")
        for c in changes:
            target = path_for(root,c["name"])
            if c["install"]:
                write_atomic(target,path_for(staged,c["name"]).read_bytes(),pending)
            else:
                target.unlink()
        write_json(metadata(root,MANIFEST),new,pending)
        write_atomic(metadata(root,COMMIT_MARKER),(sha+"\n").encode("ascii"),pending)
        # Check on-disk contents before marking committed.
        if any(digest(path_for(root,n)) != h for n,h in new["files"].items()):
            raise ValueError("Installed source verification failed.")
        write_atomic(pending/"committed",b"yes",pending)
    except BaseException:
        finish(root,control)
        raise
    finish(root,control)
    return True,len(changes)

def rollback_available(root):
    try:
        return checked(root, [CONTROL, "rollback", "journal.json"]).is_file()
    except (OSError, ValueError):
        return False

def rollback(root, control):
    finish(root,control)
    previous = checked(control,["rollback"])
    if not previous.is_dir():
        return False
    write_atomic(previous/"restoring",b"yes",previous)
    finish(root,control)
    return True
