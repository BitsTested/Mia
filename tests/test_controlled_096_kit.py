"""No networking or owner installation required for the delivery guards."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
import json
import mia_installation

from qa.release_acceptance import controlled_update as kit


class RecoveryKitTests(TestCase):
    def test_shipped_windows_manifest_matches_installer_and_candidate(self):
        # Run the Windows dependency gate on every host, without acquiring files.
        root = Path(__file__).resolve().parents[1]
        self.assertIsNotNone(mia_installation.read_requirements(root))
        with TemporaryDirectory() as d:
            old = Path(d)
            (old / "MIA-VERSION.txt").write_text("0.9.5")
            (old / mia_installation.MANIFEST).write_bytes((root / mia_installation.MANIFEST).read_bytes())
            with self.assertRaisesRegex(ValueError, "dependency manifest"):
                mia_installation.read_requirements(old)

    def test_public_projection_and_release_asset_are_both_pinned(self):
        self.assertEqual(kit.baseline_details(False, upgrade_095=True), (
            "63d6689026f9d22a801f4577c9eb5434d526970f",
            "44d67a87a81d4390614567e491d750c8c5bdf68ab9e02b742dc2b6bf14e54ae6",
            "0.9.5", "https://github.com/BitsTested/Mia/releases/download/v0.9.5/application.zip",
        ))
        with self.assertRaises(ValueError):
            kit.baseline_details(False, upgrade_094=True, upgrade_095=True)

    def test_stock_digest_cannot_be_overridden_by_rehearsal_metadata(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            stock = root / "MIA-0.9.5.zip"
            stock.write_bytes(b"altered")
            meta = {"baseline":kit.PUBLISHED_095, "baseline_version":"0.9.5",
                    "baseline_sha256":kit.sha(stock), "bridge_zip_sha256":"", "archive_sha256":""}
            (root / "acceptance.json").write_text(json.dumps(meta))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                kit.check_kit(root)

    def test_candidate_version_and_full_approved_sprite_set_must_match(self):
        revision = "a" * 40
        with TemporaryDirectory() as d:
            root = Path(d)
            stock = root / "MIA-0.9.5.zip"
            with ZipFile(stock, "w") as z:
                z.writestr(f"Mia-{kit.PUBLISHED_095}/assets/sprites/walk.png", b"approved")
            bridge = root / "legacy-bridge.zip"
            bridge.write_bytes(b"test bridge")
            for version, art in [("0.9.5", b"approved"), ("0.9.6", b"changed"), ("0.9.6", b"approved")]:
                with self.subTest(version=version, art=art):
                    app = root / "application.zip"
                    with ZipFile(app, "w") as z:
                        z.writestr(f"Mia-{revision}/MIA-VERSION.txt", version)
                        z.writestr(f"Mia-{revision}/assets/sprites/walk.png", art)
                    meta = {"baseline":kit.PUBLISHED_095, "baseline_version":"0.9.5",
                            "baseline_sha256":kit.sha(stock), "bridge_zip_sha256":kit.sha(bridge),
                            "archive_sha256":kit.sha(app), "projection_commit":revision,
                            "canonical":revision, "target_version":"0.9.6"}
                    (root / "acceptance.json").write_text(json.dumps(meta))
                    with patch.object(kit, "PUBLISHED_095_SHA256", kit.sha(stock)):
                        if version == "0.9.5":
                            with self.assertRaisesRegex(ValueError, "version mismatch"):
                                kit.check_kit(root)
                            continue
                        self.assertEqual(kit.check_kit(root), meta)
                        if art == b"changed":
                            with self.assertRaisesRegex(ValueError, "sprite set"):
                                kit.compare_approved_art(root, revision)
                        else:
                            self.assertEqual(kit.compare_approved_art(root, revision), 1)

    def test_isolated_model_clone_excludes_everything_but_pinned_files_and_fails_closed(self):
        with TemporaryDirectory() as d:
            home = Path(d) / "home"
            home.mkdir()
            cache = Path(d) / "production"
            data = b"approved Qwen stand-in"
            digest = sha256(data).hexdigest()
            manifest = json.dumps({
                "config": {"digest": "sha256:" + digest, "size": len(data)}, "layers": [],
            }).encode()
            tag = cache.joinpath(*kit.MODEL_TAG_PATH)
            tag.parent.mkdir(parents=True)
            tag.write_bytes(manifest)
            (cache / "blobs").mkdir()
            blob = cache / "blobs" / ("sha256-" + digest)
            blob.write_bytes(data)
            (cache / "extra").write_text("personal")
            local = home / ".ollama" / "models"
            with patch.object(kit, "MODEL_MANIFEST", sha256(manifest).hexdigest()), \
                    patch.object(kit.shutil, "disk_usage") as space:
                space.return_value.free = 1
                with self.assertRaisesRegex(OSError, "storage"):
                    kit.copy_review_model(cache, home)
                space.return_value.free = 2**31
                blob.write_bytes(b"X" * len(data))
                with self.assertRaisesRegex(ValueError, "integrity"):
                    kit.copy_review_model(cache, home)
                self.assertFalse(local.exists())
                blob.write_bytes(data)
                kit.copy_review_model(cache, home)
            self.assertEqual(local.joinpath(*kit.MODEL_TAG_PATH).read_bytes(), manifest)
            self.assertFalse((local / "extra").exists())
            copied = local / blob.relative_to(cache)
            self.assertEqual(copied.read_bytes(), data)
            copied.write_bytes(b"changed only in test")
            self.assertEqual(blob.read_bytes(), data)

    def test_reopen_ignores_an_external_cache_and_inherited_overrides(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            work = root / "Ally-test"
            home = work / "home"
            home.mkdir(parents=True)
            (work / "app").mkdir()
            external = str(root / "regular")
            (work / "rehearsal.json").write_text(json.dumps({
                "application": "a" * 40, "model_cache": external,
            }))
            with patch.object(kit, "check_kit", return_value={
                "projection_commit": "a" * 40, "baseline_version": "0.9.5",
            }), patch.dict(kit.os.environ, {
                "OLLAMA_MODELS": external, "HF_HOME": external, "PIP_TARGET": external,
                "MIA_VULKAN": "1", "OLLAMA_HOST": "localhost:11434",
            }), patch.object(kit.subprocess, "Popen") as child, patch("builtins.print"):
                kit.launch(root, work)
                env = child.call_args.kwargs["env"]
                for field in ("TEMP", "TMP", "TMPDIR", "HF_HOME", "OLLAMA_MODELS", "USERPROFILE",
                              "APPDATA", "LOCALAPPDATA", "XDG_CACHE_HOME"):
                    self.assertTrue(Path(env[field]).is_relative_to(home), field)
                for field in ("OLLAMA_HOST", "PIP_TARGET", "MIA_VULKAN"):
                    self.assertNotIn(field, env)
                self.assertTrue((work / "diagnostics").is_dir())
                self.assertFalse(Path(external).exists())

    def test_reject_linked_profile_data_on_reopen(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            home = root / "work" / "home"
            home.mkdir(parents=True)
            regular = root / "production"
            regular.write_bytes(b"private")
            (home / "mind.sqlite3").hardlink_to(regular)
            with self.assertRaisesRegex(ValueError, "linked"):
                kit.isolate_review({}, home.parent)

    def test_automatic_measurement_mirror_is_redacted_and_keeps_original_results(self):
        from qa.release_acceptance import sitecustomize
        import mia_diagnostics
        from mia_runtime import LocalRuntime
        with TemporaryDirectory() as d:
            work = Path(d)
            (work / "diagnostics").mkdir()
            (work / "MIA-VERSION.txt").write_text("0.9.6")
            snapshot = {"available_ram_bytes": 123456, "private": "PRIVATE"}
            with patch.object(mia_diagnostics, "turn_measurements", mia_diagnostics.turn_measurements), \
                    patch.object(mia_diagnostics, "measurement_window", mia_diagnostics.measurement_window), \
                    patch.object(LocalRuntime, "performance_snapshot", return_value=snapshot) as observe, \
                    patch.object(mia_installation, "lifecycle", return_value=None):
                sitecustomize.record_measurements(work, work)
                observe.assert_not_called()
                self.assertIs(LocalRuntime.performance_snapshot(), snapshot)
                mia_diagnostics.measurement_window(snapshot, {}, 1)
                result = mia_diagnostics.turn_measurements(
                    {"input": "typed", "neural_answer_attempts": 1, "prompt": "PRIVATE"},
                    {}, {"wall_seconds": 7.5, "response": "PRIVATE"}, {})
                observe.assert_called_once()
                report = next((work / "diagnostics").glob("*.json")).read_text(encoding="utf-8")
                self.assertNotIn("PRIVATE", report)
                saved = json.loads(report)
                self.assertEqual(saved["turns"][-1], result)
                self.assertEqual(saved["runtime"]["available_ram_bytes"], 123456)
                self.assertEqual(saved["latest_measurement_window"]["neural_attempt_wait_seconds"]["max"], 7.5)
