"""Exact owner-installed 0.7.2 regression, real archive migration, and
simulated stable-release discovery/install using the real candidate payload.
No credentials, no user data, no published test release.
"""
import hashlib
import io
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from mia_maintenance import request_bytes, safe_extract, verify_git_tree

INSTALLED="2abf2ea472049e196681a5c51a4bb926a0d9aa08"
LIMIT=40*1024*1024
URL="https://codeload.github.com/BitsTested/Mia/zip/"

def fetch(sha):
    with urllib.request.urlopen(URL+sha,timeout=60) as response:
        data=response.read(LIMIT+1)
    assert len(data)<=LIMIT
    return data

def stable_fixture(data,sha,version):
    # Exercise the existing stable-only button without prematurely publishing.
    output=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src,zipfile.ZipFile(output,"w") as dst:
        for entry in src.infolist():
            value=src.read(entry)
            if entry.filename==f"Mia-{sha}/MIA-VERSION.txt":
                value=(version+"\n").encode("ascii")
            dst.writestr(entry,value)
    return output.getvalue()

def main():
    # Projection mode exercises the exact old installed updater with only its
    # network transport substituted. The production-sized source tree remains
    # unchanged; no candidate commit or release is published.
    package_dir=os.environ.get("MIA_PROJECTED_PACKAGE")
    package=Path(package_dir).resolve() if package_dir else None
    report=json.loads((package/"package-report.json").read_text()) if package else None
    sha=report["projection_commit"] if report else os.environ["GITHUB_SHA"]
    version=(Path(__file__).resolve().parent/"MIA-VERSION.txt").read_text().strip()
    stable=version.removesuffix("-dev")
    current_data=fetch(INSTALLED)
    candidate=(package/"application.zip").read_bytes() if package else fetch(sha)
    assert len(candidate)<=LIMIT
    if report:
        assert hashlib.sha256(candidate).hexdigest()==report["archive_sha256"]
        assert report["source"]==os.environ["GITHUB_SHA"]
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        home=root/"home"; home.mkdir()
        with zipfile.ZipFile(io.BytesIO(current_data)) as archive:
            archive.extractall(root)
        app=root/("Mia-"+INSTALLED)
        (root/"candidate.zip").write_bytes(candidate)
        proof=({"sha":sha,"commit":{"tree":{"sha":report["projection_tree"]}}} if report else
               json.loads(request_bytes(f"https://api.github.com/repos/BitsTested/Mia/commits/{sha}",2*1024*1024)))
        assert proof["sha"] == sha
        verification = root/"verified-candidate"
        verification.mkdir()
        modes = safe_extract(root/"candidate.zip", verification, sha)
        verify_git_tree(verification, modes, proof["commit"]["tree"]["sha"])
        print(("Isolated application projection" if package else "Public candidate ZIP")+
              " matched its exact Git tree, including file bytes and executable modes.",flush=True)
        if package:
            # Mutation must fail the same complete-tree verification.
            p=verification/"mia_mind.py"
            original=p.read_bytes()
            try:
                p.write_bytes(original+b"\n# tampered fixture\n")
                try:verify_git_tree(verification,modes,proof["commit"]["tree"]["sha"])
                except ValueError:pass
                else:raise AssertionError("Modified package passed Git tree verification")
            finally:p.write_bytes(original)
            print("Modified package blob rejected.",flush=True)
        (root/"stable-fixture.zip").write_bytes(stable_fixture(candidate,sha,stable))
        env=dict(os.environ,HOME=str(home),USERPROFILE=str(home),PYTHONUTF8="1")
        # Explicitly remove common GitHub credential variables.
        for key in ("GH_TOKEN","GITHUB_TOKEN","GH_ENTERPRISE_TOKEN","GITHUB_PAT"):
            env.pop(key,None)
        def run(script,*args):
            if package:
                prefix="""
import mia_maintenance as _maintenance
from pathlib import Path as _FixturePath
_original_request_bytes=_maintenance.request_bytes
def _fixture_request_bytes(url,limit):
    if url==_maintenance.ARCHIVE_URL+FIXTURE_SHA:
        data=(_FixturePath.cwd().parent/'candidate.zip').read_bytes()
        if len(data)>limit:raise ValueError('Download exceeded size limit.')
        return data
    return _original_request_bytes(url,limit)
_maintenance.request_bytes=_fixture_request_bytes
"""
                script="FIXTURE_SHA="+repr(sha)+"\n"+prefix+script
            subprocess.run([sys.executable,"-c",script,*args],cwd=app,env=env,check=True,timeout=150)
        run("""
from pathlib import Path
import hashlib,json,sys
from mia_profiles import ProfileRegistry
from mia_desktop_session import DesktopSession
from mia_maintenance import DATABASE,stage_update
from mia_update import LEGACY,load_manifest
root=Path.cwd()
assert load_manifest(root) is None
assert (root/'MIA-VERSION.txt').read_text().strip()=='0.7.2-dev'
# Unmodified installed updater recognizes all archive paths.
archive_paths={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
assert archive_paths<=LEGACY, archive_paths-LEGACY
registry=ProfileRegistry(DATABASE)
session=DesktopSession(DATABASE,model=object(),speech=object())
try:
    session.respond('Remember that my favorite color is emerald.',lambda _:None)
    session.configure('es', True, None)
    session.choose_voice('Claude', False, lambda _:None)
    session.set_outfit('business')
    family=session.create_profile('Synthetic family')['active']
    session.respond('Remember that my favorite color is orange.',lambda _:None)
finally:
    session.close()
(root/'local-notes.txt').write_text('keep this')
local_files=[registry.path('owner'), registry.path(family)]
for cache in (DATABASE.parent/'speech-models', DATABASE.parent/'neural-voice', Path.home()/'.ollama'/'models'):
    cache.mkdir(parents=True,exist_ok=True)
    sentinel=cache/'synthetic-cache-marker'
    sentinel.write_bytes(b'preserved synthetic cache')
    local_files.append(sentinel)
private={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in local_files}
(root.parent/'private-hashes.json').write_text(json.dumps(private))
_,backup,changed=stage_update(root,target_sha=sys.argv[1],expected_version=sys.argv[2])
assert changed and backup.is_file()
assert (root/'MIA-VERSION.txt').read_text().strip()==sys.argv[2]
assert (root/'local-notes.txt').read_text()=='keep this'
assert len(list(backup.parent.glob('profiles/*/*.sqlite3')))==1
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in private.items())
print('Exact 0.7.2 archive migrated using original updater logic; transport is isolated in projection mode.')
""",sha,version)
        run("""
from pathlib import Path
import hashlib,json
from mia_maintenance import DATABASE,rollback_update
from mia_profiles import ProfileRegistry
from mia_cognition import CognitiveMind
from mia_desktop_session import DesktopSession
root=Path.cwd()
registry=ProfileRegistry(DATABASE)
for p in registry.list():
    mind=CognitiveMind(registry.path(p['id']))
    assert ('emerald' if p['id']=='owner' else 'orange') in mind.respond('/memory')
    mind.close()
session=DesktopSession(DATABASE, model=object(), speech=object())
try:
    assert session.preferences()['language']=='es'
    assert session.preferences()['voice']=='Claude'
    # The owner quarantined the business outfit in 0.8.1-dev. Preserve
    # its saved preference but resolve live playback to the approved gym art.
    assert session.outfit()=='gym'
    saved=session.mind.db.execute("SELECT value FROM desktop_preferences WHERE key='outfit'").fetchone()
    assert saved is not None and json.loads(saved[0])=='business'
finally:
    session.close()
assert rollback_update(root)
assert (root/'MIA-VERSION.txt').read_text().strip()=='0.7.2-dev'
assert (root/'local-notes.txt').read_text()=='keep this'
print('New candidate reopened both original databases and rolled back.')
""")
        run("""
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
import json,sys,hashlib
import mia_maintenance
from mia_release import check_release,install_release,installed_version
root=Path.cwd()
sha,version=sys.argv[1:]
calls=[]
def public_fixture(url,limit):
    calls.append(url)
    if url.endswith('/releases/latest'):
        return json.dumps({'tag_name':'v'+version,'draft':False,'prerelease':False}).encode()
    if url.endswith('/commits/v'+version):
        return json.dumps({'sha':sha}).encode()
    if url==mia_maintenance.ARCHIVE_URL+sha:
        return (root.parent/'stable-fixture.zip').read_bytes()
    raise AssertionError(url)
def offline(url,limit):
    raise URLError('offline test')
with patch.object(mia_maintenance,'request_bytes',offline):
    try: check_release(root)
    except URLError: pass
    else: raise AssertionError('Offline check falsely succeeded')
assert installed_version(root)=='0.7.2-dev'
with patch.object(mia_maintenance,'request_bytes',public_fixture):
    release=check_release(root)
    assert release.version==version and release.sha==sha
    assert install_release(root,release)
    assert installed_version(root)==version
    assert check_release(root) is None
    assert not install_release(root,release)
assert (root/'local-notes.txt').read_text()=='keep this'
print('Stable release discovery, consent/install backend, no downgrade/reinstall and offline refusal passed with simulated publication.')
""",sha,stable)
        run("""
from pathlib import Path
from mia_maintenance import DATABASE,rollback_update
from mia_profiles import ProfileRegistry
from mia_cognition import CognitiveMind
root=Path.cwd()
registry=ProfileRegistry(DATABASE)
for p in registry.list():
    mind=CognitiveMind(registry.path(p['id']))
    assert ('emerald' if p['id']=='owner' else 'orange') in mind.respond('/memory')
    mind.close()
assert rollback_update(root)
assert (root/'MIA-VERSION.txt').read_text().strip()=='0.7.2-dev'
print('Stable-fixture rollback preserved all profile memories.')
""")
    print('Installed-release migration regression passed; simulated publication is not a real stable release.')
    if package:print("Projection mode: real original installed source, actual candidate tree/bytes, bounded simulated delivery, no published candidate.")

if __name__=="__main__":
    main()
