@echo off
setlocal
cd /d "%~dp0"
title MIA 0.8.3 update repair
echo Close MIA before continuing. This repairs source ownership and installs verified 0.8.3.
echo Private profiles and models remain local. Unknown file conflicts are not overwritten.
choice /C YN /M "Proceed with MIA 0.8.3 update repair"
if errorlevel 2 goto finish
py -3.12 -c "from pathlib import Path; import sys; p=Path(sys.argv[1]); s=p.read_text(encoding='utf-8').split('\n# MIA_REPAIR_PYTHON\n',1)[1]; exec(compile(s,str(p),'exec'))" "%~f0"
if errorlevel 1 goto failed
echo Reopen the existing Project MIA desktop shortcut.
goto finish
:failed
echo Update not completed. Keep this window open to record the error.
:finish
pause
exit /b
# MIA_REPAIR_PYTHON
# Run from the existing extracted MIA installation, with MIA closed.
import json
import sys
import tempfile
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

BASE_SHA = "390e6e571cb9a06b68e568929d5a5cafbed3cc92"
BASE_TREE = "e001e611ec20fc5e818eef3e64c181daad262f17"
TARGET_SHA = "9129c163d2aec57cd92edac249072d43327178de"
TARGET_TREE = "60d14f8a48d07f3f3b86097ceec71c49840c0c1a"
API = "https://api.github.com/repos/BitsTested/Mia"
VERSION = "0.8.3"

@contextmanager
def verified_ownership(updater, known):
    """Extend planning only, never write fabricated ownership metadata.
    Existing transaction snapshots, backup, checks and rollback stay intact.
    Unknown conflicts still fail closed; identical verified files can be adopted.
    """
    original_plan = updater.plan
    original_load = updater.load_manifest
    def plan(root, new):
        prior = original_load(root)
        owned = dict(prior["files"]) if prior else {}
        if not prior:
            for name in updater.LEGACY:
                path = updater.path_for(root, name)
                if path.is_file():
                    owned[name] = updater.digest(path)
            for name, hashes in updater.LEGACY_SOURCE_HASHES.items():
                path = updater.path_for(root, name)
                if path.is_file() and updater.digest(path) in hashes:
                    owned[name] = updater.digest(path)
        for name, target_digest in new["files"].items():
            if name in owned:
                continue
            path = updater.path_for(root, name)
            if path.is_file():
                actual = updater.digest(path)
                if actual == target_digest or actual == known.get(name):
                    owned[name] = actual
        updater.validate_names(owned)
        virtual = {"commit": prior["commit"] if prior else BASE_SHA, "files": owned}
        with patch.object(updater, "load_manifest", return_value=virtual):
            return original_plan(root, new)
    with patch.object(updater, "plan", plan):
        yield

def install(root):
    root = Path(root).resolve()
    if (root / ".git").exists() or not (root / "mia_maintenance.py").is_file():
        raise ValueError("Place the repair CMD inside the extracted MIA application folder, not a Git checkout.")
    sys.path.insert(0, str(root))
    import mia_update
    import mia_maintenance as maintenance
    from mia_release import installed_version
    if installed_version(root) != "0.8.2":
        raise ValueError("This repair is specifically for an installed 0.8.2 application.")
    with mia_update.desktop_lock():
        print("Checking published 0.8.3 identity...")
        release = json.loads(maintenance.request_bytes(API+"/releases/tags/v0.8.3", 2097152))
        commit = json.loads(maintenance.request_bytes(API+"/commits/v0.8.3", 2097152))
        if (release.get("tag_name") != "v0.8.3" or release.get("draft") is not False
                or release.get("prerelease") is not False or commit.get("sha") != TARGET_SHA
                or commit.get("commit",{}).get("tree",{}).get("sha") != TARGET_TREE):
            raise ValueError("Published release identity changed; no update performed.")
        print("Downloading and verifying the original 0.8.2 source ownership...")
        with tempfile.TemporaryDirectory(prefix="mia-verified-base-") as folder:
            archive = Path(folder)/"base.zip"
            staged = Path(folder)/"base"
            staged.mkdir()
            archive.write_bytes(maintenance.request_bytes(maintenance.ARCHIVE_URL+BASE_SHA, maintenance.MAX_DOWNLOAD))
            modes = maintenance.safe_extract(archive, staged, BASE_SHA)
            maintenance.verify_git_tree(staged, modes, BASE_TREE)
            known = mia_update.source_manifest(staged, BASE_SHA)["files"]
        print("Downloading verified 0.8.3 and backing up local profiles...")
        with verified_ownership(mia_update, known):
            _, backup, changed = maintenance.stage_update(
                root, target_sha=TARGET_SHA, expected_tree=TARGET_TREE, expected_version=VERSION)
        if not changed or installed_version(root) != VERSION:
            raise ValueError("Update did not complete; check the reported error.")
        print("MIA 0.8.3 installed. Source rollback retained.")
        print("Memory backup:", backup if backup else "No owner database found.")
    return True

if __name__ == "__main__":
    try:
        install(Path.cwd())
    except Exception as exc:
        print("Repair did not complete:", exc, file=sys.stderr)
        sys.exit(1)
