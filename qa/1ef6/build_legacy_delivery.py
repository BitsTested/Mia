"""Build the bounded GitHub release front end for exact raw legacy installations."""
import json
import os
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.build_application_archive import archive, build, git, inventory, sha256
from mia_release import version_key

PREDECESSORS = (
    ("9129c163d2aec57cd92edac249072d43327178de", False),
    # The Director's issued 0.9.0 archive predates the later projection.
    ("14fe24cec741d90cbcc8287147a38636b91f7b3c", False),
    ("b9e1085335d754237551a5ffa9ed3f9b9e3e7649", True),
)
REQUIRED = ("MIA-VERSION.txt", "mia_cognition.py", "mia_mind.py", "mia_update.py", "README.md", "Start-MIA.cmd")


def fingerprint(bundle, checkpoint):
    import io
    with ZipFile(io.BytesIO(bundle)) as z:
        return {"commit": checkpoint, "files": {
            name.removeprefix("Mia-" + checkpoint + "/"): sha256(z.read(name))
            for name in z.namelist() if not name.endswith("/")
        }}


def create(delivery, directory):
    receipt = delivery / "installation-receipt.json"
    if not receipt.exists():
        receipt = delivery / "package-report.json"
    report = json.loads(receipt.read_text(encoding="utf8"))
    candidate = report["projection_commit"]
    source = report["source"]
    version = git("show", candidate + ":MIA-VERSION.txt").decode("ascii").strip()
    if not version_key(version)[3]:
        raise ValueError("A stable-channel bridge requires a numeric release version.")
    asset = f"https://github.com/BitsTested/Mia/releases/download/v{version}/application.zip"
    # Narrow bootstrap allowlist based on known exact prior bytes.
    candidates = []
    with tempfile.TemporaryDirectory(prefix="mia-legacy-bridge-") as tmp:
        tmp = Path(tmp)
        for previous, projected in PREDECESSORS:
            if projected:
                before = build(previous,tmp)
                previous = before["projection_commit"]
                candidates.append(fingerprint((tmp / "application.zip").read_bytes(),previous))
            else:
                candidates.append(fingerprint(archive(previous),previous))
        text = (ROOT / "qa/1ef6/legacy_launcher.py").read_text(encoding="utf8")
        values = {key: report[key] for key in ("archive_bytes", "archive_sha256", "projection_commit", "projection_tree")}
        if version == "0.9.6":
            values["version"] = version
        launcher = text.replace("DELIVERY = None", "DELIVERY = " + repr(values)).replace(
            "KNOWN = None", "KNOWN = " + repr(candidates)).replace("ASSET = None", "ASSET = " + repr(asset))
        oid = git("hash-object","-w","--stdin",input=launcher.encode()).decode().strip()
        env = dict(os.environ, GIT_INDEX_FILE=str(tmp / "bridge-index"),
            GIT_AUTHOR_NAME="MIA verified delivery",GIT_AUTHOR_EMAIL="mia-delivery@invalid",
            GIT_COMMITTER_NAME="MIA verified delivery",GIT_COMMITTER_EMAIL="mia-delivery@invalid",
            GIT_AUTHOR_DATE="2026-12-13T00:00:00Z",GIT_COMMITTER_DATE="2026-12-13T00:00:00Z")
        git("read-tree","--empty",env=env)
        existing = inventory(candidate)
        for name in REQUIRED:
            git("update-index","--add","--cacheinfo",f"{existing[name]['mode']},{existing[name]['blob']},{name}",env=env)
        git("update-index","--add","--cacheinfo",f"100644,{oid},mia_desktop.pyw",env=env)
        tree = git("write-tree",env=env).decode().strip()
        revision = git("commit-tree",tree,"-p",source,env=env,
                       input=f"MIA {version} legacy delivery bootstrap\n".encode("ascii")).decode().strip()
        delivery_zip = archive(revision)
    assert len(delivery_zip) < 40 * 1024**2
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "legacy-bridge.zip").write_bytes(delivery_zip)
    identity = {"bridge": revision,"bridge_tree": tree,"bridge_zip_sha256": sha256(delivery_zip),
                "bridge_bytes": len(delivery_zip),"canonical": candidate,
                "version": version,
                "legacy_baselines": [b["commit"] for b in candidates]}
    (directory / "legacy-delivery.json").write_text(json.dumps(identity,indent=2)+"\n",encoding="utf8")
    return identity


if __name__ == "__main__":
    create(*map(Path,sys.argv[1:]))
