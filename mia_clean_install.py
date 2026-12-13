"""Clean Windows setup launched by the bounded, self-extracting review installer."""
import json
import os
from pathlib import Path
from shutil import disk_usage
import sys
import tempfile

from mia_dependency_download import check_cancel, verify_download
from mia_installation import installation_status, prepare, record_lifecycle, validate_platform
from mia_maintenance import backup_profiles, create_shortcuts, safe_extract, verify_git_tree
from mia_release import installed_version
from mia_start import environment_python, installation_voice_dir
from mia_update import (COMMIT_MARKER, MANIFEST, checked, desktop_lock, source_manifest, write_json)


def install_clean(archive, receipt, destination, progress, cancel, commit):
    validate_platform()
    with desktop_lock():
        if destination.exists():
            raise FileExistsError("MIA is already installed in this folder. Open MIA and select Update.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        if disk_usage(destination.parent).free < receipt["expanded_bytes"] + 256 * 1024**2:
            raise OSError("Not enough free space to extract the application.")
        progress("Verifying the downloaded application")
        verify_download(archive, receipt["archive_bytes"], receipt["archive_sha256"], cancel)
        with tempfile.TemporaryDirectory(prefix="mia-install-", dir=destination.parent) as scratch:
            app = Path(scratch) / "app"
            app.mkdir()
            revision = receipt["projection_commit"]
            modes = safe_extract(archive, app, revision)
            verify_git_tree(app, modes, receipt["projection_tree"])
            if receipt["version"] != installed_version(app):
                raise ValueError("The verified archive does not match the setup version.")
            prepare(app, revision, progress, cancel)
            progress("Backing up any existing profiles")
            backup_profiles()
            application = source_manifest(app, revision)
            write_json(app / MANIFEST, application, app)
            (app / COMMIT_MARKER).write_text(revision + "\n", encoding="ascii")
            commit()
            # A fresh install becomes visible in one rename on the same volume.
            app.rename(destination)
            try:
                _, state = installation_status(destination)
                python = environment_python(installation_voice_dir(Path.home(), state["speech"]))
                create_shortcuts(desktop_only=True, install_dir=destination, interpreter=python)
            except BaseException:
                destination.rename(app)
                raise
    record_lifecycle("installed", receipt["projection_commit"])


def main():
    from mia_update_window import notify, progress_window, reopen_checked
    archive, metadata = map(Path, sys.argv[1:])
    with metadata.open("rb") as source:
        receipt = json.loads(source.read(16385))
    destination = checked(Path(os.environ["LOCALAPPDATA"]), ("Project MIA", "Application"))
    _, error = progress_window("Installing MIA", lambda progress, cancel, commit:
        install_clean(archive, receipt, destination, progress, cancel, commit))
    if error is not None:
        notify("MIA setup", str(error))
        return 1
    try:
        reopen_checked(destination)
    except (OSError,RuntimeError,ValueError) as error:
        record_lifecycle("failed",receipt["projection_commit"])
        notify("MIA setup",str(error))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
