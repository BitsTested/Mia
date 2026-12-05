"""Exercise exact published 0.8.2 -> 0.8.3 repair with real public archives."""
import os
import json
import sys
import sqlite3
import tempfile
import subprocess
import zipfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
BASE = "390e6e571cb9a06b68e568929d5a5cafbed3cc92"
TARGET = "9129c163d2aec57cd92edac249072d43327178de"
with tempfile.TemporaryDirectory() as folder:
    tmp = Path(folder)
    home = tmp/"home"; home.mkdir()
    archive = tmp/"base.zip"
    with urlopen("https://codeload.github.com/BitsTested/Mia/zip/"+BASE,timeout=60) as response:
        archive.write_bytes(response.read(40*1024*1024+1))
    with zipfile.ZipFile(archive) as z:
        z.extractall(tmp)
    app = tmp/("Mia-"+BASE)
    source = (ROOT/"Repair-MIA-Update.cmd").read_text(encoding="utf-8").split("\n# MIA_REPAIR_PYTHON\n",1)[1]
    repair = tmp/"repair.py"; repair.write_text(source,encoding="utf-8")
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), PYTHONUTF8="1")
    for key in ("GH_TOKEN","GITHUB_TOKEN","GH_ENTERPRISE_TOKEN","GITHUB_PAT"):
        env.pop(key,None)
    setup = r"""
from pathlib import Path
from mia_cognition import CognitiveMind
from mia_maintenance import DATABASE
from mia_update import load_manifest
assert load_manifest(Path.cwd()) is None
m=CognitiveMind(DATABASE)
m.respond('Remember that my favorite color is emerald.')
m.close()
(Path.cwd()/'unrelated-local-note.txt').write_text('preserve me')
"""
    subprocess.run([sys.executable,"-c",setup],cwd=app,env=env,check=True,timeout=120)
    # Confirm original problem using the exact source archive and old updater.
    original = r"""
import mia_maintenance as m, mia_update as u
from mia_release import check_release
from pathlib import Path
from tempfile import TemporaryDirectory
root=Path.cwd()
r=check_release(root)
assert r and r.version=='0.8.3'
with TemporaryDirectory() as d:
    folder=Path(d); archive=folder/'target.zip'; dest=folder/'target'; dest.mkdir()
    archive.write_bytes(m.request_bytes(m.ARCHIVE_URL+r.sha,m.MAX_DOWNLOAD))
    modes=m.safe_extract(archive,dest,r.sha); m.verify_git_tree(dest,modes,r.tree)
    try: u.plan(root,u.source_manifest(dest,r.sha))
    except ValueError as exc:
        assert 'unmanaged local file' in str(exc), str(exc)
        print('Reproduced original failure:',exc)
    else: raise AssertionError('Original ownership conflict not reproduced')
"""
    subprocess.run([sys.executable,"-c",original],cwd=app,env=env,check=True,timeout=120)
    # Test fail-closed handling before real update: a modified unmanaged
    # file cannot be admitted solely by its name.
    negative = r"""
import importlib.util, sys
from pathlib import Path
import mia_update as u
spec=importlib.util.spec_from_file_location('repair',sys.argv[1]); module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
root=Path.cwd(); name='.github/workflows/handheld.yml'; p=root/name; raw=p.read_bytes()
try:
    p.write_bytes(b'unrelated modified local content')
    with module.verified_ownership(u,{name:'1'*64}):
        try: u.plan(root,{'commit':module.TARGET_SHA,'files':{name:'2'*64}})
        except ValueError as exc: assert 'unmanaged local file' in str(exc)
        else: raise AssertionError('Unknown file was adopted')
finally: p.write_bytes(raw)
"""
    subprocess.run([sys.executable,"-c",negative,str(repair)],cwd=app,env=env,check=True,timeout=120)
    subprocess.run([sys.executable,str(repair)],cwd=app,env=env,check=True,timeout=240)
    verify = r"""
from pathlib import Path
from mia_maintenance import DATABASE,rollback_update
from mia_cognition import CognitiveMind
from mia_release import installed_version
from mia_update import load_manifest
root=Path.cwd()
assert installed_version(root)=='0.8.3'
assert load_manifest(root)['commit']=='9129c163d2aec57cd92edac249072d43327178de'
assert (root/'unrelated-local-note.txt').read_text()=='preserve me'
m=CognitiveMind(DATABASE)
assert 'emerald' in m.respond('What is my favorite color?').lower()
m.close()
assert rollback_update(root)
assert installed_version(root)=='0.8.2'
assert load_manifest(root) is None
assert (root/'unrelated-local-note.txt').read_text()=='preserve me'
print('Real release upgrade, persistent memory, unknown file preservation and rollback passed.')
"""
    subprocess.run([sys.executable,"-c",verify],cwd=app,env=env,check=True,timeout=120)
