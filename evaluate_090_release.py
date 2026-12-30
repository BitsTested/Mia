"""Real verified 0.8.4 and 0.9.0 archives; simulated publication only.
Test the unmodified old release API and managed updater path separately from
the external exact-unmanifested bridge. No release tags or owner data.
"""
import json,os,subprocess,sys,tempfile
from pathlib import Path
from evaluate_084_migration import verified_archive, BASELINE
from mia_update import source_manifest
from mia_084_bridge import BASELINE_TREE

def main():
    sha=os.environ["GITHUB_SHA"]
    with tempfile.TemporaryDirectory(prefix="mia-090-release-") as tmp:
        work=Path(tmp)
        app,_,old_tree=verified_archive(BASELINE,work,"baseline")
        assert old_tree==BASELINE_TREE
        candidate,archive,tree=verified_archive(sha,work,"candidate")
        assert (app/"MIA-VERSION.txt").read_text().strip()=="0.8.4"
        assert (candidate/"MIA-VERSION.txt").read_text().strip()=="0.9.0"
        old=work/"verified-old.json";old.write_text(json.dumps(source_manifest(app,BASELINE)))
        new=work/"verified-new.json";new.write_text(json.dumps(source_manifest(candidate,sha)))
        home=work/"private";home.mkdir()
        env=dict(os.environ,HOME=str(home),USERPROFILE=str(home),PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1")
        for k in ("GH_TOKEN","GITHUB_TOKEN","GH_ENTERPRISE_TOKEN","GITHUB_PAT","PYTHONPATH"):env.pop(k,None)
        def run(code,*args):
            subprocess.run([sys.executable,"-c",code,*map(str,args)],cwd=app,env=env,check=True,timeout=180)
        run("""
import hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError,HTTPError
import mia_maintenance as m
from mia_release import check_release,install_release,installed_version,version_key
from mia_update import MANIFEST,load_manifest,UnmanagedCollision
from mia_desktop_session import DesktopSession
from mia_memory import general_path
root=Path.cwd()
old,new,archive,sha,tree=sys.argv[1:]
assert version_key("0.9.0")>version_key("0.8.4")
assert installed_version(root)=="0.8.4" and load_manifest(root) is None
session=DesktopSession(m.DATABASE,model=object(),speech=object())
try:
    session.respond("Remember that my favorite color is emerald.",lambda _:None)
    session.configure("es",True,None)
    session.choose_voice("Claude",False,lambda _:None)
    session.respond("/location Test City, Test Region",lambda _:None)
    assert session.shared.edit("The synthetic shared relay is cobalt.","owner")
    family=session.create_profile("Synthetic family")["active"]
    session.respond("Remember that my favorite color is orange.",lambda _:None)
finally:session.close()
private=[m.DATABASE, m.DATABASE.parent/"profiles"/(family+".sqlite3"),general_path(m.DATABASE)]
for cache in (m.DATABASE.parent/"speech-models",m.DATABASE.parent/"neural-voice",Path.home()/".ollama"/"models"):
    cache.mkdir(parents=True,exist_ok=True)
    p=cache/"synthetic-cache-marker";p.write_bytes(b"preserve");private.append(p)
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
saved={str(p):digest(p) for p in private}
(root/"local-notes.txt").write_text("preserve unrelated note")
old_files=json.loads(Path(old).read_text())["files"]
new_files=json.loads(Path(new).read_text())["files"]
def fixture(url,limit):
    if url.endswith("/releases/latest"):
        return json.dumps({"tag_name":"v0.9.0","draft":False,"prerelease":False}).encode()
    if url.endswith("/commits/v0.9.0"):
        return json.dumps({"sha":sha,"commit":{"tree":{"sha":tree}}}).encode()
    if url==m.ARCHIVE_URL+sha:
        data=Path(archive).read_bytes();assert len(data)<=limit;return data
    if url.endswith("/releases/tags/v0.8.4"):
        raise HTTPError(url,404,"Unpublished exact baseline",{},None)
    raise AssertionError(url)
def offline(url,limit):raise URLError("offline QA")
with patch.object(m,"request_bytes",offline):
    try:check_release(root)
    except URLError:pass
    else:raise AssertionError("False offline success")
with patch.object(m,"request_bytes",fixture):
    release=check_release(root)
    assert (release.version,release.sha,release.tree)==("0.9.0",sha,tree)
    try:install_release(root,release)
    except (HTTPError,UnmanagedCollision) as exc:
        print("Unmodified 0.8.4 automatic install refused unmanifested source:",type(exc).__name__,flush=True)
    else:raise AssertionError("Legacy refusal unexpectedly absent")
    assert load_manifest(root) is None and installed_version(root)=="0.8.4"
    assert all(digest(root/n)==h for n,h in old_files.items())
    assert all(digest(Path(p))==h for p,h in saved.items())
    # This manifest is exclusively from independently verified untouched archive.
    # It represents an already-managed installation, not a user-side workaround.
    (root/MANIFEST).write_bytes(Path(old).read_bytes())
    assert install_release(root,release)
    assert installed_version(root)=="0.9.0"
    assert load_manifest(root)==json.loads(Path(new).read_text())
    assert all(digest(root/n)==h for n,h in new_files.items())
    assert all(digest(Path(p))==h for p,h in saved.items())
    assert not install_release(root,release)
print("Original 0.8.4 discovered canonical v0.9.0; managed update verified, old unmanifested refusal preserved.",flush=True)
""",old,new,archive,sha,tree)
        run("""
import hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
import mia_maintenance as m
from mia_release import check_release,installed_version,install_release,Release
from mia_update import load_manifest
from mia_desktop_session import DesktopSession
from mia_cognition import CognitiveMind
from mia_profiles import ProfileRegistry
root=Path.cwd()
old,sha,tree=sys.argv[1:]
assert installed_version(root)=="0.9.0"
def feed(url,limit):
    assert "/releases?" in url
    return json.dumps([{"tag_name":v,"draft":draft,"prerelease":preview} for v,draft,preview in [
        ("v0.9.0",False,False),("v0.8.4",False,False),("v1.0.0",True,False),("v1.0.0-dev",False,True)]]).encode()
assert check_release(root,feed) is None
assert not install_release(root,Release("0.8.4",sha,tree))
registry=ProfileRegistry(m.DATABASE)
for profile in registry.list():
    mind=CognitiveMind(registry.path(profile["id"]))
    try:
        expected,other=("emerald","orange") if profile["id"]=="owner" else ("orange","emerald")
        answer=mind.respond("/memory");assert expected in answer and other not in answer
        if profile["id"]=="owner":assert mind.awareness.location()["city"]=="Test City, Test Region"
        else:assert mind.awareness.location() is None
    finally:mind.close()
session=DesktopSession(m.DATABASE,model=object(),speech=object())
try:
    session.switch_profile("owner")
    assert session.preferences()["language"]=="es" and session.preferences()["voice"]=="Claude"
    assert any("cobalt" in x["original_statement"] for x in session.shared.records(None))
finally:session.close()
assert m.rollback_update(root)
assert installed_version(root)=="0.8.4"
original=json.loads(Path(old).read_text());assert load_manifest(root)==original
assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==h for n,h in original["files"].items())
assert (root/"local-notes.txt").read_text()=="preserve unrelated note"
print("Candidate 0.9.0 reopen, profile/location isolation, no downgrade/reinstall and exact managed rollback PASS.",flush=True)
""",old,sha,tree)
        run("""
from mia_maintenance import DATABASE
from mia_profiles import ProfileRegistry
from mia_cognition import CognitiveMind
for p in ProfileRegistry(DATABASE).list():
    m=CognitiveMind(ProfileRegistry(DATABASE).path(p["id"]))
    try:assert ("emerald" if p["id"]=="owner" else "orange") in m.respond("/memory")
    finally:m.close()
print("Restored 0.8.4 reopened both original profiles.",flush=True)
""")
    return 0
if __name__=="__main__":raise SystemExit(main())
