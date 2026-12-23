"""No networking or owner installation required for the delivery guards."""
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
