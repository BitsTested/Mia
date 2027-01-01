"""Exact 0.8.4 archive -> same-version development source -> rollback.
No release publication, no real profiles, no invented Git tree. An unmanifested
manual archive collision is reported as an open gate, not bypassed. Separately
exercise the managed-install path using a verified source-manifest fixture.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from evaluate_installed_update import fetch
from mia_maintenance import request_bytes, safe_extract, verify_git_tree
from mia_update import source_manifest

BASELINE="08441afccd627faaa3e6209f36dbea621dd88674"
API="https://api.github.com/repos/BitsTested/Mia/commits/"

def verified_archive(sha, work, label):
    archive=work/(label+".zip")
    archive.write_bytes(fetch(sha))
    proof=json.loads(request_bytes(API+sha,2*1024*1024))
    assert proof["sha"]==sha
    tree=proof["commit"]["tree"]["sha"]
    root=work/label
    root.mkdir()
    modes=safe_extract(archive,root,sha)
    verify_git_tree(root,modes,tree)
    return root,archive,tree

def main():
    sha=os.environ["GITHUB_SHA"]
    with tempfile.TemporaryDirectory(prefix="mia-084-") as folder:
        work=Path(folder)
        base,_,_=verified_archive(BASELINE,work,"baseline")
        candidate,archive,tree=verified_archive(sha,work,"candidate")
        assert (base/"MIA-VERSION.txt").read_text().strip()=="0.8.4"
        candidate_version=(candidate/"MIA-VERSION.txt").read_text().strip()
        assert candidate_version=="0.8.4", "This is a same-version development test, not a release test"
        # Manifest comes from untouched, tree-verified archive, never from
        # an arbitrary user's source directory. This is a CI fixture only.
        manifest=work/"manifest.json"
        manifest.write_text(json.dumps(source_manifest(base,BASELINE)),encoding="utf-8")
        target_manifest=work/"candidate-manifest.json"
        target_manifest.write_text(json.dumps(source_manifest(candidate,sha)),encoding="utf-8")
        home=work/"private-home"
        home.mkdir()
        env=dict(os.environ,HOME=str(home),USERPROFILE=str(home),PYTHONUTF8="1")
        for key in ("GH_TOKEN","GITHUB_TOKEN","GH_ENTERPRISE_TOKEN","GITHUB_PAT"):
            env.pop(key,None)
        def run(script,*args):
            subprocess.run([sys.executable,"-c",script,*map(str,args)],cwd=base,env=env,check=True,timeout=120)
        run("""
from pathlib import Path
import hashlib,json,sys
from mia_desktop_session import DesktopSession
from mia_maintenance import DATABASE
from mia_update import load_manifest,plan,UnmanagedCollision
root=Path.cwd()
assert load_manifest(root) is None
session=DesktopSession(DATABASE,model=object(),speech=object())
try:
    session.respond('Remember that my favorite color is emerald.',lambda _:None)
    session.configure('es',True,None)
    session.choose_voice('Claude',False,lambda _:None)
    family=session.create_profile('Synthetic family')['active']
    session.respond('Remember that my favorite color is orange.',lambda _:None)
    private=[session.registry.path('owner'),session.registry.path(family)]
finally:
    session.close()
for cache in (DATABASE.parent/'speech-models', DATABASE.parent/'neural-voice', Path.home()/'.ollama'/'models'):
    cache.mkdir(parents=True,exist_ok=True)
    sentinel=cache/'synthetic-cache-marker'
    sentinel.write_bytes(b'preserve this synthetic cache')
    private.append(sentinel)
(root/'local-notes.txt').write_text('preserve this note')
private_hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in private}
(root.parent/'private-hashes.json').write_text(json.dumps(private_hashes))
old=json.loads(Path(sys.argv[1]).read_text())
new=json.loads(Path(sys.argv[2]).read_text())
try:
    plan(root,new)
    result={'unmanifested_plan':'accepted'}
except UnmanagedCollision as exc:
    result={'unmanifested_plan':'blocked','reason':str(exc)}
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in old['files'].items())
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in private_hashes.items())
(root.parent/'unmanifested.json').write_text(json.dumps(result))
print('3F exact 0.8.4 unmanifested plan: '+json.dumps(result),flush=True)
""",manifest,target_manifest)
        # Only the separately verified fixture is treated as managed source.
        run("""
from pathlib import Path
from unittest.mock import patch
import hashlib,json,sys
import mia_maintenance
from mia_update import MANIFEST,load_manifest
root=Path.cwd()
manifest,archive,sha,tree=sys.argv[1:]
(root/MANIFEST).write_bytes(Path(manifest).read_bytes())
assert load_manifest(root)['commit']==json.loads(Path(manifest).read_text())['commit']
def fixture(url,limit):
    assert url==mia_maintenance.ARCHIVE_URL+sha,url
    data=Path(archive).read_bytes()
    assert len(data)<=limit
    return data
with patch.object(mia_maintenance,'request_bytes',fixture):
    _,backup,changed=mia_maintenance.stage_update(root,target_sha=sha,expected_tree=tree)
assert changed and backup.is_file()
assert load_manifest(root)['commit']==sha
assert (root/'local-notes.txt').read_text()=='preserve this note'
private=json.loads((root.parent/'private-hashes.json').read_text())
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in private.items())
print('3F verified managed 0.8.4 development source replacement passed.',flush=True)
""",manifest,archive,sha,tree)
        run("""
from pathlib import Path
import json,sys
from mia_desktop_session import DesktopSession
from mia_maintenance import DATABASE,rollback_update
from mia_cognition import CognitiveMind
from mia_profiles import ProfileRegistry
from mia_update import load_manifest
root=Path.cwd()
registry=ProfileRegistry(DATABASE)
for profile in registry.list():
    mind=CognitiveMind(registry.path(profile['id']))
    try:
        reply=mind.respond('/memory')
        expected,other=('emerald','orange') if profile['id']=='owner' else ('orange','emerald')
        assert expected in reply and other not in reply
    finally: mind.close()
session=DesktopSession(DATABASE,model=object(),speech=object())
try:
    assert session.preferences()['language']=='es'
    assert session.preferences()['voice']=='Claude'
finally: session.close()
assert rollback_update(root)
assert load_manifest(root)['commit']==sys.argv[1]
assert (root/'local-notes.txt').read_text()=='preserve this note'
print('3F candidate reopened isolated profiles/preferences and source rollback passed.',flush=True)
""",BASELINE)
        run("""
from pathlib import Path
import hashlib,json,sys
from mia_maintenance import DATABASE
from mia_profiles import ProfileRegistry
from mia_cognition import CognitiveMind
root=Path.cwd()
old=json.loads(Path(sys.argv[1]).read_text())
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in old['files'].items())
registry=ProfileRegistry(DATABASE)
for profile in registry.list():
    mind=CognitiveMind(registry.path(profile['id']))
    try:
        reply=mind.respond('/memory')
        expected,other=('emerald','orange') if profile['id']=='owner' else ('orange','emerald')
        assert expected in reply and other not in reply
    finally: mind.close()
private=json.loads((root.parent/'private-hashes.json').read_text())
for path,h in private.items():
    if path.endswith('synthetic-cache-marker'):
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h
print('3F restored exact baseline files, profile isolation and cached asset markers verified.',flush=True)
""",manifest)
        disposition=json.loads((work/"unmanifested.json").read_text())
        print("3F migration gate: "+json.dumps(disposition),flush=True)
        print("Same-version source validation only; 0.8.5 stable discovery/install remains untested.",flush=True)
        return int(disposition["unmanifested_plan"]!="accepted")

if __name__=="__main__":
    raise SystemExit(main())
