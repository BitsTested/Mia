"""Linux-only offline or live application transaction with synthetic profiles, never a live installer.

Run python -I -B qa/recovery098/upgrade.py > qa/recovery098/upgrade.json
with the published 0.9.7 application ZIP (097.zip), its extracted Mia-<commit>
tree and the locally built build/{application.zip,package-report.json}
in /dev/shm/dev098. MIA_VERIFY_LIVE=1 additionally checks the live updater. Each application version starts in a fresh Python process.
"""
from contextlib import closing, nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

BASE = Path("/dev/shm/dev098")
OLD = "706f065242d0b6b0df25dc893f1983d2511f331a"
OLD_SHA = "30c308db162b39b479f90b847327bc31cd74798f8fe12440c5e691c18a01c684"
PACKAGE = BASE / "build"
GENERATION = "1" * 32
LIVE = os.getenv("MIA_VERIFY_LIVE") == "1"


def contents(archive, commit, expected):
    assert sha256(archive.read_bytes()).hexdigest() == expected
    with ZipFile(archive) as z:
        prefix = "Mia-" + commit + "/"
        assert all(name.startswith(prefix) for name in z.namelist())
        return {item.filename[len(prefix):]: sha256(z.read(item)).hexdigest()
                for item in z.infolist() if not item.is_dir()}


def snapshot(file):
    with closing(sqlite3.connect(file.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"memories", "memory_metadata"} <= tables
        return {name: db.execute(f"SELECT * FROM {name} ORDER BY rowid").fetchall()
                for name in ("memories", "memory_metadata", "desktop_preferences", "desktop_profiles")
                if name in tables}


def profile_state(home, backups=False):
    data = home / ".mia"
    if backups:
        root = data / "backups" / "automatic"
        owner, = root.glob("mind-*.sqlite3")
        other, = root.glob("profiles/*/mind-*.sqlite3")
        shared, = root.glob("general/mind-*.sqlite3")
    else:
        owner = data / "mind.sqlite3"
        other, = (data / "profiles").glob("*.sqlite3")
        shared = data / "memory/general/memory.sqlite3"
    return {kind: snapshot(path) for kind, path in
            (("owner", owner), ("other", other), ("shared", shared))}


def run_phase(phase, info, old, new):
    app, home = Path.cwd(), Path.home()
    assert app.name == "app" and app.parent.parent == BASE and app.parent.name.startswith("upgrade-")
    assert home == app.parent / "home" and (app.parent / "scratch").is_file()
    sys.path.insert(0, str(app))
    import mia_update as update
    import mia_maintenance as maintenance
    import mia_release as release
    import mia_rc_migrate as rc
    from mia_desktop_session import DesktopSession

    commit = info["projection_commit"]
    version = "0.9.8" if phase == "candidate" else "0.9.7"
    assert release.installed_version(app) == version
    assert maintenance.DATABASE == home / ".mia/mind.sqlite3"
    selection = rc._selection(home, OLD)
    local = app / "unmanaged.txt"

    def check_files(identifier, files):
        assert update.load_manifest(app) == {"commit": identifier, "files": files}
        assert (app / update.COMMIT_MARKER).read_text().strip() == identifier
        assert all(update.digest(app / path) == digest for path, digest in files.items())
        assert not any((app / path).exists() for path in (old.keys() | new.keys()) - files.keys())
        assert local.read_text() == "local fixture"

    if phase == "install":
        update.write_json(app / update.MANIFEST, update.source_manifest(app, OLD), app)
        (app / update.COMMIT_MARKER).write_text(OLD + "\n")
        local.write_text("local fixture")
        selection.parent.mkdir(parents=True)
        selection.write_text(json.dumps(rc._receipt(OLD, GENERATION)))
        with closing(DesktopSession()) as session:
            session.configure("en", False, None, "manual")
            session.choose_voice("Dora", False, None, regional=True)
            session.respond("/remember My name is Vera León.", print)
            session.shared.edit("Our project colour is green.", "owner")
            session.create_profile("Guest")
            session.configure("es", False, None, "always")
            session.respond("/remember Mi color favorito es azul.", print)
    if phase == "candidate":
        check_files(commit, new)
    else:
        check_files(OLD, old)
    assert json.loads(selection.read_text()) == rc._receipt(OLD, GENERATION)
    state = profile_state(home)
    if phase == "candidate":
        assert state == profile_state(home, True)
    if phase == "restored":
        assert json.dumps(state) == (app.parent / "before-rollback.json").read_text()
    with closing(DesktopSession()) as session:
        assert [row["name"] for row in session.profiles()] == ["Owner", "Guest"]
        assert session.preferences()["language"] == "en" and session.preferences()["voice"] == "Dora"
        assert session.preferences()["regional_voice"] and session.preferences()["keyboard_mode"] == "manual"
        owner = session.respond("/memory", print)["text"]
        assert "Vera León" in owner and "azul" not in owner
        assert session.shared.records(None)[0]["original_statement"] == "Our project colour is green."
        if phase == "candidate":
            assert profile_state(home) == state
            session.respond("/remember The new folder is red.", print)
        if phase == "restored":
            assert "The new folder is red." in owner
        session.switch_profile(session.profiles()[1]["id"])
        assert session.preferences()["language"] == "es" and session.preferences()["keyboard_mode"] == "always"
        guest = session.respond("/memory", print)["text"]
        assert "azul" in guest and "Vera León" not in guest and "folder" not in guest

    receipt = dict(version=version, managed_files=len(old if version == "0.9.7" else new),
                   owner=owner, guest=guest, synthetic_receipt_intact=True, profile_isolation=True)
    state = profile_state(home)
    if phase == "install":
        def local_download(url, limit):
            assert url == maintenance.ARCHIVE_URL + commit
            data = (PACKAGE / "application.zip").read_bytes()
            assert len(data) == info["archive_bytes"] <= limit
            return data

        with (nullcontext() if LIVE else patch.object(maintenance, "request_bytes", local_download)):
            if LIVE:
                release_offer = release.check_release(app)
                assert release_offer == release.Release("0.9.8",commit,info["projection_tree"]), release_offer
                receipt["live_feed"]=vars(release_offer)
            try:
                release.install_release(app, release.Release("0.9.8", commit, "0" * 40))
            except ValueError as exc:
                assert "Git tree" in str(exc)
                receipt["mismatched_tree_rejected"] = True
            else:
                raise AssertionError("Wrong Git tree accepted")
            check_files(OLD, old)
            assert not update.rollback_available(app) and profile_state(home) == state
            approved = release_offer if LIVE else release.Release("0.9.8", commit, info["projection_tree"])
            assert release.install_release(app, approved)
            assert not release.install_release(app, approved)
        check_files(commit, new)
        assert profile_state(home, True) == state
        receipt["verified_automatic_backups"] = list(state)
    if phase == "candidate":
        assert update.rollback_available(app) and rc._prior_selection(app, home, commit) == selection
        receipt["synthetic_prior_selection_found"] = True
        (app.parent / "before-rollback.json").write_text(json.dumps(state))
        assert maintenance.rollback_update(app)
        check_files(OLD, old)
    assert profile_state(home) == state
    receipt["unchanged_sql_rows"] = {key: {name: len(rows) for name, rows in tables.items()}
                                      for key, tables in state.items()}
    (app.parent / (phase + ".json")).write_text(json.dumps(receipt))


def main():
    assert __debug__ and sys.platform == "linux" and not BASE.is_symlink()
    info = json.loads((PACKAGE / "package-report.json").read_text())
    old = contents(BASE / "097.zip", OLD, OLD_SHA)
    new = contents(PACKAGE / "application.zip", info["projection_commit"], info["archive_sha256"])
    assert {k: v for k, v in old.items() if k.startswith("assets/")} == {
        k: v for k, v in new.items() if k.startswith("assets/")}
    if len(sys.argv) == 2:
        def offline(event, args):
            if event == "socket.connect":
                raise PermissionError("Offline transaction")
        if LIVE and sys.argv[1]=="install":
            def audit(event,args):
                if event=="urllib.Request":
                    print("GET",args[0], file=sys.stderr)
            sys.addaudithook(audit)
        else:
            sys.addaudithook(offline)
        assert sys.argv[1] in ("install", "candidate", "restored")
        run_phase(sys.argv[1], info, old, new)
        return
    source = BASE / ("Mia-" + OLD)
    assert {p.relative_to(source).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in source.rglob("*") if p.is_file()} == old
    results = {"baseline": OLD, "baseline_sha256": OLD_SHA, "source": info["source"],
               "candidate_commit": info["projection_commit"], "candidate_sha256": info["archive_sha256"],
               "assets_unchanged": sum(path.startswith("assets/") for path in old),
               "scope": "Linux local ZIP and synthetic native selection. No public feed, Windows dependency setup, engine launch, speech or playback."}
    if LIVE:
        results["scope"] = "Published 0.9.7 feed and download, synthetic profiles and engine receipt. No Windows, engine or microphone."
    with TemporaryDirectory(prefix="upgrade-", dir=BASE) as temporary:
        root = Path(temporary)
        app = shutil.copytree(source, root / "app")
        (root / "home").mkdir()
        (root / "scratch").touch()
        for phase in ("install", "candidate", "restored"):
            subprocess.run([sys.executable, "-I", "-B", Path(__file__).resolve(), phase], cwd=app,
                           env={**{k:v for k,v in os.environ.items() if LIVE and k.upper() in
                                    {"HTTPS_PROXY","HTTP_PROXY","NO_PROXY","SSL_CERT_FILE","SSL_CERT_DIR"}},
                                "HOME": str(root / "home"), "TMPDIR": str(root), "PATH": os.defpath,
                                "MIA_VERIFY_LIVE":str(int(LIVE))},
                           stdout=sys.stderr, check=True)
            results[phase] = json.loads((root / (phase + ".json")).read_text())
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
