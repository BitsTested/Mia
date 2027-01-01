import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import mia_runtime
from tools import install_managed_ollama as package


class ManagedOllamaPackageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.archive = self.home / "vendor.zip"
        self.root = self.home / ".mia" / "runtime"

    def make_zip(self, omit=None):
        with ZipFile(self.archive, "w") as archive:
            for name in sorted(package.RUNTIME_FILES - {omit}):
                archive.writestr(name, "test binary for " + name)
            archive.writestr("lib/ollama/cuda_v13/ggml-cuda.dll", "unused backend")
            archive.writestr("vc_redist.x64.exe", "unused installer")
            archive.writestr("../../outside.txt", "ignored entry")
        data = self.archive.read_bytes()
        return patch.multiple(package, ARCHIVE_SIZE=len(data), ARCHIVE_SHA256=hashlib.sha256(data).hexdigest())

    def test_stages_only_pinned_files_and_preserves_models_and_profiles(self):
        model = self.home / ".ollama" / "models" / "cached-model"
        model.parent.mkdir(parents=True)
        model.write_text("model")
        profile = self.root.parent / "mind.sqlite3"
        profile.parent.mkdir()
        profile.write_bytes(b"existing database")
        with self.make_zip():
            destination = package.install(self.archive, home=self.home)
        paths = {path.relative_to(destination).as_posix() for path in destination.rglob("*") if path.is_file()}
        self.assertEqual(paths, package.RUNTIME_FILES | {"runtime-inventory.json"})
        inventory = json.loads((destination / "runtime-inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(set(inventory["files"]), package.RUNTIME_FILES)
        self.assertEqual(inventory["files"]["ollama.exe"], hashlib.sha256(b"test binary for ollama.exe").hexdigest())
        self.assertEqual(inventory["archive_sha256"], hashlib.sha256(self.archive.read_bytes()).hexdigest())
        with patch.object(mia_runtime.sys, "platform", "win32"), patch.object(mia_runtime.Path, "home", return_value=self.home):
            self.assertEqual(mia_runtime.managed_ollama(), str(destination / "ollama.exe"))
        self.assertEqual(model.read_text(), "model")
        self.assertEqual(profile.read_bytes(), b"existing database")
        self.assertFalse((self.root / "outside.txt").exists())

    def test_wrong_digest_or_missing_member_never_publishes_a_runtime(self):
        with self.make_zip():
            data = self.archive.read_bytes()
            self.archive.write_bytes(bytes([data[0] ^ 1]) + data[1:])
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                package.install(self.archive, home=self.home)
        with self.make_zip(omit="ollama.exe"):
            with self.assertRaisesRegex(ValueError, "missing or duplicate"):
                package.install(self.archive, home=self.home)
        self.assertFalse((self.root / "ollama").exists())
        self.assertFalse(list(self.root.glob("stage-*")))

    def test_existing_runtime_is_never_replaced(self):
        destination = self.root / "ollama"
        destination.mkdir(parents=True)
        existing = destination / "ollama.exe"
        existing.write_bytes(b"existing runtime")
        with self.make_zip(), self.assertRaises(FileExistsError):
            package.install(self.archive, home=self.home)
        self.assertEqual(existing.read_bytes(), b"existing runtime")
        self.assertEqual(list(destination.iterdir()), [existing])

    def test_partial_extraction_cleans_up_and_can_be_retried(self):
        with self.make_zip():
            with patch.object(package.shutil, "copyfileobj", side_effect=OSError("synthetic disk error")):
                with self.assertRaisesRegex(OSError, "synthetic disk error"):
                    package.install(self.archive, home=self.home)
            self.assertFalse((self.root / "ollama").exists())
            self.assertFalse(list(self.root.glob("stage-*")))
            destination = package.install(self.archive, home=self.home)
            self.assertTrue((destination / "ollama.exe").is_file())

    def test_candidate_stages_beside_legacy_and_rechecks_files_on_selection(self):
        with self.make_zip():
            legacy = package.install(self.archive, home=self.home)
        pe = b"MZ" + b"\0" * 58 + struct.pack("<I", 64) + b"PE\0\0\x64\x86"
        with ZipFile(self.archive, "w") as archive:
            for name in sorted(package.RUNTIME_FILES):
                archive.writestr(name, pe)
        data = self.archive.read_bytes()
        with patch.multiple(package, CANDIDATE_SIZE=len(data), CANDIDATE_SHA256=hashlib.sha256(data).hexdigest()):
            staged = package.install(self.archive, home=self.home, version=package.CANDIDATE_VERSION)
            self.assertNotEqual(staged, legacy)
            self.assertEqual(package.verify_candidate(self.home), staged / "ollama.exe")
            (staged / "extra.dll").write_bytes(pe)
            with self.assertRaisesRegex(ValueError, "Unexpected file"):
                package.verify_candidate(self.home)
            (staged / "extra.dll").unlink()
            (staged / "ollama.exe").write_bytes(pe + b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                package.verify_candidate(self.home)
        self.assertEqual((legacy / "ollama.exe").read_bytes(), b"test binary for ollama.exe")
