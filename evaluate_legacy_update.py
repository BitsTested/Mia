"""One-time migration regression from the owner's original 0.7.0-dev archive.
Uses synthetic memory and the real old updater, never a user database.
"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

OLD = "1a71d556327703e5f8ae550e09d9d3ff0fd72ee0"
OLD_WARDROBE = "6094897618bf11db72ca0f7f6447ec682d9ac59e"

def main():
    sha = os.environ["GITHUB_SHA"]
    version = (Path(__file__).resolve().parent / "MIA-VERSION.txt").read_text().strip()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        archive = root / "original.zip"
        with urllib.request.urlopen("https://codeload.github.com/BitsTested/Mia/zip/" + OLD, timeout=60) as source:
            archive.write_bytes(source.read(40 * 1024 * 1024))
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(root)
        app = root / ("Mia-" + OLD)
        env = dict(os.environ, PYTHONUTF8="1")
        script = """
from pathlib import Path
import hashlib
import sqlite3
import sys
import mia_maintenance
import mia_update
from mia_cognition import CognitiveMind
root = Path.cwd()
db = root.parent / 'synthetic.sqlite3'
mind = CognitiveMind(db)
mind.respond('Remember that my favorite color is emerald.')
mind.close()
# These two exact files were omitted by the old updater. This is a
# test-only compatibility bridge, not a claim that unpatched 0.7.0 works.
for name, expected in {
    'tests/test_wardrobe.py':'6094897618bf11db72ca0f7f6447ec682d9ac59e',
    'mia_wardrobe.py':'dd28825b879c2a5ff247bc2828987c6d814a6d75',
}.items():
    original=(root/name).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(original)).encode()+b'\\0'+original).hexdigest()==expected
    mia_update.LEGACY=mia_update.LEGACY|{name}
print('Verified compatibility bridge for two omitted 0.7.0 files.')
_, backup, changed = mia_maintenance.stage_update(root, source=db, backups=root.parent/'backups', target_sha=sys.argv[1], expected_version=sys.argv[2])
assert changed and backup is not None
assert (root/'MIA-VERSION.txt').read_text().strip() == sys.argv[2]
assert (root/'assets/sprites/character/gym.png').is_file()
assert sqlite3.connect(db).execute('select count(*) from memories').fetchone()[0] == 1
"""
        subprocess.run([sys.executable, "-c", script, sha, version], cwd=app, env=env, check=True, timeout=120)
        # Verify the actual new source opens the same DB after update, then roll back.
        subprocess.run([sys.executable, "-c", """
from pathlib import Path
from mia_cognition import CognitiveMind
from mia_maintenance import rollback_update
root=Path.cwd()
mind=CognitiveMind(root.parent/'synthetic.sqlite3')
assert 'emerald' in mind.respond('/memory')
mind.close()
assert rollback_update(root)
assert (root/'MIA-VERSION.txt').read_text().strip()=='0.7.0-dev'
"""], cwd=app, env=env, check=True, timeout=120)
        print("Original archive migration, memory retention and rollback passed.")

if __name__ == "__main__":
    main()
