"""Only disposable Windows CI. Start with the real installed 0.9.7 and its selected native engine.

Before publication only the release metadata and download transport are fixtures.
Live mode observes the real URLs, with no HTTP replacements in the application.
"""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from threading import Event
import time
from urllib.request import urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
OLD = "706f065242d0b6b0df25dc893f1983d2511f331a"
OLD_SHA = "30c308db162b39b479f90b847327bc31cd74798f8fe12440c5e691c18a01c684"
NEW = "fab52cee18ac96adcc41f28c540f0e7f09e33d1b"
NEW_SHA = "ca6fffcac52c5de55ebda6000f5ba87e2c4d397c2788d6ede5ef66b98fe46fab"
TREE = "69a49a03a2b85e15a6dee6cfafb4263994fe9973"
REPO = "https://github.com/BitsTested/Mia"
CODE = "https://codeload.github.com/BitsTested/Mia/zip/" + NEW


def fetch(url, output, expected=None):
    with urlopen(url, timeout=90) as response:
        data = response.read(24 * 1024**2)
    assert 0 < len(data) < 24 * 1024**2
    digest = sha256(data).hexdigest()
    if expected:
        assert digest == expected, digest
    output.write_bytes(data)
    return digest


def inspect_package(archive, commit):
    with ZipFile(archive) as z:
        names = [i.filename for i in z.infolist() if not i.is_dir()]
        prefix = "Mia-" + commit + "/"
        assert all(n.startswith(prefix) for n in names)
        files = {n[len(prefix):]: sha256(z.read(n)).hexdigest() for n in names}
        assert len(files) == len(names) == (132 if commit==OLD else 134)
        return files


def installed(app, revision, files):
    manifest = json.loads((app / "MIA-SOURCE-MANIFEST.json").read_bytes())
    assert manifest == dict(commit=revision, files=files)
    for name, digest in files.items():
        assert sha256((app / name).read_bytes()).hexdigest() == digest, name
    assert (app / "unmanaged.txt").read_bytes() == b"keep"


def phase(work, name):
    app = work / "app"
    assert Path.home() == work / "home" and Path.cwd() == app
    sys.path.insert(0, str(app))
    import mia_update as update
    from mia_installation import prepare, installation_status
    from mia_start import environment_python, installation_voice_dir
    from mia_desktop_session import DesktopSession
    from mia_rc_migrate import active
    sys.path.append(str(HERE.parent / "rc096"))
    from windows import migrate, progress
    if name == "provision":
        files = update.source_manifest(app, OLD)
        prepare(app, OLD, progress, Event())
        update.write_json(app / update.MANIFEST, files, app)
        (app / update.COMMIT_MARKER).write_text(OLD + "\n", encoding="ascii")
        (app / "unmanaged.txt").write_bytes(b"keep")
        rev, receipt = installation_status(app)
        assert rev == OLD and receipt and receipt["model_mode"] == "isolated"
        path = environment_python(installation_voice_dir(Path.home(), receipt["speech"]))
        assert path.is_file()
        (work / "python.txt").write_text(str(path), encoding="utf8")
        return
    if name == "seed":
        migrate(app)
        with closing(DesktopSession()) as s:
            s.configure("en", False, None, "manual")
            s.choose_voice("Dora", False, None, regional=True)
            s.respond("/remember My name is Vera León.", progress)
            s.respond("/location Sample Town", progress)
            s.shared.edit("The sample crate is blue.", "owner")
            s.create_profile("Guest")
            s.configure("es", False, None, "always")
            s.respond("/remember Mi color favorito es azul.", progress)
        paths = active(app)
        (work / "generation.txt").write_text(str(paths.binary), encoding="utf8")
        return
    assert name in ("updated", "restored")
    assert installation_status(app)[0] == (NEW if name == "updated" else OLD)
    paths = active(app)
    assert paths and str(paths.binary) == (work / "generation.txt").read_text(encoding="utf8")
    with closing(DesktopSession()) as s:
        prefs = s.preferences()
        assert prefs["language"] == "en" and not prefs["spoken"]
        assert prefs["voice"] == "Dora" and prefs["regional_voice"] and prefs["keyboard_mode"] == "manual"
        assert s.mind.awareness.location()["city"]=="Sample Town"
        assert s.mind.db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        owner = s.respond("/memory", progress)["text"]
        assert "Vera León" in owner and "turquoise" in owner and "azul" not in owner
        assert s.shared.records(None)[0]["original_statement"] == "The sample crate is blue."
        if name == "updated":
            assert update.rollback_available(app)
            assert "UTC" in s.respond("What time zone am I in?",progress)["text"]
            s.respond("Hard memorize this: My favorite drink is coffee.",progress)
            assert "coffee" in s.respond("/memory",progress)["text"]
        else:
            assert "coffee" in owner
        if name=="updated":
            assert "Vera León" in s.respond("¿Cómo me llamo?", progress)["text"]
        s.switch_profile(next(p["id"] for p in s.profiles() if p["name"] == "Guest"))
        assert s.preferences()["language"] == "es" and s.preferences()["keyboard_mode"] == "always"
        guest = s.respond("/memory", progress)["text"]
        assert "azul" in guest and "Vera León" not in guest
    print("Verified installed native generation, profiles, shared memory and preferences", name, flush=True)


def main():
    assert __debug__ and sys.platform == "win32" and sys.version_info[:2] == (3, 12)
    assert os.getenv("GITHUB_REPOSITORY") == "BitsTested/Mia"
    assert os.getenv("GITHUB_REF") == "refs/heads/mia/098-development"
    assert os.getenv("RUNNER_ENVIRONMENT") == "github-hosted" and os.getenv("GITHUB_ACTIONS") == "true"
    work = Path(os.environ["RUNNER_TEMP"]).resolve() / "owner098"
    if len(sys.argv) == 2:
        return phase(work, sys.argv[1])
    live = os.environ["EXAM"] == "live"
    assert live or os.environ["EXAM"] == "preflight"
    work.mkdir()
    app, home, kit = work / "app", work / "home", work / "kit"
    kit.mkdir()
    local = home / "AppData/Local"
    local.mkdir(parents=True)
    prior = work / "097.zip"
    fetch(REPO + "/releases/download/v0.9.7/application.zip", prior, OLD_SHA)
    old = inspect_package(prior, OLD)
    with ZipFile(prior) as archive:
        archive.extractall(work)
    (work / ("Mia-" + OLD)).rename(app)
    # Reuse the existing Tk observer. Its legacy "bridge" URL is the projection itself.
    package = kit / "legacy-bridge.zip"
    codeload = fetch(CODE, package)
    new = inspect_package(package, NEW)
    assert {n for n in old if n.startswith("assets/") and old[n] == new[n]} == {
        n for n in new if n.startswith("assets/")}
    if live:
        attached = kit / "application.zip"
        fetch(REPO + "/releases/download/v0.9.8/application.zip", attached, NEW_SHA)
        assert inspect_package(attached, NEW) == new
    shutil.copyfile(HERE.parent / "release_acceptance/sitecustomize.py", kit / "sitecustomize.py")
    (kit / "acceptance.json").write_text(json.dumps(dict(baseline_version="0.9.7",
        target_version="0.9.8", bridge=NEW, bridge_tree=TREE, projection_commit=NEW)), encoding="utf8")
    env = dict(os.environ, USERPROFILE=str(home), HOME=str(home), LOCALAPPDATA=str(local),
               APPDATA=str(home / "AppData/Roaming"), HF_HOME=str(home / "hf"),
               OLLAMA_MODELS=str(home / ".mia/runtime/pinned-models"), TEMP=str(work), TMP=str(work))
    for key in ("GITHUB_TOKEN", "GH_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_PAT", "PYTHONPATH"):
        env.pop(key, None)

    def run(python, action):
        subprocess.run([python, "-I", "-B", Path(__file__).resolve(), action],
                       env=env, cwd=app, timeout=1200, check=True)
    run(sys.executable, "provision")
    python = (work / "python.txt").read_text(encoding="utf8")
    run(python, "seed")
    installed(app, OLD, old)
    ui = dict(env, MIA_CONTROLLED_KIT=str(kit), MIA_CONTROLLED_WORK=str(work),
              PYTHONPATH=str(kit), MIA_CONTROLLED_AUTOMATE="1", RC096_CI_CHAIN="1",
              RC096_LIVE="1" if live else "0")
    first = subprocess.Popen([python, str(app / "mia_desktop.pyw")], cwd=app, env=ui)
    deadline = time.monotonic() + 600
    while not (work / "previous-window-reopened").exists():
        assert not (work / "ui-error.txt").exists(), (work / "ui-error.txt").read_text(encoding="utf8")
        if (work / "canonical-window-reopened").exists() and not (work / "canonical-verified").exists():
            installed(app, NEW, new)
            run(python, "updated")
            (work / "canonical-verified").touch()
        if time.monotonic() > deadline:
            raise TimeoutError([p.name for p in work.iterdir()])
        time.sleep(.3)
    assert first.wait(timeout=20) == 0
    assert all((work / flag).is_file() for flag in ("confirmed-upgrade","confirmed-rollback","canonical-verified"))
    installed(app, OLD, old)
    run(python, "restored")
    if live:
        for part in ("feed", "commit", "bridge"):
            assert (work / f"live-{part}.txt").is_file()
    answer = json.loads((work / "native-window.json").read_bytes())
    runtime = answer["runtime"]
    assert answer["ack"] and answer["answer"] and runtime["engine"] == "llama.cpp-b13171"
    assert runtime["native_requests"] == 1 and runtime["runtime_verified_owned"]
    evidence = dict(live=live, workflow=os.environ["GITHUB_SHA"], prior=OLD, installed=NEW,
                    application_tree=TREE, updater_archive=codeload, files=len(new),
                    check_updates=True, native_selection_reused=True, owner_en=True, guest_es=True,
                    bilingual_recall=True, shared_memory=True, app_rollback=True, native_reply=answer)
    (work / "proof.json").write_text(json.dumps(evidence, indent=2)+"\n", encoding="utf8")
    print(evidence)


if __name__ == "__main__":
    main()
