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
from mia_update import MANIFEST, digest
from tools.build_application_archive import archive, git

WRAPPER = r"""
import json, sys
from pathlib import Path
from unittest.mock import patch
import mia_maintenance as old
root=Path.cwd()
package, revision, tree, expected= sys.argv[1:]
payload = Path(package).read_bytes()
with patch.object(old, "request_bytes", return_value=payload):
    try:
        _, _, changed=old.stage_update(root, target_sha=revision, expected_tree=tree, expected_version="0.9.2")
    except ValueError as error:
        if expected == "restored" or "unmanaged local file" not in str(error):
            raise
        assert (root / "MIA-VERSION.txt").read_text().strip() == "0.8.3"
        sys.exit(0)
assert expected == "restored"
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
        contents = safe_extract(package, app, older)
        home = folder / "home"
        home.mkdir()
        env = dict(os.environ, USERPROFILE=str(home), PYTHONUTF8="1")
        if os.name != "nt":
            env["HOME"] = str(home)
        with_backup = [str(path / "application.zip"), report["projection_commit"], report["projection_tree"]]
        subprocess.run([sys.executable,"-c",WRAPPER,*with_backup,"refusal"],cwd=app,env=env,check=True)
        # Represent a verified installed copy with the exact existing updater's
        # source ownership format. The raw extracted build was examined above.
        files = {name: digest(app / name) for name in contents}
        (app / MANIFEST).write_text(json.dumps({"commit": older, "files": files}), encoding="utf-8")
        subprocess.run([sys.executable,"-c",WRAPPER,*with_backup,"restored"],cwd=app,env=env,check=True)
        subprocess.run([sys.executable,"-c",BOOTSTRAP,report["projection_commit"]],cwd=app,env=env,check=True)
    (path / "legacy-bootstrap.json").write_text(json.dumps({"published_start": older,
        "fixture_target": report["projection_commit"], "raw_extracted_install_refused_unknown_ownership": True,
        "old_updater_with_verified_ownership_committed": True,
        "failed_dependency_bootstrap_restored_previous_source": True, "delivery": "controlled fixture"},indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
