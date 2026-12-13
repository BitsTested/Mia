"""Published-release discovery and pinned, user-approved updates."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

API="https://api.github.com/repos/BitsTested/Mia"
VERSION_FILE="MIA-VERSION.txt"
VERSION_RE=re.compile(r"(0|[1-9]\d{0,3})\.(0|[1-9]\d{0,3})\.(0|[1-9]\d{0,3})(-dev)?")
SHA_RE=re.compile(r"[a-f0-9]{40}")

def version_key(value):
    match=VERSION_RE.fullmatch(value)
    if not match:
        raise ValueError("Invalid MIA version.")
    return tuple(map(int,match.groups()[:3]))+(0 if match[4] else 1,)

def installed_version(root):
    path=Path(root)/VERSION_FILE
    if not path.is_file():
        return "0.0.0-dev"
    value=path.read_text(encoding="ascii").strip()
    version_key(value)
    return value

@dataclass(frozen=True)
class Release:
    version:str
    sha:str
    tree:str | None = None
    def __post_init__(self):
        version_key(self.version)
        if not SHA_RE.fullmatch(self.sha):
            raise ValueError("Invalid published release.")
        if self.tree is not None and not SHA_RE.fullmatch(self.tree):
            raise ValueError("Invalid released Git tree.")

def check_release(root,fetch=None):
    if fetch is None:
        from mia_maintenance import request_bytes
        fetch=request_bytes
    current=installed_version(root)
    # Compare all published versions rather than relying on GitHub's latest
    # flag (which can point to an older release after a maintenance release).
    preview = current.endswith("-dev") and current != "0.0.0-dev"
    eligible = []
    page_size = 100
    for page in range(1, 21):
        items = json.loads(fetch(API+f"/releases?per_page={page_size}&page={page}",2*1024*1024))
        if not isinstance(items, list) or len(items) > page_size:
            raise ValueError("Invalid GitHub release list.")
        for item in items:
            if not isinstance(item, dict) or item.get("draft") is not False:
                continue
            tag = item.get("tag_name", "")
            if not isinstance(tag, str) or not tag.startswith("v") or not VERSION_RE.fullmatch(tag[1:]):
                continue
            version = tag[1:]
            is_preview = version.endswith("-dev")
            if item.get("prerelease") is not is_preview or (is_preview and not preview):
                continue
            if version_key(version) > version_key(current):
                eligible.append(version)
        if len(items) < page_size:
            break
    else:
        raise ValueError("Release inventory exceeds the updater's safe scan limit.")
    if not eligible:
        return None
    version = max(eligible, key=version_key)
    tag = "v" + version
    commit=json.loads(fetch(API+"/commits/"+tag,2*1024*1024))
    try:
        return Release(version,commit["sha"],commit["commit"]["tree"]["sha"])
    except (KeyError, TypeError) as exc:
        raise ValueError("GitHub did not supply the approved release's Git tree.") from exc

def install_release(root,release,**installation):
    from mia_maintenance import stage_update
    current = installed_version(root)
    if release.version.endswith("-dev") and not current.endswith("-dev"):
        raise ValueError("Stable installations require explicit preview enrollment.")
    if version_key(release.version)<=version_key(current):
        return False
    if release.tree is None:
        raise ValueError("This release has no approved Git tree. Check for updates again.")
    _,_,changed=stage_update(root,target_sha=release.sha,expected_version=release.version,
                             expected_tree=release.tree,**installation)
    return changed
