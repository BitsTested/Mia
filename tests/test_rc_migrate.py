"""Disposable synthetic Windows package and database tests. No engine is launched."""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
import stat
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo

from mia_dependency_download import InstallCancelled
import mia_installation as setup
import mia_rc_host as host
import mia_rc_migrate as rc
from mia_rc_native import NativeModel
import mia_update as update
from mia_voice import LocalSpeech
from tools import install_managed_ollama as vendor


def checksum(data):
    return sha256(data).hexdigest()


PE = b"MZ" + bytes(58) + b"\x40\0\0\0PE\0\0\x64\x86"
COMMIT = "a" * 40
PROFILE = "b" * 32
BUNDLE = {rc.SERVER: PE, "llama-server-impl.dll": PE + b"library", rc.NOTICE: b"notice"}


def database(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE desktop_preferences (value TEXT)")
        db.execute("INSERT INTO desktop_preferences VALUES (?)", (value,))


def preference(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute("SELECT value FROM desktop_preferences").fetchone()[0]


class NativeMigrationTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.app, self.home = self.root / "app", self.root / "home"
        self.data = self.home / ".mia"
        self.app.mkdir()
        self.cancel = Event()
        self.archive = self.root / "cpu.zip"
        with ZipFile(self.archive, "w") as package:
            for name, payload in BUNDLE.items():
                package.writestr(name, payload)
            package.writestr("unused.exe", PE)
        inventory = "".join(f"{name} {checksum(data)}\n" for name, data in sorted(BUNDLE.items()))
        self.replace(rc, ARCHIVE_BYTES=self.archive.stat().st_size,
                     ARCHIVE_SHA256=update.digest(self.archive), BUNDLE_SHA256=checksum(inventory.encode()))
        raw_model = b"synthetic pinned model"
        path = setup.model_path(self.home, "isolated")
        (path / "blobs").mkdir(parents=True)
        records = []
        for payload in (raw_model, b"model metadata"):
            (path / "blobs" / ("sha256-" + checksum(payload))).write_bytes(payload)
            records.append({"digest": "sha256:" + checksum(payload), "size": len(payload)})
        manifest = json.dumps({"config": records[1], "layers": [records[0]]}).encode()
        self.manifest = path.joinpath(*setup.MODEL_PART)
        self.manifest.parent.mkdir(parents=True)
        self.manifest.write_bytes(manifest)
        self.replace(setup, sys=SimpleNamespace(platform="win32"), validate_platform=Mock(),
                     MODEL_MANIFEST=manifest, PINNED_DIGEST=checksum(manifest),
                     GGUF=checksum(raw_model), MODEL_BYTES=len(raw_model))
        self.model = path / "blobs" / ("sha256-" + setup.GGUF)
        self.previous = self.data / "runtime" / ("ollama-" + vendor.CANDIDATE_VERSION)
        self.previous.mkdir()
        self.replace(vendor, RUNTIME_FILES={"ollama.exe"})
        (self.previous / "ollama.exe").write_bytes(PE)
        (self.previous / "runtime-inventory.json").write_text(json.dumps({
            "version": vendor.CANDIDATE_VERSION, "archive_sha256": vendor.CANDIDATE_SHA256,
            "files": {"ollama.exe": checksum(PE)}}))
        self.ready = self.data / "installation" / f"ready-{COMMIT}.json"
        self.ready.parent.mkdir()
        self.ready.write_text(json.dumps({"speech": "existing", "runtime": vendor.CANDIDATE_VERSION,
                                         "model": setup.PINNED_DIGEST, "model_mode": "isolated"}))
        self.selection = self.ready.parent / "native-rc" / (COMMIT + ".json")
        stage = self.root / "stage"
        stage.mkdir()
        for name in ("mia_rc_migrate.py", "mia_rc_native.py", "mia_desktop.pyw"):
            (stage / name).write_bytes(b"# fixture")
        (stage / "MIA-VERSION.txt").write_bytes(b"0.9.8\n")
        (stage / "mia-qwen-manifest.json").write_bytes(manifest)
        requirements = json.loads((Path(__file__).resolve().parents[1] / setup.MANIFEST).read_bytes())
        requirements["windows"]["model"].update(gguf_sha256=setup.GGUF,
            gguf_bytes=len(raw_model), manifest_sha256=setup.PINNED_DIGEST)
        (stage / setup.MANIFEST).write_text(json.dumps(requirements))
        with update.update_lock(self.app) as control:
            update.apply(self.app, control, stage, COMMIT)
        self.owner = self.data / "mind.sqlite3"
        self.profile = self.data / "profiles" / (PROFILE + ".sqlite3")
        self.shared = self.data / "memory" / "general" / "memory.sqlite3"
        for path, value in ((self.owner, "first"), (self.profile, "second"), (self.shared, "shared")):
            database(path, value)
        with closing(sqlite3.connect(self.owner)) as db, db:
            db.execute("CREATE TABLE desktop_profiles(id TEXT)")
            db.execute("INSERT INTO desktop_profiles VALUES (?)", (PROFILE,))

    def replace(self, module, **values):
        change = patch.multiple(module, **values)
        change.start()
        self.addCleanup(change.stop)

    def install(self, validate=lambda paths: True):
        return rc.prepare(self.app, Mock(), self.cancel, validate, archive=self.archive, home=self.home)

    def active(self):
        return rc.active(self.app, home=self.home)

    def test_offline_wal_snapshot_activation_reopen_and_independent_rollback(self):
        def validate(paths):
            self.assertIsNone(self.active())
            self.assertEqual(paths.model, self.model)
            self.assertEqual({p.name for p in paths.binary.parent.iterdir()}, set(BUNDLE))
            rc.verify(paths)
            return True
        ready = self.ready.read_bytes()
        with closing(sqlite3.connect(self.owner)) as db, patch.object(rc, "download") as network:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("UPDATE desktop_preferences SET value='committed'")
            db.commit()
            self.assertTrue(Path(str(self.owner) + "-wal").is_file())
            paths = self.install(validate)
            self.assertEqual(self.active(), paths)
            for path in (self.owner, self.profile, self.shared):
                self.assertEqual(preference(paths.backup / path.relative_to(self.data)), preference(path))
            self.assertEqual((paths.backup / self.ready.name).read_bytes(), ready)
            db.execute("UPDATE desktop_preferences SET value='later'")
            db.commit()
            self.assertTrue(rc.rollback(self.app, home=self.home))
            self.assertFalse(rc.rollback(self.app, home=self.home))
            self.assertIsNone(self.active())
            self.assertEqual(preference(self.owner), "later")
            self.assertEqual(preference(paths.backup / "mind.sqlite3"), "committed")
            network.assert_not_called()
        self.assertTrue(paths.binary.is_file())
        self.assertTrue(update.rollback_available(self.app))
        self.assertEqual(self.ready.read_bytes(), ready)
        self.assertTrue(vendor.verify_candidate(self.home).is_file())

    def test_commit_boundary_can_still_cancel(self):
        with self.assertRaises(InstallCancelled):
            rc.prepare(self.app, Mock(), self.cancel, lambda paths: True, archive=self.archive,
                       home=self.home, before_commit=self.cancel.set)
        self.assertIsNone(self.active())
        self.assertTrue(update.rollback_available(self.app))

    def test_speech_failure_or_cancel_after_inference_keeps_previous_selection(self):
        previous = self.install()
        speech = LocalSpeech()
        def load(*, download):
            self.assertFalse(download)
            speech.model = object()
            if cancel:
                self.cancel.set()
            else:
                raise OSError("Unavailable offline speech model")
        for cancel, error in ((False, OSError), (True, InstallCancelled)):
            frame = dict(message=dict(content="I'm well, thanks."), done=True,
                         done_reason="stop", eval_count=4)
            with self.subTest(cancel=cancel), patch("mia_voice.LocalSpeech", return_value=speech), \
                    patch.object(speech, "load", side_effect=load) as check, \
                    patch.object(NativeModel, "owned", return_value=True), \
                    patch.object(NativeModel, "_connect",
                                 return_value=BytesIO(json.dumps(frame).encode() + b"\n")) as reply:
                with self.assertRaises(error):
                    self.install(lambda paths: host.validate(paths, self.cancel, Mock()))
                reply.assert_called_once()
                check.assert_called_once_with(download=False)
                self.assertIsNone(speech.model)
                self.assertEqual(self.active(), previous)
                self.assertTrue(update.rollback_available(self.app))

    def test_reuses_preverified_standard_cache_read_only(self):
        standard = self.home / ".ollama" / "models"
        standard.parent.mkdir()
        self.model.parent.parent.rename(standard)
        ready = json.loads(self.ready.read_bytes())
        ready["model_mode"] = "standard"
        self.ready.write_text(json.dumps(ready))
        before = {p: p.read_bytes() for p in standard.rglob("*") if p.is_file()}
        with patch.dict(os.environ, OLLAMA_MODELS=str(standard)):
            paths = self.install()
            self.assertEqual(paths.model, standard / "blobs" / self.model.name)
            self.assertEqual(self.active(), paths)
            self.assertTrue(rc.rollback(self.app, home=self.home))
        self.assertEqual(before, {p: p.read_bytes() for p in standard.rglob("*") if p.is_file()})

    def test_only_same_install_upgrade_inherits_verified_native_opt_in(self):
        paths = self.install()
        manifest = update.load_manifest(self.app)
        old = rc._selection(self.home, rc.PUBLISHED_096)
        old.write_text(json.dumps(rc._receipt(rc.PUBLISHED_096, paths.binary.parent.parent.name)))
        self.selection.unlink()
        self.assertIsNone(self.active())  # another app's selection cannot enroll a fresh install
        previous = self.app / update.CONTROL / "rollback" / "metadata"
        previous.mkdir(exist_ok=True)
        (previous / update.MANIFEST).write_text(json.dumps(dict(manifest, commit=rc.PUBLISHED_096)))
        self.assertEqual(paths, self.active())
        original = old.read_bytes()
        old.write_text(json.dumps(rc._receipt(COMMIT, paths.binary.parent.parent.name)))
        with self.assertRaisesRegex(ValueError, "Invalid RC"):
            self.active()
        old.write_bytes(original)
        self.assertTrue(rc.rollback(self.app, home=self.home))
        self.assertIsNone(self.active())
        self.assertFalse(rc.rollback(self.app, home=self.home))
        self.assertEqual(old.read_bytes(), original)

    def test_native_selection_survives_two_upgrades_and_application_rollback(self):
        paths = self.install()
        old = rc._selection(self.home, rc.PUBLISHED_096)
        prior = rc._selection(self.home, rc.PUBLISHED_097)
        key = paths.binary.parent.parent.name
        old.write_text(json.dumps(rc._receipt(rc.PUBLISHED_096, key)))
        self.selection.unlink()
        previous = self.app / update.CONTROL / "rollback" / "metadata"
        previous.mkdir(exist_ok=True)
        manifest = update.load_manifest(self.app)
        (previous / update.MANIFEST).write_text(json.dumps(dict(manifest, commit=rc.PUBLISHED_097)))
        self.assertIsNone(self.active())
        (self.ready.parent / f"ready-{rc.PUBLISHED_096}.json").write_bytes(self.ready.read_bytes())
        disabled = prior.with_suffix(".test.disabled")
        disabled.touch()
        self.assertIsNone(self.active())
        disabled.unlink()
        self.assertEqual(self.active(), paths)
        rc.preserve_rollback_selection(self.app, self.home, paths)
        self.assertEqual(json.loads(prior.read_bytes()), rc._receipt(rc.PUBLISHED_097, key))
        self.assertEqual(self.active(), paths)
        self.assertTrue(rc.rollback(self.app, home=self.home))
        self.assertIsNone(self.active())
        self.assertTrue(prior.exists() and old.exists())

    def test_deselected_by_application_rollback(self):
        paths = self.install()
        with update.update_lock(self.app) as control:
            self.assertTrue(update.rollback(self.app, control))
        self.assertIsNone(self.active())
        self.assertTrue(paths.binary.is_file())
        self.assertTrue(self.model.is_file())

    def test_no_implicit_network_and_explicit_pinned_download(self):
        def fetch(url, path, size, digest, progress, cancel):
            self.assertEqual((url, size, digest), (rc.URL, rc.ARCHIVE_BYTES, rc.ARCHIVE_SHA256))
            path.write_bytes(self.archive.read_bytes())
        with patch.object(rc, "download", side_effect=fetch) as network:
            with self.assertRaises(ValueError):
                rc.prepare(self.app, Mock(), self.cancel, Mock(), home=self.home)
            network.assert_not_called()
            paths = rc.prepare(self.app, Mock(), self.cancel, lambda p: True,
                               home=self.home, allow_download=True)
            self.assertEqual(self.active(), paths)
            network.assert_called_once()

    def test_failed_validation_cancellation_or_receipt_write_preserve_selection(self):
        previous = self.install()
        for result in (False, None, 1):
            with self.assertRaises(RuntimeError):
                self.install(lambda paths: result)
        with self.assertRaises(TimeoutError):
            self.install(Mock(side_effect=TimeoutError()))
        def cancel(paths):
            self.cancel.set()
            return True
        with self.assertRaises(InstallCancelled):
            self.install(cancel)
        self.cancel.clear()
        with patch.object(update, "write_json", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.install()
        self.assertEqual(self.active(), previous)
        self.assertTrue(update.rollback_available(self.app))

    def test_tampering_in_validation_never_publishes(self):
        def inject(paths):
            (paths.binary.parent / "extra.dll").write_bytes(PE)
            return True
        with self.assertRaises(ValueError):
            self.install(inject)
        self.assertIsNone(self.active())

    def test_tampered_server_libraries_or_receipt_can_be_repaired_offline(self):
        previous = self.install()
        dll = previous.binary.parent / "llama-server-impl.dll"
        dll.write_bytes(PE + b"changed")
        with self.assertRaises(ValueError):
            self.active()
        current = self.install()
        self.assertTrue(dll.is_file())
        self.assertNotEqual(previous.binary, current.binary)
        self.assertEqual(self.active(), current)
        current.binary.write_bytes(PE + b"changed")
        with self.assertRaises(ValueError):
            rc.verify(current)
        self.selection.write_bytes(b'{"generation":"../../outside"}')
        with self.assertRaises(ValueError):
            self.active()
        self.assertTrue(rc.rollback(self.app, home=self.home))
        self.assertIsNone(self.active())

    def test_every_start_checks_model_metadata_and_installed_source(self):
        self.install()
        for path in (self.model, self.manifest, self.app / "mia_rc_native.py", self.ready):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.write_bytes(b"x" * len(original))
                with self.assertRaises(ValueError):
                    self.active()
                path.write_bytes(original)

    def test_managed_receipt_and_fallback_required_before_inference(self):
        validate = Mock()
        for path in (self.ready, self.previous / "ollama.exe", self.model, self.profile, self.archive):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.unlink()
                with self.assertRaises((ValueError, FileNotFoundError)):
                    self.install(validate)
                path.write_bytes(original)
        self.archive.write_bytes(b"x" * rc.ARCHIVE_BYTES)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.install(validate)
        validate.assert_not_called()
        self.assertIsNone(self.active())

    def test_low_space_concurrent_install_and_broken_profile(self):
        validate = Mock()
        with patch.object(setup.shutil, "disk_usage", return_value=SimpleNamespace(free=1)):
            with self.assertRaisesRegex(OSError, "Not enough"):
                self.install(validate)
        with update.update_lock(self.ready.parent), self.assertRaises(OSError):
            self.install(validate)
        self.shared.write_bytes(b"not a database")
        with self.assertRaises(sqlite3.DatabaseError):
            self.install(validate)
        validate.assert_not_called()
        self.assertIsNone(self.active())

    def test_linked_files_disallowed(self):
        paths = self.install()
        rogue = paths.binary.parent / "ggml-test.dll"
        try:
            os.link(paths.binary, rogue)
        except OSError:
            self.skipTest("Filesystem does not support hard links.")
        with self.assertRaises(ValueError):
            self.active()
        self.assertTrue(rc.rollback(self.app, home=self.home))

    def test_invalid_archives_rejected_even_with_matching_test_hashes(self):
        link = ZipInfo("link.dll")
        link.external_attr = stat.S_IFLNK << 16
        for i, name in enumerate(("../escaped", "/absolute", "AUX.dll", "LLAMA-SERVER.EXE", link)):
            with self.subTest(name=name):
                with ZipFile(self.archive, "w") as package:
                    package.writestr(rc.SERVER, PE)
                    package.writestr(name, PE)
                with patch.multiple(rc, ARCHIVE_BYTES=self.archive.stat().st_size,
                                    ARCHIVE_SHA256=update.digest(self.archive)):
                    with self.assertRaises(ValueError):
                        rc._extract(self.archive, self.root / str(i), self.cancel)
        self.assertFalse((self.root / "escaped").exists())
