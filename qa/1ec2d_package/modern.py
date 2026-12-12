"""Isolated clean application extraction, modern verified update and rollback.
Build a synthetic next version in local Git objects only. No network delivery or
ref update. Use the actual installed updater and exact full projected Git trees.
"""
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.build_application_archive import git,archive,inventory,LIMIT,EXPANDED_LIMIT,archive_groups
from mia_maintenance import safe_extract,verify_git_tree
KEYBOARD_PATHS=("mia_touch_keyboard.py","mia_native_touch.py","mia_gesture_decoder.py",
                "assets/keyboard/en_10000.txt","assets/keyboard/es_10000.txt","assets/keyboard/ATTRIBUTION.md")

def successor(report):
    base=report["projection_commit"]
    version=git("show",base+":MIA-VERSION.txt").decode("ascii").strip()
    major,minor,patchlevel=map(int,version.removesuffix("-dev").split("."))
    newer=f"{major}.{minor}.{patchlevel+1}"+("-dev" if version.endswith("-dev") else "")
    readme=git("show",base+":README.md")
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(os.environ,GIT_INDEX_FILE=str(Path(tmp)/"index"),
                 GIT_AUTHOR_NAME="MIA package QA",GIT_AUTHOR_EMAIL="mia-qa@invalid",
                 GIT_COMMITTER_NAME="MIA package QA",GIT_COMMITTER_EMAIL="mia-qa@invalid")
        git("read-tree",base,env=env)
        for path,data in (("MIA-VERSION.txt",(newer+"\n").encode("ascii")),
                          ("README.md",readme+b"\n<!-- isolated update fixture -->\n")):
            oid=git("hash-object","-w","--stdin",input=data).decode().strip()
            mode=inventory(base)[path]["mode"]
            git("update-index","--cacheinfo",f"{mode},{oid},{path}",env=env)
        tree=git("write-tree",env=env).decode().strip()
        rev=git("commit-tree",tree,"-p",base,env=env,input=b"Isolated successor fixture\n").decode().strip()
    before=inventory(base);after=inventory(rev)
    assert before.keys()==after.keys()
    assert {k for k in before if before[k]!=after[k]}=={"MIA-VERSION.txt","README.md"}
    data=archive(rev)
    assert len(data)<=LIMIT and sum(v["expanded"] for v in archive_groups(data).values())<=EXPANDED_LIMIT
    return newer,rev,tree,data

def main():
    package=Path(sys.argv[1]).resolve()
    report=json.loads((package/"package-report.json").read_text(encoding="utf8"))
    assert report["source"]==os.environ["GITHUB_SHA"]
    data=(package/"application.zip").read_bytes()
    assert hashlib.sha256(data).hexdigest()==report["archive_sha256"]
    newer,rev,tree,next_data=successor(report)
    with tempfile.TemporaryDirectory(prefix="mia-clean-update-") as tmp:
        root=Path(tmp);app=root/"app";app.mkdir();home=root/"home";home.mkdir()
        modes=safe_extract(package/"application.zip",app,report["projection_commit"])
        verify_git_tree(app,modes,report["projection_tree"])
        if (app/"mia_native_touch.py").exists():
            expected={"mia_touch_keyboard.py":"0400608b9a5377a49aad6e02e2baae48653e1c22",
                      "mia_native_touch.py":"81bbf24267f5407b58ecf03e847f1c95ecfe7d3d",
                      "mia_gesture_decoder.py":"75f036c16f80815d645cc2acf609123055dd9bf3",
                      "assets/keyboard/en_10000.txt":"36cec7d29823052583e00dccc32739d44738f842",
                      "assets/keyboard/es_10000.txt":"daece208c5fb8b787d890fe354136f374742a4d6",
                      "assets/keyboard/ATTRIBUTION.md":"8fc92f1e06097cc6120ce8f4430b51ee875bff40"}
            assert all(inventory(report["projection_commit"])[p]["blob"]==v for p,v in expected.items())
            assert all((app/p).is_file() for p in KEYBOARD_PATHS)
            assert "CC BY-SA 4.0" in (app/KEYBOARD_PATHS[-1]).read_text(encoding="utf8")
            print("All six integrated keyboard assets exactly match accepted Git blobs.",flush=True)
        (root/"successor.zip").write_bytes(next_data)
        env=dict(os.environ,HOME=str(home),USERPROFILE=str(home),PYTHONUTF8="1")
        for key in ("GH_TOKEN","GITHUB_TOKEN","GH_ENTERPRISE_TOKEN","GITHUB_PAT"):env.pop(key,None)
        script="""
import hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
from mia_cognition import CognitiveMind
from mia_desktop_session import DesktopSession
from mia_maintenance import DATABASE,stage_update,rollback_update,ARCHIVE_URL
from mia_update import load_manifest
from mia_release import installed_version
from mia_output_contract import rejection_reason
import mia_maintenance
root=Path.cwd()
old=installed_version(root)
newer,sha,tree,source_sha=sys.argv[1:]
assert load_manifest(root) is None
keyboard_paths=("mia_touch_keyboard.py","mia_native_touch.py","mia_gesture_decoder.py",
                "assets/keyboard/en_10000.txt","assets/keyboard/es_10000.txt","assets/keyboard/ATTRIBUTION.md")
keyboard_hashes={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in keyboard_paths if (root/p).exists()}
if keyboard_hashes:
    assert len(keyboard_hashes)==6
    from mia_touch_keyboard import TouchKeyboard
    import mia_native_touch,mia_gesture_decoder
    assert rejection_reason('{"context":{"glosses":{}}}',"Explain something.","stop")
# Start a new local profile in the clean verified application.
session=DesktopSession(DATABASE,model=object(),speech=object())
try:
    session.respond('Remember that my favorite color is emerald.',lambda _:None)
    session.configure('es',True,None)
    family=session.create_profile('Synthetic family')['active']
    session.respond('Remember that my favorite color is orange.',lambda _:None)
finally:session.close()
(root/'unmanaged-note.txt').write_text('keep')
# Live runtime caches are deliberately not managed source. The clean
# projected archive was already fully verified before this subprocess.
cache=root/'__pycache__'
cache.mkdir(exist_ok=True)
marker=cache/'synthetic-runtime-marker'
marker.write_bytes(b'preserve runtime cache')
# A valid version and digest are not a substitute for the correct Git tree.
payload=(root.parent/'successor.zip').read_bytes()
calls=[]
def fixture(url,limit):
    calls.append(url)
    assert url==ARCHIVE_URL+sha
    assert len(payload)<=limit
    return payload
with patch.object(mia_maintenance,'request_bytes',fixture):
    try:stage_update(root,target_sha=sha,expected_version=newer,expected_tree='0'*40)
    except ValueError:pass
    else:raise AssertionError('Wrong expected Git tree accepted')
    assert installed_version(root)==old
    assert load_manifest(root) is None
    _,backup,changed=stage_update(root,target_sha=sha,expected_version=newer,expected_tree=tree)
    assert changed and backup and backup.is_file()
    assert installed_version(root)==newer and load_manifest(root)['commit']==sha
    assert not stage_update(root,target_sha=sha,expected_version=newer,expected_tree=tree)[2]
assert len(calls)==2,calls
assert 'isolated update fixture' in (root/'README.md').read_text(encoding='utf8')
assert marker.read_bytes()==b'preserve runtime cache'
assert (root/'unmanaged-note.txt').read_text()=='keep'
from mia_profiles import ProfileRegistry
registry=ProfileRegistry(DATABASE)
for p in registry.list():
    mind=CognitiveMind(registry.path(p['id']))
    try:assert ('emerald' if p['id']=='owner' else 'orange') in mind.respond('/memory')
    finally:mind.close()
assert rollback_update(root)
assert installed_version(root)==old and load_manifest(root) is None
assert 'isolated update fixture' not in (root/'README.md').read_text(encoding='utf8')
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==v for p,v in keyboard_hashes.items())
assert marker.read_bytes()==b'preserve runtime cache'
assert (root/'unmanaged-note.txt').read_text()=='keep'
for p in registry.list():
    mind=CognitiveMind(registry.path(p['id']))
    try:assert ('emerald' if p['id']=='owner' else 'orange') in mind.respond('/memory')
    finally:mind.close()
print('Clean verified extraction, profile initialization, wrong-tree refusal, real modern update, no reinstall and rollback passed.',flush=True)
"""
        subprocess.run([sys.executable,"-c",script,newer,rev,tree,report["projection_commit"]],
                       cwd=app,env=env,check=True,timeout=180)
    (package/"modern-update.json").write_text(json.dumps({"clean_source":report["projection_commit"],
        "successor":rev,"successor_tree":tree,"successor_sha256":hashlib.sha256(next_data).hexdigest(),
        "wrong_tree_rejected":True,"clean_profile_initialization":True,"modern_update":True,
        "no_reinstall":True,"rollback":True,"scope":"isolated local transport, no real release or physical device"},indent=2),encoding="utf8")
if __name__=="__main__":main()
