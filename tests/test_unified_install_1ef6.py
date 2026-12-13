from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.error import URLError
from zipfile import ZipFile

import mia_clean_install as clean
from mia_dependency_download import InstallCancelled, download
import mia_installation as setup
import mia_maintenance as maintenance
import mia_update
from mia_runtime import LocalRuntime
from tools import install_managed_ollama as vendor


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_object(kind, data):
    return hashlib.sha1(f"{kind} {len(data)}\0".encode() + data).digest()


def portable_zip(folder, revision, files):
    archive = folder / "application.zip"
    tree = b"".join(f"100644 {name}\0".encode() + git_object("blob", data)
                    for name, data in sorted(files.items()))
    with ZipFile(archive, "w") as output:
        for name, data in files.items():
            output.writestr(f"Mia-{revision}/{name}", data)
    return archive, git_object("tree", tree).hex()


class Response(io.BytesIO):
    def __init__(self, data, status=200, **headers):
        super().__init__(data)
        self.status = status
        self.headers = headers


class UnifiedInstallationTests(unittest.TestCase):
    def compile_vendor_fixture(self, folder):
        path = folder / "vendor.zip"
        pe = b"MZ" + b"\0" * 58 + b"\x40\0\0\0" + b"PE\0\0\x64\x86"
        with ZipFile(path, "w") as archive:
            for name in vendor.RUNTIME_FILES:
                archive.writestr(name, pe)
        return path

    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.sha = "a" * 40
        self.previous = "b" * 40
        self.home = self.root / "home"
        self.home.mkdir()
        self.app = self.root / "app"
        self.app.mkdir()
        self.db = self.home / "profile.sqlite3"
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("CREATE TABLE fixture (value TEXT)")
            conn.execute("INSERT INTO fixture VALUES ('synthetic profile')")
            conn.commit()
        self.files = {
            "mia_cognition.py": b"new cognition\n",
            "mia_mind.py": b"new mind\n",
            "Start-MIA.cmd": b"start\n",
            "README.md": b"info\n",
            "mia_desktop.pyw": b"desktop\n",
            "MIA-VERSION.txt": b"0.9.2\n",
            setup.MANIFEST: Path(setup.MANIFEST).read_bytes(),
        }
        self.bundle, self.tree = portable_zip(self.root, self.sha, self.files)

    def old_install(self):
        for name, data in self.files.items():
            if name != setup.MANIFEST:
                (self.app / name).write_bytes(data if name != "MIA-VERSION.txt" else b"0.9.0\n")
        (self.app / "mia_mind.py").write_text("old mind\n")
        (self.app / mia_update.MANIFEST).write_text(json.dumps(mia_update.source_manifest(self.app, self.previous)))

    def staged_install(self, prepare, cancel=None):
        def before_commit():
            if cancel and cancel.is_set():
                raise InstallCancelled()
        with patch("mia_maintenance.request_bytes", return_value=self.bundle.read_bytes()):
            return maintenance.stage_update(self.app, self.db, self.root / "backups", self.sha, "0.9.2", self.tree,
                                            prepare=prepare, before_commit=before_commit)

    def test_automatic_stage_clean_download_and_reuse_with_real_windows_zip_stage(self):
        vendor_zip = self.compile_vendor_fixture(self.root)
        size, checksum = vendor_zip.stat().st_size, sha(vendor_zip.read_bytes())
        payload = b"checked model fixture"
        blob = sha(payload)
        for name, data in self.files.items():
            (self.app / name).write_bytes(data)
        def acquire(url, dest, count, expected, _progress, _cancel):
            contents = vendor_zip.read_bytes() if url == setup.RUNTIME_URL else payload
            self.assertEqual(count, len(contents))
            self.assertEqual(expected, sha(contents))
            dest.write_bytes(contents)
        check = Mock()
        with patch("mia_installation.sys", SimpleNamespace(platform="win32")), \
                patch.object(setup, "validate_platform"), patch.object(setup, "_files", return_value=[(blob, len(payload))]), \
                patch.object(setup, "_check_space"), patch.object(setup, "download", side_effect=acquire) as fetch, \
                patch.object(setup, "check_runtime", check), \
                patch("mia_start.prepare_installation_speech", return_value="managed"), \
                patch.object(setup, "CANDIDATE_SIZE", size), patch.object(setup, "CANDIDATE_SHA256", checksum), \
                patch.object(vendor, "CANDIDATE_SIZE", size), patch.object(vendor, "CANDIDATE_SHA256", checksum), \
                patch.object(setup, "read_requirements", wraps=setup.read_requirements) as read:
            # Manifest pin verification uses the approved metadata. Only the subsequent delivery
            # and platform checks are substituted for this tiny, architecture-checked fixture.
            self.assertEqual(setup.MANIFEST, "mia-dependencies.json")
            read.return_value = {"fixture": True}
            setup.prepare(self.app, self.sha, Mock(), Event(), home=self.home)
            self.assertEqual(fetch.call_count, 2)
            self.assertTrue(vendor.verify_candidate(self.home).is_file())
            standard = setup.model_path(self.home, "standard")
            (standard / "blobs").mkdir(parents=True)
            (standard / "blobs" / ("sha256-" + blob)).write_bytes(payload)
            manifest = standard.joinpath(*setup.MODEL_PART)
            manifest.parent.mkdir(parents=True)
            manifest.write_bytes(setup.MODEL_MANIFEST)
            setup.prepare(self.app, self.previous, Mock(), Event(), home=self.home)
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(check.call_args.args[1], standard)

    def test_upgrade_failure_cancel_and_rollback_keep_profile_and_prior_source(self):
        self.old_install()
        unpacked = Mock(side_effect=RuntimeError("runtime startup failed"))
        with self.assertRaisesRegex(RuntimeError, "startup failed"):
            self.staged_install(unpacked)
        self.assertEqual((self.app / "MIA-VERSION.txt").read_text().strip(), "0.9.0")
        cancel = Event()
        with self.assertRaises(InstallCancelled):
            self.staged_install(lambda *_: cancel.set(), cancel=cancel)
        self.assertEqual((self.app / "mia_mind.py").read_text(), "old mind\n")
        self.assertTrue(self.staged_install(lambda *_: None)[2])
        self.assertTrue(maintenance.rollback_update(self.app))
        self.assertEqual(mia_update.load_manifest(self.app)["commit"], self.previous)
        with closing(sqlite3.connect(self.db)) as conn:
            self.assertEqual(conn.execute("SELECT value FROM fixture").fetchone()[0], "synthetic profile")

    def test_legacy_handoff_rolls_back_if_first_launch_setup_fails(self):
        self.old_install()
        self.assertTrue(self.staged_install(None)[2])
        with mia_update.update_lock(self.app, "application.lock"), \
                patch.object(setup, "prepare", side_effect=URLError("offline")), patch.object(setup, "record_lifecycle"):
            with self.assertRaises(URLError):
                setup.bootstrap_updated_app(self.app, self.sha, Mock(), Event())
        self.assertEqual(mia_update.load_manifest(self.app)["commit"], self.previous)
        self.assertFalse((self.app / setup.MANIFEST).exists())

    def test_disk_and_duplicate_setup_before_work(self):
        with patch("mia_installation.shutil.disk_usage", return_value=SimpleNamespace(free=1)):
            with self.assertRaisesRegex(OSError, "Not enough"):
                setup._check_space(self.root, 2)
        self.old_install()
        with mia_update.update_lock(self.app, "application.lock"):
            with self.assertRaises(OSError):
                self.staged_install(lambda *_: self.fail("duplicate installation reached dependency preparation"))

    def test_clean_source_appears_only_after_preparation_and_shortcut(self):
        receipt = {"expanded_bytes": 100, "archive_bytes": self.bundle.stat().st_size,
                   "archive_sha256": sha(self.bundle.read_bytes()), "projection_commit": self.sha,
                   "projection_tree": self.tree, "version": "0.9.2"}
        target = self.root / "clean"
        from contextlib import nullcontext
        with patch.object(clean, "validate_platform"), patch.object(clean, "desktop_lock", nullcontext), \
                patch.object(clean, "prepare") as prepare, patch.object(clean, "backup_profiles"), \
                patch.object(clean, "installation_status", return_value=(self.sha, {"speech": "managed"})), \
                patch.object(clean, "record_lifecycle"), patch.object(clean, "create_shortcuts") as shortcut:
            shortcut.side_effect = OSError("shortcut failed")
            with self.assertRaisesRegex(OSError, "shortcut failed"):
                clean.install_clean(self.bundle, receipt, target, Mock(), Event(), Mock())
            self.assertFalse(target.exists())
            shortcut.side_effect = None
            clean.install_clean(self.bundle, receipt, target, Mock(), Event(), Mock())
            self.assertTrue(prepare.called and shortcut.called)
            self.assertEqual(mia_update.load_manifest(target)["commit"], self.sha)

    def test_managed_port_does_not_accept_unowned_service(self):
        service = LocalRuntime(port=setup.PORT, managed_cache=Path("fixture"))
        with patch("mia_runtime.local_models", return_value={setup.PINNED_TAG}) as probe, \
                patch("mia_runtime.subprocess.Popen") as child:
            self.assertEqual(service.prepare(Mock()), "unavailable")
            probe.assert_called_once_with(setup.PORT)
            child.assert_not_called()


class DownloadTests(unittest.TestCase):
    def test_partial_resume_and_checksum_rejection(self):
        payload = b"abcdef"
        with TemporaryDirectory() as folder:
            path = Path(folder) / "payload.zip"
            opener = Mock()
            opener.open.return_value = Response(b"abc")
            with self.assertRaises(ConnectionError):
                download(setup.RUNTIME_URL, path, len(payload), sha(payload), Mock(), Event(), opener=opener)
            self.assertFalse(path.exists())
            opener.open.return_value = Response(b"def", status=206, **{"Content-Range": "bytes 3-5/6"})
            self.assertEqual(download(setup.RUNTIME_URL, path, len(payload), sha(payload), Mock(), Event(), opener=opener), path)
            self.assertEqual(opener.open.call_args.args[0].get_header("Range"), "bytes=3-")
            self.assertEqual(path.read_bytes(), payload)
            path.unlink()
            opener.open.return_value = Response(b"xyzabc")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                download(setup.RUNTIME_URL, path, len(payload), sha(payload), Mock(), Event(), opener=opener)
            self.assertFalse(path.exists())
            self.assertFalse(path.with_name("payload.zip.part").exists())

    def test_untrusted_delivery_host_and_prestart_cancel(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "payload.zip"
            opener = Mock()
            with self.assertRaises(ValueError):
                download("https://elsewhere.invalid/data", path, 1, "0" * 64, Mock(), Event(), opener=opener)
            cancelled = Event()
            cancelled.set()
            with self.assertRaises(InstallCancelled):
                download(setup.RUNTIME_URL, path, 1, "0" * 64, Mock(), cancelled, opener=opener)
            opener.open.assert_not_called()
