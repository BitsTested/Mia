"""Windows CI: actual external bridge entry point on exact public archives.
Synthetic private home only. No release publication or owner data.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from evaluate_084_migration import verified_archive
from mia_084_bridge import BASELINE_COMMIT, BASELINE_TREE
from mia_update import COMMIT_MARKER, MANIFEST, source_manifest

BRIDGE=Path(__file__).resolve().with_name("mia_084_bridge.py")
COLLISION=".github/workflows/handheld.yml"


def run(args, *, env, cwd, expected=0):
    result=subprocess.run([sys.executable,*map(str,args)],env=env,cwd=cwd,
                          capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=180)
    print(result.stdout,flush=True)
    if result.returncode!=expected:
        print(result.stderr,flush=True)
        raise AssertionError(f"Expected exit {expected}, got {result.returncode}")
    return result


def main():
    sha=os.environ["GITHUB_SHA"]
    with tempfile.TemporaryDirectory(prefix="mia-084-bridge-") as folder:
        work=Path(folder)
        baseline,old_zip,tree=verified_archive(BASELINE_COMMIT,work,"baseline")
        assert tree==BASELINE_TREE
        candidate,new_zip,new_tree=verified_archive(sha,work,"candidate")
        candidate_version=(candidate/"MIA-VERSION.txt").read_text().strip()
        assert candidate_version in ("0.8.4","0.9.0")
        assert (baseline/"MIA-VERSION.txt").read_text().strip()=="0.8.4"
        bridge_entry=candidate/"mia_084_bridge.py"
        old=source_manifest(baseline,BASELINE_COMMIT)
        new=source_manifest(candidate,sha)
        assert old["files"][COLLISION]!=new["files"][COLLISION]
        home=work/"private-home"
        home.mkdir()
        env=dict(os.environ,HOME=str(home),USERPROFILE=str(home),PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1")
        # Windows Path.home uses USERPROFILE; eliminate unrelated Python imports.
        for key in ("GH_TOKEN","GITHUB_TOKEN","GH_ENTERPRISE_TOKEN","GITHUB_PAT","PYTHONPATH"):
            env.pop(key,None)
        app=work/"app"
        shutil.copytree(baseline,app)
        (app/"local-notes.txt").write_text("unrelated file",encoding="utf-8")
        setup="""
from pathlib import Path
from mia_desktop_session import DesktopSession
from mia_maintenance import DATABASE
from mia_memory import general_path
session=DesktopSession(DATABASE,model=object(),speech=object())
try:
    session.respond('Remember that my favorite color is emerald.',lambda _:None)
    session.configure('es',True,None)
    session.choose_voice('Claude',False,lambda _:None)
    assert session.shared.edit('The synthetic shared relay is cobalt.', 'owner')
    session.create_profile('Synthetic family')
    session.respond('Remember that my favorite color is orange.',lambda _:None)
finally:
    session.close()
assert general_path(DATABASE).is_file()
for cache in (DATABASE.parent/'speech-models',DATABASE.parent/'neural-voice',Path.home()/'.ollama'/'models'):
    cache.mkdir(parents=True,exist_ok=True)
    (cache/'synthetic-cache-marker').write_bytes(b'preserved synthetic cache')
"""
        run(["-c",setup],env=env,cwd=app)
        data=home/".mia"
        private=[data/"mind.sqlite3",*sorted((data/"profiles").glob("*.sqlite3")),
                 data/"memory"/"general"/"memory.sqlite3",
                 data/"speech-models"/"synthetic-cache-marker",
                 data/"neural-voice"/"synthetic-cache-marker",
                 home/".ollama"/"models"/"synthetic-cache-marker"]
        assert len(private)==6
        def hashes(paths):
            return {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        saved=hashes(private)
        def unchanged():
            assert hashes(private)==saved
            assert (app/"local-notes.txt").read_text(encoding="utf-8")=="unrelated file"
        def check_old(*, marker=None):
            assert (app/"MIA-VERSION.txt").read_text().strip()=="0.8.4"
            assert not (app/MANIFEST).exists()
            assert not (app/COMMIT_MARKER).exists() if marker is None else (app/COMMIT_MARKER).read_text().strip()==marker
            assert all(hashlib.sha256((app/n).read_bytes()).hexdigest()==h for n,h in old["files"].items())
            assert all(not (app/n).exists() for n in set(new["files"])-set(old["files"]))
            unchanged()
        def arguments(*, archive=new_zip, commit=sha, tree=new_tree, baseline_archive=old_zip, authorize=True):
            return ["--install-dir",app,"--baseline-archive",baseline_archive,
                    "--candidate-archive",archive,"--candidate-commit",commit,"--candidate-tree",tree,
                    *(["--authorize-exact-084"] if authorize else [])]
        def invoke(**kwargs):
            return run([bridge_entry,*arguments(**kwargs)],env=env,cwd=work)
        def refused(fragment, **kwargs):
            result=run([bridge_entry,*arguments(**kwargs)],env=env,cwd=work,expected=1)
            assert fragment in result.stderr,(fragment,result.stderr)
            unchanged()
            assert not (app/MANIFEST).exists()
        # Existing unmodified updater still refuses the historical collision.
        manifest_file=work/"candidate-manifest.json"
        manifest_file.write_text(json.dumps(new),encoding="utf-8")
        legacy=run(["-c","import json,sys; from pathlib import Path; from mia_update import plan,UnmanagedCollision; new=json.loads(Path(sys.argv[1]).read_text());\ntry: plan(Path.cwd(),new)\nexcept UnmanagedCollision as e: print('legacy refusal:',e)\nelse: raise AssertionError('old updater unexpectedly admitted collision')",manifest_file],env=env,cwd=app)
        assert COLLISION in legacy.stdout
        check_old()
        run([bridge_entry,*arguments(authorize=False)],env=env,cwd=work,expected=2)
        check_old()
        refused("approved Git tree",tree="0"*40)
        check_old()
        corrupt=work/"corrupt.zip";corrupt.write_bytes(b"not a zip")
        refused("BadZipFile",archive=corrupt)
        check_old()
        # Valid ZIP but unsafe traversal, rejected by real archive extractor.
        unsafe=work/"unsafe.zip"
        with zipfile.ZipFile(unsafe,"w") as z:
            z.writestr("Mia-"+sha+"/../escape.txt","bad")
        refused("Unsafe archive path",archive=unsafe)
        check_old()
        # Correct version string is not sufficient proof; even a LEGACY file
        # that ordinary updater considers owned must not be modified.
        for name in (COLLISION,"mia_cognition.py"):
            local=app/name
            original=local.read_bytes()
            local.write_bytes(original+b"\n# locally modified\n")
            refused("Installed source differs from verified baseline")
            assert local.read_bytes()==original+b"\n# locally modified\n"
            local.write_bytes(original)
            check_old()
        (app/COMMIT_MARKER).write_text("0"*40)
        refused("commit marker differs")
        (app/COMMIT_MARKER).unlink()
        check_old()
        extra=sorted(set(new["files"])-set(old["files"]))[0]
        extra_path=app/extra
        extra_path.parent.mkdir(parents=True,exist_ok=True)
        extra_path.write_bytes((candidate/extra).read_bytes())
        refused("Incoming source conflicts with unrelated local file")
        extra_path.unlink()
        check_old()
        # Windows directory junction tests the real reparse-point check, with
        # no special symlink privileges. POSIX fallback is for local developer runs.
        local=app/".github"
        moved=work/"original-github";local.rename(moved)
        if os.name=="nt":
            subprocess.run(["cmd","/c","mklink","/J",str(local),str(moved)],check=True,capture_output=True)
        else:
            local.symlink_to(moved,target_is_directory=True)
        try:
            refused("reparse point" if os.name=="nt" else "Symbolic link")
        finally:
            if os.name=="nt": local.rmdir()
            else: local.unlink()
            moved.rename(local)
        check_old()
        # Hold the actual per-home desktop lock in this process; child must fail
        # without backing up or touching source. Use isolated synthetic data.
        from mia_update import update_lock
        with update_lock(data,"application.lock"):
            result=run([bridge_entry,*arguments()],env=env,cwd=work,expected=1)
            assert any(name in result.stderr for name in ("PermissionError","OSError","BlockingIOError")),result.stderr
            unchanged()
        check_old()
        # Force a real abrupt process exit AFTER the first live source write.
        # No production fault-injection option; wrap normal entry point in CI.
        crash="""
import os,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import mia_084_bridge as bridge
import mia_update
root=Path(sys.argv[2])
original=mia_update.write_atomic
def crash_after_write(path,data,scratch):
    original(path,data,scratch)
    if root in path.parents and '.mia-update' not in path.parts:
        os._exit(91)
mia_update.write_atomic=crash_after_write
sys.argv=[str(bridge.__file__),*sys.argv[3:]]
bridge.main()
"""
        # Start with a real original marker to test restoration of exact metadata.
        original_marker=BASELINE_COMMIT+"\n"
        (app/COMMIT_MARKER).write_bytes(original_marker.encode("ascii"))
        run(["-c",crash,bridge_entry.parent,app,*arguments()],env=env,cwd=work,expected=91)
        assert (app/".mia-update"/"pending"/"journal.json").is_file()
        assert not (app/MANIFEST).exists()
        unchanged()
        # Actual command recovers the interrupted install and retries transaction.
        invoke()
        assert (app/"MIA-VERSION.txt").read_text().strip()==candidate_version
        assert json.loads((app/MANIFEST).read_text())==new
        assert (app/COMMIT_MARKER).read_text().strip()==sha
        assert all(hashlib.sha256((app/n).read_bytes()).hexdigest()==h for n,h in new["files"].items())
        assert all(not (app/n).exists() for n in set(old["files"])-set(new["files"]))
        unchanged()
        rollback=app/".mia-update"/"rollback"/"journal.json"
        before=rollback.read_bytes()
        snapshots=sorted((data/"backups"/"verified-084-bridge").glob("*/**/mind-*.sqlite3"))
        assert len(snapshots)==6, len(snapshots) # 3 DBs, interrupted and completed attempts
        from contextlib import closing
        for copy in snapshots:
            with closing(sqlite3.connect(copy)) as db:
                assert db.execute("PRAGMA quick_check").fetchall()==[("ok",)]
        repeated=invoke()
        assert "already installed" in repeated.stdout and rollback.read_bytes()==before
        assert sorted((data/"backups"/"verified-084-bridge").glob("*/**/mind-*.sqlite3"))==snapshots
        unchanged()
        reopen="""
from mia_desktop_session import DesktopSession
from mia_maintenance import DATABASE
from mia_profiles import ProfileRegistry
from mia_cognition import CognitiveMind
registry=ProfileRegistry(DATABASE)
for profile in registry.list():
    mind=CognitiveMind(registry.path(profile['id']))
    try:
        text=mind.respond('/memory')
        expected,other=('emerald','orange') if profile['id']=='owner' else ('orange','emerald')
        assert expected in text and other not in text
    finally: mind.close()
session=DesktopSession(DATABASE,model=object(),speech=object())
try:
    assert session.preferences()['language']=='es'
    assert session.preferences()['voice']=='Claude'
    assert any('cobalt' in record['original_statement'] for record in session.shared.records(None))
finally: session.close()
"""
        run(["-c",reopen],env=env,cwd=app)
        # Reopen may legitimately change DB bytes. Snapshot again BEFORE rollback.
        saved=hashes(private)
        run(["-c","from pathlib import Path; from mia_maintenance import rollback_update; assert rollback_update(Path.cwd())"],env=env,cwd=app)
        check_old(marker=BASELINE_COMMIT)
        assert (app/COMMIT_MARKER).read_bytes()==original_marker.encode("ascii")
        run(["-c",reopen],env=env,cwd=app)
        # Fresh original unmanifested/no-marker install must return to that
        # exact state too, not to a synthetic manifest.
        (app/COMMIT_MARKER).unlink()
        saved=hashes(private)
        invoke()
        unchanged()
        run(["-c","from pathlib import Path; from mia_maintenance import rollback_update; assert rollback_update(Path.cwd())"],env=env,cwd=app)
        check_old()
        run(["-c",reopen],env=env,cwd=app)
        print("3F.1 PASS: exact unmanifested migration, refusal, crash recovery, repeat, restart, private snapshots and true original metadata rollback.",flush=True)
        print(f"Verified exact 0.8.4 -> {candidate_version} bridge; no publication or real owner installation.",flush=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
