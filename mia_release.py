"""Published-release discovery and pinned, user-approved updates."""
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError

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
    def __post_init__(self):
        version_key(self.version)
        if self.version.endswith("-dev") or not SHA_RE.fullmatch(self.sha):
            raise ValueError("Invalid published release.")

def check_release(root,fetch=None):
    if fetch is None:
        from mia_maintenance import request_bytes
        fetch=request_bytes
    current=installed_version(root)
    try:
        release=json.loads(fetch(API+"/releases/latest",2*1024*1024))
    except HTTPError as exc:
        if exc.code==404:
            return None
        raise
    if release.get("draft") is not False or release.get("prerelease") is not False:
        return None
    tag=release.get("tag_name","")
    if not isinstance(tag,str) or not tag.startswith("v"):
        raise ValueError("Invalid release tag.")
    version=tag[1:]
    if version.endswith("-dev"):
        raise ValueError("Development version cannot be a stable update.")
    if version_key(version)<=version_key(current):
        return None
    commit=json.loads(fetch(API+"/commits/"+tag,2*1024*1024))
    return Release(version,commit["sha"])

def install_release(root,release):
    from mia_maintenance import stage_update
    if version_key(release.version)<=version_key(installed_version(root)):
        return False
    _,_,changed=stage_update(root,target_sha=release.sha,expected_version=release.version)
    return changed
