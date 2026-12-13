"""Use the last published Windows updater against the exact canonical fixture."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mia_maintenance import safe_extract
from tools.build_application_archive import archive, git

WRAPPER = r"""
import json, sys
from pathlib import Path
from unittest.mock import patch
import mia_maintenance as old
root=Path.cwd()
package, revision, tree, previous= sys.argv[1:]
payload = Path(package).read_bytes()
# The extracted old archive owns no installation manifest. Use the published
# installed-version blob inventory from its exact Git commit, as GitHub would.
original = json.loads(Path(previous).read_text(encoding="utf-8"))
with patch.object(old, "request_bytes", return_value=payload), \
     patch.object(old, "prior_release_blobs", return_value=original):
    _, _, changed=old.stage_update(root, target_sha=revision, expected_tree=tree, expected_version="0.9.2")
assert changed and (root / "mia-dependencies.json").is_file()
assert (root / "MIA-VERSION.txt").read_text().strip() == "0.9.2"
assert (root / "MIA-SOURCE-MANIFEST.json").is_file()
"""
BOOTSTRAP = r"""
from pathlib import Path
import sys
from threading import Event
from unittest.mock import patch
from urllib.error import URLError
from mia_installation import bootstrap_updated_app
from mia_release import installed_version
from mia_update import update_lock
root=Path.cwd()
with update_lock(root,"application.lock"), patch("mia_installation.prepare",side_effect=URLError("simulated unavailable server")):
    try:
        bootstrap_updated_app(root,sys.argv[1],lambda _:None,Event())
    except URLError:
        pass
    else:
        raise AssertionError("The failed preparation was not reported")
assert installed_version(root) == "0.8.3"
assert not (root / "mia-dependencies.json").exists()
"""


def main(path):
    path = path.resolve()
    report = json.loads((path / "package-report.json").read_text(encoding="utf-8"))
    git("fetch", "origin", "refs/tags/v0.8.3:refs/tags/v0.8.3")
    older = git("rev-parse", "v0.8.3^{commit}").decode().strip()
    with tempfile.TemporaryDirectory(prefix="mia-published-bootstrap-") as folder:
        folder = Path(folder)
        app = folder / "app"
        app.mkdir()
        package = folder / "old.zip"
        package.write_bytes(archive(older))
        modes = safe_extract(package, app, older)
        # Use the exact installed files' Git object IDs. No ownership is claimed
        # for anything outside the verified older archive.
        actual = {name: git("rev-parse", f"{older}:{name}").decode().strip() for name in modes}
        blobs = folder / "old-blobs.json"
        blobs.write_text(json.dumps(actual), encoding="utf-8")
        home = folder / "home"
        home.mkdir()
        env = dict(os.environ, USERPROFILE=str(home), PYTHONUTF8="1")
        if os.name != "nt":
            env["HOME"] = str(home)
        with_backup = [str(path / "application.zip"), report["projection_commit"], report["projection_tree"], str(blobs)]
        subprocess.run([sys.executable,"-c",WRAPPER,*with_backup],cwd=app, env=env,check=True)
        subprocess.run([sys.executable,"-c",BOOTSTRAP,report["projection_commit"]],cwd=app,env=env,check=True)
    (path / "legacy-bootstrap.json").write_text(json.dumps({"published_start": older,
        "fixture_target": report["projection_commit"], "old_updater_verified_and_committed": True,
        "failed_dependency_bootstrap_restored_previous_source": True, "delivery": "controlled fixture"},indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
