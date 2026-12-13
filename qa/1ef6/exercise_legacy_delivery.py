"""Exercise the two-stage delivery through unmodified raw legacy updaters."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from build_legacy_delivery import create, PREDECESSORS
from mia_maintenance import safe_extract
from tools.build_application_archive import archive, build

INSTALL = r"""
from pathlib import Path
from unittest.mock import patch
import sys
from mia_maintenance import stage_update
package, revision, tree = sys.argv[1:]
with patch("mia_maintenance.request_bytes",return_value=Path(package).read_bytes()):
    _, _, changed = stage_update(Path.cwd(),target_sha=revision,expected_tree=tree,expected_version="0.9.2")
assert changed
"""
FOLLOW = r"""
from importlib.machinery import SourceFileLoader
from pathlib import Path
from threading import Event
import sys
from mia_update import load_manifest,rollback,update_lock
bridge=SourceFileLoader("bridge","mia_desktop.pyw").load_module()
root=Path.cwd()
canonical, state, prior = sys.argv[1:]
def preflight(tree, commit, _progress, _cancel):
    assert (tree/"mia-dependencies.json").is_file()
    if state == "offline":
        raise ConnectionError("controlled unavailable runtime")
try:
    bridge.switch_to_canonical(root,lambda *a:None,Event(),lambda:None,
        acquire=lambda *_:Path(canonical).read_bytes(),configure=preflight)
except ConnectionError:
    assert state == "offline" and (root/"MIA-VERSION.txt").read_text().strip() == prior and load_manifest(root) is None
else:
    assert state == "success" and (root/"MIA-VERSION.txt").read_text().strip() == "0.9.2"
    assert load_manifest(root)["commit"] == bridge.DELIVERY["projection_commit"]
    with update_lock(root) as control:
        assert rollback(root,control)
    assert (root/"MIA-VERSION.txt").read_text().strip() == prior and load_manifest(root) is None
"""
def main(delivery):
    bridge = create(delivery,delivery)
    with tempfile.TemporaryDirectory(prefix="mia-raw-bridge-tests-") as tmp:
        tmp = Path(tmp)
        cases = []
        for previous, projected in PREDECESSORS:
            old = tmp/"previous.zip"
            if projected:
                receipt = build(previous,tmp)
                previous = receipt["projection_commit"]
                old.write_bytes((tmp/"application.zip").read_bytes())
            else:
                old.write_bytes(archive(previous))
            for state in ("offline","success"):
                instance = tmp/(previous[:8]+"-"+state)
                instance.mkdir()
                safe_extract(old,instance,previous)
                version = (instance/"MIA-VERSION.txt").read_text().strip()
                home = instance.parent / (instance.name+"-home")
                home.mkdir()
                user_data = home / ".mia"
                user_data.mkdir()
                memory = user_data / "mind.sqlite3"
                with closing(sqlite3.connect(memory)) as database:
                    database.execute("CREATE TABLE fixture (test_record TEXT)")
                    database.execute("INSERT INTO fixture VALUES ('synthetic installation record')")
                    database.commit()
                original = memory.read_bytes()
                env = dict(os.environ, USERPROFILE=str(home), PYTHONUTF8="1")
                if os.name != "nt":
                    env["HOME"] = str(home)
                subprocess.run([sys.executable,"-c",INSTALL,str(delivery/"legacy-bridge.zip"),
                    bridge["bridge"],bridge["bridge_tree"]],cwd=instance,env=env,check=True)
                subprocess.run([sys.executable,"-c",FOLLOW,str(delivery/"application.zip"),state,version],
                               cwd=instance,env=env,check=True)
                assert original == memory.read_bytes()
                cases.append({"baseline":previous,"version":version,"dependency_outcome":state,
                              "original_profile_preserved":True,"rolled_back":True,"passed":True})
        (delivery/"legacy-delivery-tests.json").write_text(json.dumps(cases,indent=2)+"\n",encoding="utf8")

if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
