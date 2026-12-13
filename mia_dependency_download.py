"""Bounded, resumable downloads for the known Windows dependency hosts."""
from hashlib import sha256
import os
import re
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from mia_update import checked


class InstallCancelled(Exception):
    pass


def check_cancel(cancel):
    if cancel.is_set():
        raise InstallCancelled("Installation cancelled before commitment.")


class TrustedRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443)
            or parsed.hostname not in {"github.com", "release-assets.githubusercontent.com",
                                      "objects.githubusercontent.com", "registry.ollama.ai",
                                      "dd20bb891979d25aebc8bec07b2b3bbc.r2.cloudflarestorage.com"}):
        raise ValueError("Dependency redirected outside its trusted HTTPS hosts.")


def verify_download(path, size, checksum, cancel):
    if path.stat().st_size != size:
        raise ValueError("Dependency download has an unexpected size.")
    digest = sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            check_cancel(cancel)
            digest.update(block)
    if digest.hexdigest() != checksum:
        raise ValueError("Dependency failed SHA-256 verification.")


def download(url, target, size, checksum, progress, cancel, *, opener=None):
    check_url(url)
    opener = opener or build_opener(TrustedRedirect())
    if target.is_file():
        try:
            verify_download(target, size, checksum, cancel)
            return target
        except ValueError:
            target.unlink()
    part = checked(target.parent, (target.with_name(target.name + ".part").name,))
    offset = part.stat().st_size if part.exists() else 0
    if offset > size:
        part.unlink()
        offset = 0
    if offset < size:
        headers = {"User-Agent": "MIA-dependencies/1", "Accept-Encoding": "identity"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        check_cancel(cancel)
        with opener.open(Request(url, headers=headers), timeout=15) as response:
            status = response.status
            if status == 200:
                offset = 0
            elif status != 206 or not re.fullmatch(
                rf"bytes {offset}-{size-1}/{size}", response.headers.get("Content-Range", "")
            ):
                part.unlink(missing_ok=True)
                raise ValueError("Dependency server sent an invalid download range.")
            while_limit = size - offset
            with part.open("ab" if offset else "wb") as output:
                progress(offset, size)
                while while_limit:
                    check_cancel(cancel)
                    block = response.read(min(1024 * 1024, while_limit))
                    if not block:
                        raise ConnectionError("Download was interrupted. A retry can use the saved partial file.")
                    output.write(block)
                    offset += len(block)
                    while_limit -= len(block)
                    progress(offset, size)
                if response.read(1):
                    output.close()
                    part.unlink()
                    raise ValueError("Dependency server exceeded the approved size.")
                output.flush()
                os.fsync(output.fileno())
    try:
        verify_download(part, size, checksum, cancel)
    except ValueError:
        part.unlink(missing_ok=True)
        raise
    part.replace(target)
    return target
