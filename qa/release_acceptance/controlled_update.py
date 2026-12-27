"""Run a controlled update through the exact previous desktop application."""
import argparse
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from zipfile import ZipFile

BASELINE = "14fe24cec741d90cbcc8287147a38636b91f7b3c"
BASELINE_SHA256 = "a27bf530558f3dc4215286983ab0ac06e4c61a5d0eb853ab872d31f2a47860ec"
PUBLISHED_093 = "42fe8f99a49c6df40d2ed80af1aa60f4246123ce"
PUBLISHED_093_SHA256 = "c449bff83c5b7a3bc6622a67c80b79e82a3845d7408f780f3570fa3fa13dc5f7"
PUBLISHED_094 = "3420b71195d8641e48f2614b73b7011b9e91acf1"
PUBLISHED_094_SHA256 = "d84ddba7936f99c000216606b626513d7228062f5d3ee831de4da1435ded3310"
# The public tag points at the compatibility bridge. The actual desktop
# in the official application.zip is the pinned projection below.
PUBLISHED_095 = "63d6689026f9d22a801f4577c9eb5434d526970f"
PUBLISHED_095_SHA256 = "44d67a87a81d4390614567e491d750c8c5bdf68ab9e02b742dc2b6bf14e54ae6"
MODEL_MANIFEST = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
MODEL_TAG_PATH = ("manifests", "registry.ollama.ai", "library", "qwen3", "4b-instruct-2507-q4_K_M")
HERE = Path(__file__).resolve().parent

SEED = """
from pathlib import Path
from mia_desktop_session import DesktopSession
s = DesktopSession(Path.home()/".mia"/"mind.sqlite3", model=object(), speech=object())
try:
    s.respond("Remember that my favorite color is emerald.", lambda _:None)
    s.configure("es", False, None)
    s.choose_voice("Claude", False, lambda _:None)
    s.create_profile("Release acceptance fixture")
    s.respond("Remember that my favorite color is orange.", lambda _:None)
finally:
    s.close()
"""

VERIFY = """
from pathlib import Path
import sys
from mia_desktop_session import DesktopSession
from mia_release import installed_version
assert installed_version(Path.cwd()) == sys.argv[1]
s = DesktopSession(Path.home()/".mia"/"mind.sqlite3", model=object(), speech=object())
try:
    assert s.preferences()["voice"] == "Claude" and s.preferences()["language"] == "es"
    first = s.respond("/memory", lambda _:None)["text"]
    assert "emerald" in first and "orange" not in first
    alternate = next(p["id"] for p in s.profiles() if p["name"] == "Release acceptance fixture")
    s.switch_profile(alternate)
    second = s.respond("/memory", lambda _:None)["text"]
    assert "orange" in second and "emerald" not in second
finally:
    s.close()
"""


def sha(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def baseline_details(upgrade_093, upgrade_094=False, upgrade_095=False):
    if sum((upgrade_093, upgrade_094, upgrade_095)) > 1:
        raise ValueError("Select a single official baseline.")
    if upgrade_095:
        return (PUBLISHED_095, PUBLISHED_095_SHA256, "0.9.5",
                "https://github.com/BitsTested/Mia/releases/download/v0.9.5/application.zip")
    if upgrade_094:
        return (PUBLISHED_094, PUBLISHED_094_SHA256, "0.9.4",
                "https://github.com/BitsTested/Mia/releases/download/v0.9.4/application.zip")
    if upgrade_093:
        return (PUBLISHED_093, PUBLISHED_093_SHA256, "0.9.3",
                "https://github.com/BitsTested/Mia/releases/download/v0.9.3/application.zip")
    return BASELINE, BASELINE_SHA256, "0.9.0", "https://codeload.github.com/BitsTested/Mia/zip/" + BASELINE


def build_kit(delivery, kit, *, upgrade_093=False, upgrade_094=False, upgrade_095=False):
    kit.mkdir(parents=True)
    revision, checksum, version, url = baseline_details(upgrade_093, upgrade_094, upgrade_095)
    baseline = kit / f"MIA-{version}.zip"
    with urlopen(url, timeout=40) as response:
        baseline.write_bytes(response.read(40 * 1024**2 + 1))
    if sha(baseline) != checksum:
        raise ValueError(f"The exact published {version} archive did not match its verified digest.")
    package = json.loads((delivery / "package-report.json").read_text(encoding="utf-8"))
    bridge = json.loads((delivery / "legacy-delivery.json").read_text(encoding="utf-8"))
    if not (upgrade_093 or upgrade_094 or upgrade_095):
        assert BASELINE in bridge["legacy_baselines"]
    assert bridge["canonical"] == package["projection_commit"]
    for name in ("application.zip", "legacy-bridge.zip"):
        shutil.copyfile(delivery / name, kit / name)
    meta = {**bridge, **{key:package[key] for key in ("source","projection_commit","projection_tree",
                                                      "archive_sha256","archive_bytes","expanded_bytes")}}
    meta.update(baseline=revision, baseline_sha256=checksum, baseline_version=version,
                target_version=bridge.get("version", "0.9.2"))
    (kit / "acceptance.json").write_text(json.dumps(meta, indent=2)+"\n", encoding="utf-8")
    for name in ("controlled_update.py","sitecustomize.py"):
        shutil.copyfile(HERE / name, kit / name)
    launcher = "Start-Controlled-Update.cmd"
    (kit / launcher).write_text((HERE / launcher).read_text(encoding="ascii"), encoding="ascii", newline="\r\n")
    if upgrade_094 and meta["target_version"] != "0.9.5":
        raise ValueError("Expected the 0.9.5 recovery candidate.")
    if upgrade_095:
        check_kit(kit)
        shutil.copyfile(HERE / "READ-ME-096.md", kit / "READ-ME-ALLY.md")
    elif meta["target_version"] == "0.9.5":
        shutil.copyfile(HERE / "READ-ME-095.md", kit / "READ-ME-ALLY.md")
    elif meta["target_version"] == "0.9.4":
        shutil.copyfile(HERE / "READ-ME-ALLY.md", kit / "READ-ME-ALLY.md")


def check_kit(kit):
    meta = json.loads((kit/"acceptance.json").read_text(encoding="utf-8"))
    prior = meta.get("baseline_version", "0.9.0")
    revision, baseline_sha, version, _ = baseline_details(prior == "0.9.3", prior == "0.9.4", prior == "0.9.5")
    if meta["baseline"] != revision or version != prior:
        raise ValueError("Controlled update kit does not identify the exact released baseline.")
    meta.setdefault("baseline_version", version)
    meta.setdefault("target_version", "0.9.2")
    for name, expected in (
        (f"MIA-{version}.zip", baseline_sha),
        ("legacy-bridge.zip", meta["bridge_zip_sha256"]),
        ("application.zip", meta["archive_sha256"]),
    ):
        if sha(kit / name) != expected:
            raise ValueError("Controlled update kit failed the SHA-256 check for " + name)
    if prior == "0.9.5":
        if (meta["target_version"] != "0.9.6" or meta["canonical"] != meta["projection_commit"]
                or meta["baseline_sha256"] != baseline_sha):
            raise ValueError("Expected the 0.9.6 correction from the official 0.9.5 baseline.")
        with ZipFile(kit / "application.zip") as app:
            root = "Mia-" + meta["projection_commit"] + "/"
            if app.read(root + "MIA-VERSION.txt").strip() != b"0.9.6":
                raise ValueError("Application version mismatch.")
    return meta


def verify_installed(kit, installed):
    meta = check_kit(kit)
    version = meta["baseline_version"]
    with ZipFile(kit / f"MIA-{version}.zip") as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            relative = entry.filename.split("/", 1)[1]
            file = installed / relative
            if file.is_symlink() or not file.is_file() or file.read_bytes() != archive.read(entry):
                raise ValueError(f"Installed source differs from the exact {version} archive at " + relative)
    print(f"Exact {version} source matched. Source check only.")

def verify_candidate_assets(kit, installed, commit):
    with ZipFile(kit / "application.zip") as archive:
        prefix = f"Mia-{commit}/"
        sprites = [name for name in archive.namelist()
                   if name.startswith(prefix + "assets/sprites/")]
        assert sprites
        for name in sprites:
            relative = name.removeprefix(prefix)
            assert (installed / relative).read_bytes() == archive.read(name)


def compare_approved_art(kit, commit):
    """Preserve the full set, including idle, walking and exercise sprites."""
    def sprites(path, revision):
        prefix = f"Mia-{revision}/assets/sprites/"
        with ZipFile(path) as archive:
            return {n.removeprefix(prefix): sha256(archive.read(n)).digest()
                    for n in archive.namelist() if n.startswith(prefix) and not n.endswith("/")}
    prior = sprites(kit / "MIA-0.9.5.zip", PUBLISHED_095)
    current = sprites(kit / "application.zip", commit)
    if not prior or current != prior:
        raise ValueError("The approved 0.9.5 sprite set changed.")
    return len(prior)


def existing_model_cache(home):
    """Discover a compatible cache before replacing HOME for the rehearsal."""
    configured = os.environ.get("OLLAMA_MODELS")
    candidates = [home / ".mia" / "runtime" / "pinned-models", home / ".ollama" / "models"]
    if configured:
        candidates.insert(0, Path(configured).expanduser())
    for cache in candidates:
        try:
            with (cache.joinpath(*MODEL_TAG_PATH)).open("rb") as file:
                data = file.read(8193)
            if len(data) > 8192 or sha256(data).hexdigest() != MODEL_MANIFEST:
                continue
            manifest = json.loads(data)
            if all((cache / "blobs" / record["digest"].replace(":", "-")).stat().st_size == record["size"]
                   for record in (manifest["config"], *manifest["layers"])):
                # The verified dependency preparer rechecks every blob digest
                # before reuse and acquires missing assets in the isolated home.
                return cache.resolve(strict=True)
        except OSError:
            continue
    return None


def copy_review_model(source, home):
    """Copy only pinned Qwen blobs. Never give the review runtime a writable production path."""
    with source.joinpath(*MODEL_TAG_PATH).open("rb") as stream:
        data = stream.read(8193)
    if sha256(data).hexdigest() != MODEL_MANIFEST:
        raise ValueError("The selected cache does not contain the pinned Qwen manifest.")
    manifest = json.loads(data)
    records = (manifest["config"], *manifest["layers"])
    if shutil.disk_usage(home).free < sum(item["size"] for item in records) + 1024**3:
        raise OSError("Insufficient storage for the disposable model copy and working space.")
    destination = home / ".ollama" / "models"
    print("Preparing a private copy of the verified Qwen files for this rehearsal...", flush=True)
    with tempfile.TemporaryDirectory(dir=home) as scratch:
        staged = Path(scratch) / "models"
        (staged / "blobs").mkdir(parents=True)
        for record in records:
            digest = record["digest"].removeprefix("sha256:")
            relative = Path("blobs") / ("sha256-" + digest)
            if (source / relative).stat().st_size != record["size"]:
                raise ValueError("Unexpected model blob size.")
            shutil.copyfile(source / relative, staged / relative)
            if sha(staged / relative) != digest:
                raise ValueError("Model integrity check failed. The original cache was left untouched.")
        target = staged.joinpath(*MODEL_TAG_PATH)
        target.parent.mkdir(parents=True)
        target.write_bytes(data)
        destination.parent.mkdir(exist_ok=True)
        staged.rename(destination)


def isolate_review(env, work):
    home = work / "home"
    # Do not accept redirected storage (including on reopening an existing rehearsal).
    for root, folders, files in os.walk(work):
        file_names = set(files)
        for name in folders + files:
            path = Path(root) / name
            if (path.is_symlink() or getattr(path, "is_junction", lambda: False)()
                    or (name in file_names and path.stat().st_nlink > 1)):
                raise ValueError("This rehearsal contains linked files or directories. Use a fresh copy.")
    for key in list(env):
        if key.startswith(("OLLAMA_", "HF_", "MIA_", "PIP_")) and key not in {
                "MIA_CONTROLLED_WORK", "MIA_CONTROLLED_KIT"}:
            del env[key]
    for key in ("PYTHONHOME", "PYTHONUSERBASE", "VIRTUAL_ENV", "TRANSFORMERS_CACHE"):
        env.pop(key, None)
    temp = home / "temp"
    temp.mkdir(exist_ok=True)
    env.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp),
               PYTHONNOUSERSITE="1", PIP_CONFIG_FILE=os.devnull,
               XDG_CACHE_HOME=str(home / ".cache"), HF_HOME=str(home / ".cache" / "huggingface"),
               OLLAMA_MODELS=str(home / ".ollama" / "models"))
    (work / "diagnostics").mkdir(exist_ok=True)


def launch(kit, work, *, automatic=False, model_cache=None):
    meta = check_kit(kit)
    receipt = work / "rehearsal.json"
    home = work / "home"
    app = work / "app"
    version = meta["baseline_version"]
    if any(path.is_symlink() or getattr(path, "is_junction", lambda: False)() for path in (work, home, app, receipt)):
        raise ValueError("The controlled installation must use its own local directories.")
    new_session = not work.exists()
    if new_session:
        work.mkdir(parents=True)
        home.mkdir()
        with ZipFile(kit/f"MIA-{version}.zip") as archive:
            # The exact known source archive was hash-verified above.
            archive.extractall(work)
        (work / ("Mia-" + meta["baseline"])).rename(app)
        if version in ("0.9.3", "0.9.4", "0.9.5"):
            # Represent the manifest written by a successful canonical update.
            files = {p.relative_to(app).as_posix(): sha(p) for p in app.rglob("*") if p.is_file()}
            (app / "MIA-SOURCE-MANIFEST.json").write_text(
                json.dumps({"commit": meta["baseline"], "files": files}), encoding="utf-8")
        if not automatic and model_cache is None:
            model_cache = existing_model_cache(Path.home())
    else:
        if automatic or not receipt.is_file():
            raise ValueError("Select a fresh directory for this controlled test.")
        saved = json.loads(receipt.read_text(encoding="utf-8"))
        if saved.get("application") != meta["projection_commit"] or not (home.is_dir() and app.is_dir()):
            raise ValueError("The existing rehearsal directory belongs to a different application.")
        if version != "0.9.5" and model_cache is None and saved.get("model_cache"):
            model_cache = Path(saved["model_cache"])
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home),
               APPDATA=str(home/"AppData"/"Roaming"), LOCALAPPDATA=str(home/"AppData"/"Local"),
               PYTHONPATH=str(kit), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
               MIA_CONTROLLED_KIT=str(kit), MIA_CONTROLLED_WORK=str(work))
    for key in ("GH_TOKEN","GITHUB_TOKEN","GH_ENTERPRISE_TOKEN","GITHUB_PAT","OLLAMA_MODELS",
                "MIA_RESTART_ACK","MIA_CONTROLLED_AUTOMATE","MIA_096_RC_STAGE"):
        env.pop(key,None)
    if version == "0.9.5":
        isolate_review(env, work)
        # Only the isolated launcher can offer this one-time managed check.
        # Declining keeps Ollama and its cache. A rollback must not re-enroll.
        if new_session and not automatic:
            from tkinter import messagebox
            if messagebox.askyesno("MIA isolated review",
                    "After updating this temporary copy, download and verify the 25 MB "
                    "llama.cpp CPU engine and test it with the existing Qwen model? "
                    "Choose No to keep Ollama."):
                env["MIA_096_RC_STAGE"] = "1"
        if new_session and model_cache:
            copy_review_model(model_cache, home)
    elif model_cache:
        env["OLLAMA_MODELS"] = str(model_cache.resolve(strict=new_session))
    chain = automatic and os.environ.get("RC096_CI_CHAIN") == "1"
    if chain:
        if not (version == "0.9.5" and sys.platform == "win32" and __debug__
                and os.getenv("GITHUB_ACTIONS") == "true" and os.getenv("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.getenv("GITHUB_REPOSITORY") == "BitsTested/Mia"
                and os.getenv("GITHUB_REF") in ("refs/heads/mia/096-rc-recovery","refs/heads/mia/096-foundation-rebuild","refs/heads/mia/096-final-qualification","refs/heads/mia/096-conversation-final-recovery", "refs/heads/mia/096-experience-recovery", "refs/heads/mia/096-overnight-recovery", "refs/heads/mia/096-cognitive-generalization", "refs/heads/mia/096-owner-recovery")
                and work.parent.resolve() == Path(os.environ["RUNNER_TEMP"]).resolve()):
            raise RuntimeError("Provisioned rehearsal requires disposable Windows CI.")
        if os.environ.get("RC096_OWNER") != "1":
            env["MIA_096_RC_STAGE"] = "1"
    if automatic:
        env["MIA_CONTROLLED_AUTOMATE"] = "1"
    if new_session:
        subprocess.run([sys.executable, "-c", SEED], cwd=app, env=env, check=True, timeout=30)
        receipt.write_text(json.dumps({"application": meta["projection_commit"],
                                       "model_cache": None if version == "0.9.5" else env.get("OLLAMA_MODELS")}), encoding="utf-8")
    if automatic:
        (app / "acceptance-local.txt").write_text("local fixture",encoding="ascii")
        (home / ".ollama").mkdir(exist_ok=True)
        model = home / ".ollama" / "model-fixture"
        model.write_bytes(b"existing model fixture")
        expected = sha(model)
    with (work/"launcher.log").open("w",encoding="utf-8") as log:
        child = subprocess.Popen([sys.executable,str(app/"mia_desktop.pyw")], cwd=app, env=env,
                                 stdout=log, stderr=log)
    if not automatic:
        print(f"Controlled MIA opened. Use Check updates in the {version} window.")
        print("The same launcher reopens this test session and its saved profiles.")
        print(f"Disposable rehearsal directory: {work}")
        return

    art_count = None
    # Installation includes verified runtime, weights and speech downloads.
    # Do not change any application deadlines, including the desktop ACK.
    deadline = time.monotonic() + (1200 if chain else 180)
    while not (work / "previous-window-reopened").exists():
        error = work / "ui-error.txt"
        if error.is_file():
            raise RuntimeError(error.read_text(encoding="utf-8"))
        if (work / "canonical-window-reopened").exists() and not (work / "canonical-verified").exists():
            subprocess.run([sys.executable,"-c",VERIFY,meta["target_version"]],cwd=app,env=env,check=True,timeout=30)
            verify_candidate_assets(kit, app, meta["projection_commit"])
            if version == "0.9.5":
                art_count = compare_approved_art(kit, meta["projection_commit"])
            assert sha(model) == expected
            (work / "canonical-verified").touch()
        if time.monotonic() >= deadline:
            if child.poll() is None:
                child.terminate()
            log = (work/"launcher.log").read_text(encoding="utf-8")
            raise TimeoutError("Controlled app cycle did not complete.\n" + log[-2500:])
        time.sleep(.25)
    assert all((work/name).exists() for name in
               ("confirmed-upgrade","confirmed-rollback","canonical-window-reopened"))
    assert sha(model) == expected
    assert (app / "acceptance-local.txt").read_text(encoding="ascii") == "local fixture"
    verify_installed(kit, app)
    subprocess.run([sys.executable,"-c",VERIFY,version],cwd=app,env=env,check=True,timeout=30)
    auto_export = False
    if version == "0.9.5":
        for report in (work / "diagnostics").glob("MIA-0.9.6-*.json"):
            data = json.loads(report.read_text(encoding="utf-8"))
            if (data["application_version"] == "0.9.6"
                    and data["application_checkpoint"] == meta["projection_commit"]):
                auto_export = True
        if not auto_export:
            raise RuntimeError("Candidate did not produce a checkpoint-matched automatic diagnostic.")
    real_preflight = (work / "preflight-real-imports").exists()
    if version in ("0.9.3", "0.9.4", "0.9.5"):
        assert real_preflight, "The bridge did not execute real preflight imports with bytecode suppression."
    if chain:
        record = json.loads((work / "native-window.json").read_bytes())
        assert record["runtime"]["runtime_verified_owned"] and record["runtime"]["native_requests"] == 1
        assert record["runtime"]["engine"] == "llama.cpp-b13171" and record["ack"] and record["answer"]
    live = os.environ.get("RC096_LIVE") == "1"
    owner = os.environ.get("RC096_OWNER") == "1"
    if owner:
        assert (work / ("consented-native" if chain else "declined-native")).is_file()
    if live:
        assert chain and owner
        for part in ("feed", "commit", "bridge", "archive"):
            assert (work / f"live-{part}.txt").is_file(), part
    (work / "controlled-ui.json").write_text(json.dumps({
        "source":meta["source"], "baseline":meta["baseline"], "baseline_version":version, "bridge":meta["bridge"],
        "target_version":meta["target_version"], "published_baseline_sha256":meta["baseline_sha256"],
        "profile_memory_isolation_verified":True, "unchanged_095_sprite_files":art_count,
        "canonical":meta["projection_commit"], "system":sys.platform,
        "stock_check_updates_clicked_and_confirmed":True, "new_window_reopened":True,
        "stock_restore_confirmed":True, "old_window_reopened":True,
        "original_source_verified_after_restore":True, "two_profiles_and_preferences_verified":True,
        "candidate_sprite_bytes_verified":True, "model_fixture_and_local_file_preserved":True,
        "real_preflight_imports_verified":real_preflight,
        "candidate_diagnostic_checkpoint_verified":auto_export,
        "delivery":"public GitHub release and downloads" if live else "controlled release and archives",
        "owner_engine_prompt":("yes" if chain else "no") if owner else None,
        "runtime_and_audio":("provisioned native engine, simulated consent, no physical audio" if chain
                             else "outside this automated GUI fixture"),
    },indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--make-kit", nargs=2, type=Path, metavar=("PACKAGE_DIRECTORY", "KIT"))
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument("--upgrade-095", action="store_true", help="Use the exact published 0.9.5 application baseline.")
    baseline.add_argument("--upgrade-094", action="store_true", help="Use the exact published 0.9.4 application baseline.")
    baseline.add_argument("--upgrade-093", action="store_true", help="Use the exact published 0.9.3 application baseline.")
    parser.add_argument("--kit", type=Path, default=HERE)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--verify-installed", type=Path)
    parser.add_argument("--model-cache", type=Path)
    parser.add_argument("--automate", action="store_true")
    args = parser.parse_args()
    if args.make_kit:
        build_kit(*args.make_kit, upgrade_093=args.upgrade_093, upgrade_094=args.upgrade_094, upgrade_095=args.upgrade_095)
    elif args.verify_installed:
        verify_installed(args.kit.resolve(), args.verify_installed.resolve())
    else:
        kit = args.kit.resolve()
        work = args.work or (Path(tempfile.mkdtemp(prefix="mia-rehearsal-")) / "session"
                             if args.automate else kit / "Ally-test")
        launch(kit, work.absolute(), automatic=args.automate, model_cache=args.model_cache)
