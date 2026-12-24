"""Read-only qualification review. Run inside the source checkout with application.zip package-report.json SOURCE_SHA."""
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile


def check(ok, message):
    if not ok:
        raise ValueError(message)


def git_id(kind, data):
    return hashlib.sha1(f"{kind} {len(data)}\0".encode() + data).digest()


def tree_id(directory):
    entries = []
    for name, node in directory.items():
        folder = isinstance(node, dict)
        mode, digest = (b"40000", tree_id(node)) if folder else node
        entries.append((name + (b"/" if folder else b""), mode + b" " + name + b"\0" + digest))
    return git_id("tree", b"".join(record for _, record in sorted(entries)))


def included(path):
    if path.startswith("tools/"):
        return path == "tools/install_managed_ollama.py"
    return (not path.startswith((".github/", "qa/", "tests/", "docs/", "cognitive_lab/", "evaluate_"))
            and path not in {".gitattributes", ".gitignore", "AGENTS.md", "build_voice_pack.py",
                             "Validate-MIA-Experimental.cmd", "Install-0.8.3-Preview.cmd"}
            and "__pycache__" not in path.split("/") and not path.endswith((".pyc", ".pyo")))


def review(archive, report, source):
    r = json.loads(report.read_bytes())
    check(re.fullmatch("[0-9a-f]{40}", source) and source == r["source"], "Frozen source mismatch")
    check(archive.name == "application.zip", "Unexpected archive name")
    raw = archive.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    check(digest == r["archive_sha256"] and len(raw) == r["archive_bytes"] <= 40 * 1024**2, "Archive hash or size")
    check(r["canonical_blob_mode_verification"] is True, "Windows verification missing")
    rows = subprocess.check_output(["git", "--no-replace-objects", "ls-tree", "--full-tree", "-rlz", source])
    kept, excluded = {}, {}
    for row in rows.rstrip(b"\0").split(b"\0"):
        meta, path = row.decode().split("\t", 1)
        mode, kind, oid, size = meta.split()
        check(kind == "blob" and mode in ("100644", "100755"), path)
        inventory = kept if included(path) else excluded
        inventory[path] = dict(mode=mode, blob=oid, bytes=int(size))
    check(len(kept) == r["kept_files"] and len(excluded) == r["excluded_files"], "Inventory counts")
    check(excluded == r.get("excluded_inventory", excluded), "Excluded inventory")
    root, seen = {}, set()
    prefix = "Mia-" + r["projection_commit"] + "/"
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        expanded = sum(item.file_size for item in z.infolist())
        check(expanded == r["expanded_bytes"] <= 100 * 1024**2, "Expanded bytes")
        for item in z.infolist():
            path = item.filename.removeprefix(prefix)
            check(item.orig_filename == prefix + path and path in kept and path not in seen, item.filename)
            check("\\" not in path and ":" not in path and not {"", ".", ".."}.intersection(path.split("/")), path)
            seen.add(path)
            data = z.read(item)
            mode = format(item.external_attr >> 16, "o")
            blob = git_id("blob", data)
            check(dict(mode=mode, blob=blob.hex(), bytes=len(data)) == kept[path], path)
            node = root
            *parents, name = path.encode().split(b"/")
            for parent in parents:
                node = node.setdefault(parent, {})
            node[name] = mode.encode(), blob
        check(seen == kept.keys(), "Missing source files")
        version = z.read(prefix + "MIA-VERSION.txt").decode().strip()
        launcher = z.read(prefix + "Launch-MIA-Desktop.cmd").decode()
        check(version == "0.9.6" and "%PY% mia_desktop.pyw" in launcher and "mia_desktop.pyw" in seen,
              "Version or launcher target")
        title = next(line[6:] for line in launcher.splitlines() if line.lower().startswith("title "))
    tree = tree_id(root).hex()
    check(tree == r["projection_tree"], "Reconstructed tree")
    identity = "MIA isolated package builder <mia-package@invalid> 1797033600 +0000"
    commit = (f"tree {tree}\nparent {source}\nauthor {identity}\ncommitter {identity}\n\n"
              f"Application-only package projection of {source}\n")
    projection = git_id("commit", commit.encode()).hex()
    check(projection == r["projection_commit"], "Reconstructed projection commit")
    assets = sum(path.startswith("assets/") for path in seen)
    sprites = sum(path.startswith("assets/sprites/") for path in seen)
    check(assets == r["package_groups"]["runtime_assets"]["files"] == 54 and sprites == 50, "Approved asset counts")
    return dict(source=source, projection_commit=projection, projection_tree=tree, version=version,
                archive=archive.name, archive_sha256=digest, archive_bytes=len(raw), expanded_bytes=expanded,
                verified_files=len(seen), excluded_files=len(excluded), assets=assets, sprites=sprites,
                launcher="Launch-MIA-Desktop.cmd", launcher_target="mia_desktop.pyw", launcher_title=title,
                stale_title=version not in title, launch_tested=False)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    print(json.dumps(review(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]), indent=2))
